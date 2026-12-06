"""Pydantic schemas — the data contracts for every committed ``data/*.json``.

Field names match the JSON keys verbatim (camelCase) so a load -> dump round-trip
reproduces each file byte-for-byte; see ``tests/test_datalib.py``. Every model
forbids unknown keys, so a typo or an unexpected field fails validation instead
of silently passing through.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, model_serializer, model_validator


class _Base(BaseModel):
    """Shared config: reject unknown keys to make each schema a strict contract."""

    model_config = ConfigDict(extra="forbid")


# --- Shared references -------------------------------------------------------


class RaceRef(_Base):
    season: str
    round: str
    raceName: str


class RaceLink(_Base):
    """Official F1 result-page identifiers for one race (see fetch_race_links)."""

    id: str
    slug: str


class DriverRef(_Base):
    driverId: str
    name: str


# --- podiums.json ------------------------------------------------------------


class Podium(_Base):
    """One race's podium.

    ``p1``/``p2``/``p3`` name the first driver the API classifies at each
    position. Before 1961 two or three drivers routinely shared one car and are
    all classified at the same position; the extras live in ``coDrivers``, keyed
    by slot.

    The field is dropped from the serialisation when absent so the 1143 races
    without a shared drive stay byte-identical. This is deliberately local to
    this model: other datasets (podigami, model_eval, grid_penalties) do write
    explicit nulls, and a global ``exclude_none`` would rewrite all of them.
    """

    season: str
    round: str
    raceName: str
    p1: DriverRef
    p2: DriverRef
    p3: DriverRef
    coDrivers: dict[str, list[DriverRef]] | None = None

    @model_serializer(mode="wrap")
    def _omit_absent_codrivers(self, handler):
        data = handler(self)
        if data.get("coDrivers") is None:
            data.pop("coDrivers", None)
        return data


# --- combos.json -------------------------------------------------------------


class Combo(_Base):
    drivers: list[str]
    driverIds: list[str]
    count: int
    lastRace: RaceRef
    firstRace: RaceRef
    lastRaceKey: int
    races: list[RaceRef]


# --- soulmates.json ----------------------------------------------------------


class SoulmateDriver(_Base):
    name: str
    total: int
    medianYear: int


class SoulmatePair(_Base):
    a: str
    b: str
    count: int
    firstYear: int
    lastYear: int


class Soulmates(_Base):
    drivers: list[SoulmateDriver]
    matrix: list[list[int]]
    max: int
    topPairs: list[SoulmatePair]


# --- current_drivers.json ----------------------------------------------------


class CurrentDriver(_Base):
    driverId: str
    name: str
    # code (3-letter TLA) and number (permanent car number) come straight from the API
    # and either may be absent for some drivers, so fetch_current_drivers omits them.
    code: str | None = None
    number: str | None = None


class CurrentDrivers(_Base):
    season: str
    drivers: list[CurrentDriver]


# --- driver_races.json -------------------------------------------------------


class DriverRaceRow(_Base):
    name: str
    starts: int
    races: list[int]


class DriverRaces(_Base):
    drivers: dict[str, DriverRaceRow]


# --- overdue.json ------------------------------------------------------------


class OverduePerDriver(_Base):
    name: str
    podiums: int
    starts: int
    rate: float


class OverdueTrio(_Base):
    driverIds: list[str]
    names: list[str]
    racesTogether: int
    score: float
    perDriver: list[OverduePerDriver]


class OverdueParams(_Base):
    poolN: int
    topN: int


class Overdue(_Base):
    params: OverdueParams
    asOf: RaceRef
    allTime: list[OverdueTrio]
    currentGrid: list[OverdueTrio]


# --- unlikeliest.json --------------------------------------------------------


class UnlikeliestPerDriver(_Base):
    name: str
    constructor: str  # display name of the car this driver started in
    grid: int  # the classification's grid slot (0 = pit-lane start)
    formRank: int  # place among the starters by lights-out strength (grid included)


class UnlikeliestTrio(_Base):
    driverIds: list[str]
    names: list[str]
    probability: float  # model's lights-out P(exactly this trio), 4 sig figs
    count: int
    happened: RaceRef
    starters: int
    finishers: int
    perDriver: list[UnlikeliestPerDriver]


class UnlikeliestParams(_Base):
    topN: int
    draws: int
    refineDraws: int
    exactRivals: int
    excludedIndy: int
    unscored: int


class Unlikeliest(_Base):
    params: UnlikeliestParams
    asOf: RaceRef
    trios: list[UnlikeliestTrio]


# --- schedule.json -----------------------------------------------------------


class ScheduleRace(_Base):
    round: str
    raceName: str
    date: str
    time: str
    # Qualifying session start (from the API's Qualifying block); None for seasons
    # fetched before this field existed and for races the API hasn't scheduled yet.
    qualifyingDate: str | None = None
    qualifyingTime: str | None = None
    circuitId: str
    circuitName: str
    locality: str
    country: str
    lat: str
    long: str
    url: str
    # Track-outline fields: present for ~all circuits, but absent ones are tolerated
    # (see the >=80% coverage check in tests/test_data_integrity.py).
    trackPath: str | None = None
    trackViewBox: str | None = None
    lengthKm: float | None = None


class Schedule(_Base):
    season: str
    totalRounds: int
    races: list[ScheduleRace]


# --- podigami.json -----------------------------------------------------------


class PodigamiParams(_Base):
    model: str
    alpha: float
    halfLife: float
    offSeason: float
    seasonBoost: float
    temperature: float
    usingConstructors: bool
    carOverlay: bool


class PodigamiParamsV2(_Base):
    """Params block written by the v2 dynamic Bayesian rating engine ("dbpl-v2")."""

    model: str
    sigma0_drv: float
    sigma0_con: float
    rookie_mu: float
    newteam_mu: float
    tau_drv: float
    tau_con: float
    season_var_drv: float
    season_var_con: float
    reg_var_con: float
    depth_race: int
    w_attr: float
    depth_qual: int
    w_qual: float
    rel_half_life: float
    chaos_gamma: float
    chaos_eta: float
    p_wild: float
    t_wild: float
    w_grid: float
    grid_circuit_beta: float
    # Adaptive constructor diffusion (added 2026-08-27). Optional with defaults so
    # a podigami.json computed under the previous params still validates - the
    # develop->main promotion merge keeps main's newer data, which predates them.
    con_adapt_gain: float = 0.0
    con_adapt_hl: float = 4.0
    # Grid-aware learning in the post-qualifying rating pass (added 2026-11-11).
    # Optional for the same reason; 0.0 is what a file from before it ran.
    grid_fit: float = 0.0
    usingQualifying: bool
    circuitId: str | None = None
    nDraws: int
    seed: int


class DriverStrength(_Base):
    """A driver's modelled strength — shared by ``candidates[].perDriver`` and ``driverForm``.

    ``constructor``/``constructorStrength`` exist only when the live constructor overlay is
    active; compute omits them off-season (see ``compute_podigami._driver_entry``), so they
    are optional.
    """

    driverId: str
    name: str
    weight: float
    seasonPodiums: int
    recentPodiums: int
    constructorId: str
    constructor: str | None = None
    constructorStrength: float | None = None
    # v2 engine extras: modelled finish probability and rating uncertainty (std).
    finishProb: float | None = None
    uncertainty: float | None = None
    # Post-quali only: the driver's starting slot. F1's official grid
    # (data/starting_grids.json) once published, else the qualifying
    # classification adjusted for any grid penalties (data/grid_penalties.json).
    gridPosition: int | None = None


class PodigamiCandidate(_Base):
    driverIds: list[str]
    names: list[str]
    prob: float
    perDriver: list[DriverStrength]


class TrioBoardEntry(_Base):
    """One row of the landing page's trio board.

    Deliberately light: the per-driver display data already lives in
    ``driverForm`` and the occurrence history already lives in combos.json, so a
    row carries only what neither of those can supply — the modelled probability
    and whether this trio has happened before.
    """

    driverIds: list[str]
    prob: float
    happened: bool


class RoundRace(_Base):
    """A race reference without the season (the season is the ``bySeason`` key)."""

    round: str
    raceName: str


class SeasonDebut(_Base):
    driverIds: list[str]
    names: list[str]
    firstRace: RoundRace


class PodigamiPostQuali(_Base):
    """Grid-aware prediction recomputed after the next race's qualifying.

    Present only between a qualifying session and its race; ``null`` otherwise.
    ``candidates``/``driverForm`` reuse the pre-quali shapes; ``perDriver``
    entries additionally carry ``gridPosition``.
    """

    season: str
    round: str
    raceName: str
    chanceNextRaceNew: float
    candidates: list[PodigamiCandidate]
    trioBoard: list[TrioBoardEntry] = []
    driverForm: list[DriverStrength]


class Podigami(_Base):
    currentSeason: str
    asOf: RaceRef
    params: PodigamiParams | PodigamiParamsV2
    gridSize: int
    chanceNextRaceNew: float
    candidates: list[PodigamiCandidate]
    # Optional so the site still builds from a podigami.json written before the
    # board existed: deploy.yml builds main from committed data, and a
    # promotion's three-way merge keeps main's newer data/, so the live file can
    # lag a release. The builder falls back to the new-only candidate list.
    trioBoard: list[TrioBoardEntry] = []
    driverForm: list[DriverStrength]
    postQuali: PodigamiPostQuali | None = None
    bySeason: dict[str, list[SeasonDebut]]
    seasonCounts: dict[str, int]
    seasonRange: list[int]


# --- model_eval.json ---------------------------------------------------------


class EvalWindow(_Base):
    validation: list[int]
    test: list[int]


class ModelParams(_Base):
    halfLife: float
    offSeason: float
    seasonBoost: float
    posWeights: list[float]
    temperature: float


class ModelParamsV2(_Base):
    """The locked knobs of the v2 rating engine (see model_v2.DEFAULT_PARAMS_V2)."""

    sigma0_drv: float
    sigma0_con: float
    rookie_mu: float
    newteam_mu: float
    tau_drv: float
    tau_con: float
    season_var_drv: float
    season_var_con: float
    reg_var_con: float
    depth_race: int
    w_attr: float
    depth_qual: int
    w_qual: float
    rel_half_life: float
    chaos_gamma: float
    chaos_eta: float
    p_wild: float
    t_wild: float
    w_grid: float
    grid_circuit_beta: float
    # Adaptive constructor diffusion (added 2026-08-27); optional so a
    # model_eval.json written under the previous params still validates.
    con_adapt_gain: float = 0.0
    con_adapt_hl: float = 4.0
    # Grid-aware learning in the post-qualifying rating pass (added 2026-11-11).
    grid_fit: float = 0.0


class LadderRow(_Base):
    model: str
    n: int
    top1: float
    top3: float
    top5: float
    logLoss: float
    brierSet: float
    brierNew: float


class Chosen(_Base):
    n: int
    top1: float
    top3: float
    top5: float
    logLoss: float
    brierSet: float
    brierNew: float
    baseRateNew: float
    brierNewBaseRate: float
    ece: float


class CalibrationBin(_Base):
    lo: float
    hi: float
    n: int
    meanPred: float | None = None
    obsRate: float | None = None


class ModelEval(_Base):
    evalWindow: EvalWindow
    modelParams: ModelParams | ModelParamsV2
    ladder: list[LadderRow]
    chosen: Chosen
    calibration: list[CalibrationBin]
    poolNote: str
    # which ladder rung the site actually serves (absent in pre-v2 files)
    chosenModel: str | None = None
    # the post-qualifying rung the live params reproduce (absent before 2026-11-11)
    postQualiModel: str | None = None


# --- constructor_standings.json ----------------------------------------------


class Constructor(_Base):
    constructorId: str
    name: str
    points: float
    position: int
    wins: int


class ConstructorStandings(_Base):
    season: str
    round: str
    constructors: list[Constructor]
    driverConstructor: dict[str, str]


# --- constructor_names.json ---------------------------------------------------


class ConstructorNames(_Base):
    """Every team's display name, keyed by Jolpica constructorId."""

    constructors: dict[str, str]


# --- race_results.json / qualifying.json (model v2 raw inputs) ----------------


class RaceResultRow(_Base):
    """One classified entry of a race: who, in what car, from where, to where.

    ``position`` is the numeric finishing position only when the entry was
    classified (``positionText`` was numeric); retirements/DNS/DSQ keep their
    row (grid, laps, status) with ``position: null``.
    """

    driverId: str
    constructorId: str
    grid: int
    position: int | None = None
    laps: int
    status: str


class RaceResult(_Base):
    season: str
    round: str
    raceName: str
    date: str
    circuitId: str
    results: list[RaceResultRow]


class QualifyingRow(_Base):
    driverId: str
    constructorId: str
    position: int


class QualifyingEntry(_Base):
    season: str
    round: str
    results: list[QualifyingRow]


# --- grid_penalties.json ------------------------------------------------------


class GridPenalty(_Base):
    """One driver's start-position directive for a race, curated by hand.

    Exactly one of ``penaltyPlaces`` (drop N slots below the qualifying
    classification, FIA-style) or ``backOfGrid`` (start behind every
    unpenalised car — engine penalties, pit-lane starts) must be set.
    """

    driverId: str
    penaltyPlaces: int | None = None
    backOfGrid: bool | None = None

    @model_validator(mode="after")
    def _exactly_one_directive(self) -> GridPenalty:
        if (self.penaltyPlaces is not None) == bool(self.backOfGrid):
            raise ValueError("set exactly one of penaltyPlaces or backOfGrid")
        if self.penaltyPlaces is not None and self.penaltyPlaces < 1:
            raise ValueError("penaltyPlaces must be >= 1")
        return self


class GridPenaltyRace(_Base):
    """All known grid penalties for one race; stale seasons/rounds are ignored."""

    season: str
    round: str
    penalties: list[GridPenalty]


# --- retirements.json ---------------------------------------------------------


class RetirementRace(_Base):
    """Cars already out of a *running* race, curated by hand for a live update.

    Lets the post-qualifying prediction be recomputed over the field still
    circulating: a listed driver keeps the grid slot he started from but leaves
    the simulated entrant set. Self-expiring — once the race is classified the
    post-quali block is dropped anyway, so stale rounds are simply ignored.
    """

    season: str
    round: str
    driverIds: list[str]


# --- starting_grids.json ------------------------------------------------------


class StartingGridRow(_Base):
    driverId: str
    constructorId: str
    position: int


class StartingGridRace(_Base):
    """F1's official starting grid for one race: penalties applied, as published.

    Written by ``fetch/fetch_starting_grid.py`` from OpenF1's ``starting_grid``.
    That endpoint mirrors the "Starting grid" page F1 puts up a few hours after
    qualifying, once the FIA has applied grid penalties, and updates on race
    morning (pit-lane starts, power-unit elements fitted overnight). The
    post-qualifying prediction uses it instead of ``grid_penalties.json`` for its
    round. One entry per round, kept as history.
    """

    season: str
    round: str
    grid: list[StartingGridRow]

    @model_validator(mode="after")
    def _a_complete_grid(self) -> StartingGridRace:
        if sorted(row.position for row in self.grid) != list(range(1, len(self.grid) + 1)):
            raise ValueError("grid positions must run 1..N with no gaps or repeats")
        drivers = [row.driverId for row in self.grid]
        if not drivers or len(set(drivers)) != len(drivers):
            raise ValueError("a grid needs at least one car, each driver once")
        return self


# --- unconfirmed.json ---------------------------------------------------------


class UnconfirmedRound(_Base):
    """A round whose rows came from OpenF1 and still await Jolpica, per dataset.

    Written by ``fetch/fetch_openf1.py`` when it fills the newest round ahead of
    Jolpica. Each Jolpica fetcher removes its dataset from ``pending`` once the
    API returns that round, and the entry disappears when nothing is pending.
    ``since`` is OpenF1's scheduled session end — deterministic, so rewriting the
    file never churns it. The update guard stays armed while any entry exists.
    """

    season: str
    round: str
    kind: Literal["race", "qualifying"]
    pending: list[Literal["podiums", "race_results", "qualifying"]]
    since: str


# --- prediction_log.json ------------------------------------------------------


class LoggedPick(_Base):
    driverIds: list[str]
    names: list[str]
    prob: float


class LoggedBoardRow(_Base):
    driverIds: list[str]
    prob: float


class PredictionRecord(_Base):
    """What the site said about one race, frozen at lights out.

    Written by ``compute/compute_scorecard.py`` until the race starts and never
    after, and it can't be regenerated: it's the only record of what was published.
    ``board`` is empty for races before the trio board existed. Upstream can
    renumber rounds, so a record matches its race by name.
    """

    season: str
    round: str
    raceName: str
    stage: Literal["pre-quali", "post-quali"]
    model: str
    chanceNew: float
    candidates: list[LoggedPick]
    board: list[LoggedBoardRow]


# --- scorecard.json -----------------------------------------------------------


class ScoredRace(_Base):
    """One finished race against its logged prediction.

    ``podiumProb`` is what the site gave the trio that happened, when it published
    that: from the board, or from the new-trio list before the board existed.
    ``boardFloor`` is the board's lowest row, so a trio off the board can be
    described as under it.
    """

    season: str
    round: str
    raceName: str
    stage: Literal["pre-quali", "post-quali"]
    model: str
    podium: list[str]
    isNew: bool
    chanceNew: float
    topPick: list[str]
    topPickProb: float
    topPickHit: bool
    driversRight: int
    podiumProb: float | None = None
    boardSize: int
    boardRank: int | None = None
    boardFloor: float | None = None


class ScorecardTotals(_Base):
    races: int
    newTrios: int
    meanChanceNew: float
    brierNew: float
    # Always guessing the long-run share of new trios: the score to beat.
    baselineBrierNew: float | None = None
    baseRateNew: float | None = None
    topPickHits: int
    topPickExpected: float
    meanDriversRight: float
    boardRaces: int
    onBoard: int
    boardTopThree: int


class ScorecardNext(_Base):
    season: str
    round: str
    raceName: str
    stage: Literal["pre-quali", "post-quali"]
    chanceNew: float
    topPick: list[str]
    topPickProb: float


class Scorecard(_Base):
    totals: ScorecardTotals
    races: list[ScoredRace]
    next: ScorecardNext | None = None

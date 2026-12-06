"""Typed load/save for the committed ``data/*.json`` datasets.

``load_*`` returns validated model objects (builders use attribute access:
``combo.count``, ``combo.lastRace.season``). ``save_*`` validates the data the
compute scripts build and writes its **canonical schema serialization** (the
validated model, re-dumped) — byte-identical to a ``load_* -> dump`` round-trip,
so regenerating never reformats committed data and a payload that omits optional
fields still round-trips cleanly.

The bulky raw datasets in ``COMPACT`` are written single-line (no indent) to
keep the repo lean; everything else stays human-readable ``indent=2``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from .schemas import (
    Combo,
    ConstructorNames,
    ConstructorStandings,
    CurrentDrivers,
    DriverRaces,
    GridPenaltyRace,
    ModelEval,
    Overdue,
    Podigami,
    Podium,
    PredictionRecord,
    QualifyingEntry,
    RaceLink,
    RaceResult,
    RetirementRace,
    Schedule,
    Scorecard,
    Soulmates,
    StartingGridRace,
    UnconfirmedRound,
    Unlikeliest,
)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

# filename -> adapter for the whole-file shape (lists for podiums/combos, models otherwise)
REGISTRY: dict[str, TypeAdapter] = {
    "podiums.json": TypeAdapter(list[Podium]),
    "combos.json": TypeAdapter(list[Combo]),
    "soulmates.json": TypeAdapter(Soulmates),
    "current_drivers.json": TypeAdapter(CurrentDrivers),
    "driver_races.json": TypeAdapter(DriverRaces),
    "overdue.json": TypeAdapter(Overdue),
    "unlikeliest.json": TypeAdapter(Unlikeliest),
    "schedule.json": TypeAdapter(Schedule),
    "podigami.json": TypeAdapter(Podigami),
    "model_eval.json": TypeAdapter(ModelEval),
    "constructor_standings.json": TypeAdapter(ConstructorStandings),
    "constructor_names.json": TypeAdapter(ConstructorNames),
    "f1_race_links.json": TypeAdapter(dict[str, dict[str, RaceLink]]),
    "race_results.json": TypeAdapter(list[RaceResult]),
    "qualifying.json": TypeAdapter(list[QualifyingEntry]),
    "grid_penalties.json": TypeAdapter(list[GridPenaltyRace]),
    "retirements.json": TypeAdapter(list[RetirementRace]),
    "starting_grids.json": TypeAdapter(list[StartingGridRace]),
    "unconfirmed.json": TypeAdapter(list[UnconfirmedRound]),
    "prediction_log.json": TypeAdapter(list[PredictionRecord]),
    "scorecard.json": TypeAdapter(Scorecard),
}

# Bulky raw datasets written single-line to keep the repo (and git deltas) lean.
COMPACT = {"race_results.json", "qualifying.json", "prediction_log.json"}


def _load(name: str) -> Any:
    raw = json.loads((DATA_DIR / name).read_text(encoding="utf-8"))
    return REGISTRY[name].validate_python(raw)


def _save(name: str, data: Any) -> None:
    """Validate ``data``, then write its canonical schema serialization.

    We dump the *validated model* (not the raw input dict) so the bytes on disk
    are exactly what ``load_* -> dump`` reproduces. That makes the byte-identical
    round-trip hold by construction — even when a compute script omits optional
    fields (e.g. the constructor / v2 keys a driver entry drops when the overlay
    is off), which would otherwise be re-emitted as ``null`` on reload and break
    the contract. Committed data is already canonical, so regenerating a dataset
    still never reformats it.
    """
    adapter = REGISTRY[name]
    canonical = adapter.dump_python(adapter.validate_python(data), mode="json")
    if name in COMPACT:
        text = json.dumps(canonical, separators=(",", ":"), ensure_ascii=False)
    else:
        text = json.dumps(canonical, indent=2, ensure_ascii=False)
    (DATA_DIR / name).write_text(text, encoding="utf-8")


def load_podiums() -> list[Podium]:
    return _load("podiums.json")


def save_podiums(data: Any) -> None:
    _save("podiums.json", data)


def load_combos() -> list[Combo]:
    return _load("combos.json")


def save_combos(data: Any) -> None:
    _save("combos.json", data)


def load_soulmates() -> Soulmates:
    return _load("soulmates.json")


def save_soulmates(data: Any) -> None:
    _save("soulmates.json", data)


def load_current_drivers() -> CurrentDrivers:
    return _load("current_drivers.json")


def save_current_drivers(data: Any) -> None:
    _save("current_drivers.json", data)


def load_driver_races() -> DriverRaces:
    return _load("driver_races.json")


def save_driver_races(data: Any) -> None:
    _save("driver_races.json", data)


def load_overdue() -> Overdue:
    return _load("overdue.json")


def save_overdue(data: Any) -> None:
    _save("overdue.json", data)


def load_unlikeliest() -> Unlikeliest:
    return _load("unlikeliest.json")


def save_unlikeliest(data: Any) -> None:
    _save("unlikeliest.json", data)


def load_schedule() -> Schedule:
    return _load("schedule.json")


def save_schedule(data: Any) -> None:
    _save("schedule.json", data)


def load_podigami() -> Podigami:
    return _load("podigami.json")


def save_podigami(data: Any) -> None:
    _save("podigami.json", data)


def load_model_eval() -> ModelEval:
    return _load("model_eval.json")


def save_model_eval(data: Any) -> None:
    _save("model_eval.json", data)


def load_constructor_standings() -> ConstructorStandings:
    return _load("constructor_standings.json")


def save_constructor_standings(data: Any) -> None:
    _save("constructor_standings.json", data)


def load_constructor_names() -> ConstructorNames:
    return _load("constructor_names.json")


def save_constructor_names(data: Any) -> None:
    _save("constructor_names.json", data)


def load_race_links() -> dict[str, dict[str, RaceLink]]:
    return _load("f1_race_links.json")


def save_race_links(data: Any) -> None:
    _save("f1_race_links.json", data)


def load_race_results() -> list[RaceResult]:
    return _load("race_results.json")


def save_race_results(data: Any) -> None:
    _save("race_results.json", data)


def load_qualifying() -> list[QualifyingEntry]:
    return _load("qualifying.json")


def save_qualifying(data: Any) -> None:
    _save("qualifying.json", data)


def load_grid_penalties() -> list[GridPenaltyRace]:
    return _load("grid_penalties.json")


def save_grid_penalties(data: Any) -> None:
    _save("grid_penalties.json", data)


def load_retirements() -> list[RetirementRace]:
    return _load("retirements.json")


def save_retirements(data: Any) -> None:
    _save("retirements.json", data)


def load_unconfirmed() -> list[UnconfirmedRound]:
    return _load("unconfirmed.json")


def save_unconfirmed(data: Any) -> None:
    _save("unconfirmed.json", data)


def load_prediction_log() -> list[PredictionRecord]:
    return _load("prediction_log.json")


def save_prediction_log(data: Any) -> None:
    _save("prediction_log.json", data)


def load_scorecard() -> Scorecard:
    return _load("scorecard.json")


def save_scorecard(data: Any) -> None:
    _save("scorecard.json", data)


def load_starting_grids() -> list[StartingGridRace]:
    return _load("starting_grids.json")


def save_starting_grids(data: Any) -> None:
    _save("starting_grids.json", data)

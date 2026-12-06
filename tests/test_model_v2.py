"""Unit tests for the v2 dynamic Bayesian rating engine (pure math, no IO).

The observe_order expectations are hand-derived from the truncated
Plackett-Luce gradient/Hessian with equal priors (worths all 1), where
prefix sums reduce to simple fractions — see inline comments.
"""

import math

import pytest

from compute import model_v2
from compute.model_v2 import (
    DEFAULT_PARAMS_V2,
    REG_RESET_SEASONS,
    RatingEngine,
    classify_status,
    lineage_root,
)


def engine(**overrides):
    params = dict(DEFAULT_PARAMS_V2)
    params.update(overrides)
    return RatingEngine(params)


# --- params + constants -------------------------------------------------------


def test_default_params_have_exactly_the_locked_knobs():
    assert set(DEFAULT_PARAMS_V2) == {
        "sigma0_drv",
        "sigma0_con",
        "rookie_mu",
        "newteam_mu",
        "tau_drv",
        "tau_con",
        "season_var_drv",
        "season_var_con",
        "reg_var_con",
        "depth_race",
        "w_attr",
        "depth_qual",
        "w_qual",
        "rel_half_life",
        "chaos_gamma",
        "chaos_eta",
        "p_wild",
        "t_wild",
        "w_grid",
        "grid_circuit_beta",
        "grid_fit",
        "con_adapt_gain",
        "con_adapt_hl",
    }


def test_reg_reset_seasons_are_the_big_rule_changes():
    assert REG_RESET_SEASONS == {1961, 1966, 1989, 2009, 2014, 2022, 2026}


# --- lineage -------------------------------------------------------------------


def test_lineage_roots_track_team_rebrands():
    assert lineage_root("rb") == lineage_root("toro_rosso")
    assert lineage_root("alphatauri") == lineage_root("toro_rosso")
    assert lineage_root("aston_martin") == lineage_root("jordan")
    assert lineage_root("racing_point") == lineage_root("force_india")
    assert lineage_root("mercedes") == lineage_root("brawn")
    assert lineage_root("alpine") == lineage_root("benetton")


def test_lineage_root_is_identity_for_continuous_teams():
    assert lineage_root("ferrari") == "ferrari"
    assert lineage_root("mclaren") == "mclaren"
    assert lineage_root("williams") == "williams"


def test_engine_reuses_constructor_state_across_rebrand():
    eng = engine()
    st1 = eng.constructor("toro_rosso")
    st2 = eng.constructor("rb")
    assert st1 is st2


# --- status classification -----------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("Finished", "finished"),
        ("+1 Lap", "finished"),
        ("+2 Laps", "finished"),
        ("Lapped", "finished"),  # ran to the flag, laps down (old-style classification)
        ("Not classified", "finished"),  # insufficient distance, but the car survived
        ("Accident", "inc"),
        ("Collision", "inc"),
        ("Collision damage", "inc"),
        ("Spun off", "inc"),
        ("Physical", "inc"),  # driver-side condition, not a car failure
        ("Disqualified", "dsq"),
        ("Did not start", "excluded"),
        ("Did not qualify", "excluded"),
        ("Withdrew", "excluded"),
        ("Engine", "mech"),
        ("Gearbox", "mech"),
        ("Some brand new failure mode", "mech"),  # unknown strings default to mech
    ],
)
def test_classify_status(status, expected):
    assert classify_status(status) == expected


# --- observe_order: gradients and state movement -------------------------------


_ROOKIE = DEFAULT_PARAMS_V2["rookie_mu"]  # every fresh driver starts here; only
# the *delta* from this prior is the update the tests below measure.


def test_winner_gains_loser_drops_symmetrically():
    # m=2, equal priors: g = +-1/2, h = 1/4 for both -> exactly mirrored steps.
    eng = engine()
    eng.observe_order([("a", "car_a"), ("b", "car_b")])
    da, db = eng.driver("a"), eng.driver("b")
    assert (da.mu - _ROOKIE) > 0 > (db.mu - _ROOKIE)
    assert da.mu - _ROOKIE == pytest.approx(_ROOKIE - db.mu, rel=1e-12)
    v0 = DEFAULT_PARAMS_V2["sigma0_drv"] ** 2
    assert da.var < v0 and db.var < v0
    assert da.var == pytest.approx(db.var, rel=1e-12)


def test_attrition_sign_flips_direction():
    # sign=-1: first listed = first failure -> their rating must FALL.
    eng = engine()
    eng.observe_order([("a", "car_a"), ("b", "car_b")], sign=-1)
    assert eng.driver("a").mu < _ROOKIE < eng.driver("b").mu


def test_depth_truncation_treats_tail_as_unranked():
    # depth=1 over 3 equal entries: only stage 1 is scored, so both non-winners
    # get the identical (grad, hess) = (-1/3, 2/9) -> identical states.
    eng = engine()
    eng.observe_order([("a", "ca"), ("b", "cb"), ("c", "cc")], depth=1)
    b, c = eng.driver("b"), eng.driver("c")
    assert b.mu == pytest.approx(c.mu, rel=1e-12)
    assert b.var == pytest.approx(c.var, rel=1e-12)
    assert b.mu < _ROOKIE < eng.driver("a").mu


def test_weight_scales_the_update():
    full = engine()
    half = engine()
    full.observe_order([("a", "ca"), ("b", "cb")])
    half.observe_order([("a", "ca"), ("b", "cb")], weight=0.5)
    ratio = (half.driver("a").mu - _ROOKIE) / (full.driver("a").mu - _ROOKIE)
    assert 0.4 < ratio < 0.62  # ~half, softened by the Kalman denominator
    assert half.driver("a").var > full.driver("a").var  # weaker evidence -> less shrink


def test_constructor_gets_one_step_with_summed_gradient():
    # 4 equal entries; A (1st) and D (4th) share constructor X.
    # Hand-derived: g_X = 3/4 - 13/12 = -1/3, h_X = 3/16 + 95/144 = 61/72.
    eng = engine()
    eng.observe_order([("a", "x"), ("b", "y"), ("c", "z"), ("d", "x")])
    v0 = DEFAULT_PARAMS_V2["sigma0_con"] ** 2
    g_x, h_x = -1.0 / 3.0, 61.0 / 72.0
    expected_mu = DEFAULT_PARAMS_V2["newteam_mu"] + v0 * g_x / (1.0 + v0 * h_x)
    assert eng.constructor("x").mu == pytest.approx(expected_mu, rel=1e-9)
    assert eng.constructor("x").var == pytest.approx(v0 / (1.0 + v0 * h_x), rel=1e-9)


def test_observe_order_noops_on_degenerate_input():
    eng = engine()
    eng.observe_order([("a", "ca")])  # single entry: nothing to rank
    eng.observe_order([("a", "ca"), ("b", "cb")], weight=0.0)
    assert eng.driver("a").mu == DEFAULT_PARAMS_V2["rookie_mu"]
    assert eng.driver("a").var == DEFAULT_PARAMS_V2["sigma0_drv"] ** 2


# --- dynamics ------------------------------------------------------------------


def test_advance_race_adds_tau_squared():
    eng = engine()
    d, c = eng.driver("a"), eng.constructor("ca")
    vd, vc = d.var, c.var
    eng.advance_race()
    assert d.var == pytest.approx(vd + DEFAULT_PARAMS_V2["tau_drv"] ** 2)
    assert c.var == pytest.approx(vc + DEFAULT_PARAMS_V2["tau_con"] ** 2)


# --- adaptive constructor variance ---------------------------------------------


def _push(eng, order, n=1):
    """Observe ``order`` (winner first) n times; each entry is its own team."""
    entries = [(d, "car_" + d) for d in order]
    for _ in range(n):
        eng.observe_order(entries, depth=1, weight=1.0)


def test_zero_gain_reproduces_the_flat_tau_step():
    """gain=0 must be arithmetically identical to the pre-adaptive engine."""
    eng = engine(con_adapt_gain=0.0)
    _push(eng, ["a", "b"], n=4)  # a consistent drift the adaptive term would see
    c = eng.constructor("car_a")
    before = c.var
    eng.advance_race()
    assert c.var == pytest.approx(before + DEFAULT_PARAMS_V2["tau_con"] ** 2)


def test_alternating_results_cancel_and_leave_the_step_flat():
    """Noise pushes the mean both ways; the signed EWMA nets out near zero."""
    eng = engine(con_adapt_gain=1.0, con_adapt_hl=4.0)
    for _ in range(6):
        _push(eng, ["a", "b"])
        _push(eng, ["b", "a"])
    c = eng.constructor("car_a")
    before = c.var
    eng.advance_race()
    step = c.var - before
    flat = DEFAULT_PARAMS_V2["tau_con"] ** 2
    assert step == pytest.approx(flat, rel=0.25)


def test_consistent_drift_inflates_the_step():
    """A car climbing the order every race must diffuse faster than a flat one."""
    drifting = engine(con_adapt_gain=1.0, con_adapt_hl=4.0)
    _push(drifting, ["a", "b"], n=5)
    steady = engine(con_adapt_gain=1.0, con_adapt_hl=4.0)
    steady.constructor("car_a")

    def step_of(eng):
        c = eng.constructor("car_a")
        before = c.var
        eng.advance_race()
        return c.var - before

    assert step_of(drifting) > step_of(steady) * 1.5


def test_adaptive_step_is_clamped_at_the_ceiling():
    """Even a violent drift cannot exceed ADAPT_CEIL x the flat step."""
    eng = engine(con_adapt_gain=50.0, con_adapt_hl=8.0)
    _push(eng, ["a", "b"], n=20)
    c = eng.constructor("car_a")
    c.var = 0.01  # keep the clamp, not _VAR_MAX, the binding constraint
    before = c.var
    eng.advance_race()
    step = c.var - before
    flat = DEFAULT_PARAMS_V2["tau_con"] ** 2
    assert step <= flat * model_v2.ADAPT_CEIL + 1e-12
    assert step > flat  # the ceiling is genuinely engaged, not a no-op


def test_drift_is_tracked_per_constructor_lineage():
    """Two teams in the same race get their own drift, not a shared one."""
    eng = engine(con_adapt_gain=1.0, con_adapt_hl=4.0)
    _push(eng, ["a", "b"], n=5)
    up, down = eng.constructor("car_a"), eng.constructor("car_b")
    up.var = down.var = 0.05
    eng.advance_race()
    # Both drifted (in opposite directions) so both inflate; the point is that
    # they are tracked separately rather than collapsing to one number.
    assert eng._con_drift["car_a"] > 0.0
    assert eng._con_drift["car_b"] < 0.0


def test_advance_season_inflates_more_on_regulation_reset():
    p = DEFAULT_PARAMS_V2
    reg, normal = engine(), engine()
    for eng in (reg, normal):
        eng.driver("a")
        eng.constructor("ca")
    v_drv = reg.driver("a").var
    v_con = reg.constructor("ca").var

    reg.advance_season(2022)  # regulation reset year
    normal.advance_season(2021)

    assert reg.driver("a").var == pytest.approx(v_drv + p["season_var_drv"])
    assert normal.driver("a").var == pytest.approx(v_drv + p["season_var_drv"])
    assert normal.constructor("ca").var == pytest.approx(v_con + p["season_var_con"])
    assert reg.constructor("ca").var == pytest.approx(
        v_con + p["season_var_con"] + p["reg_var_con"]
    )


def test_priors_are_the_configured_ones():
    eng = engine()
    assert eng.driver("rookie").mu == DEFAULT_PARAMS_V2["rookie_mu"]
    assert eng.constructor("newteam").mu == DEFAULT_PARAMS_V2["newteam_mu"]
    mu_s, var_s = eng.combined("rookie", "newteam")
    assert mu_s == pytest.approx(DEFAULT_PARAMS_V2["rookie_mu"] + DEFAULT_PARAMS_V2["newteam_mu"])
    assert var_s == pytest.approx(
        DEFAULT_PARAMS_V2["sigma0_drv"] ** 2 + DEFAULT_PARAMS_V2["sigma0_con"] ** 2
    )


def test_variance_never_leaves_clamp_bounds():
    eng = engine(sigma0_drv=10.0)  # var 100 would exceed the ceiling
    assert eng.driver("a").var <= 25.0
    for _ in range(200):
        eng.observe_order([("a", "ca"), ("b", "cb")])
    assert eng.driver("a").var >= 1e-6


# --- model_v2 exposes the v1 set-probability bridge ----------------------------


def test_v1_bridge_functions_are_reexported():
    # predict_race (Task 7) must share the exact 6-permutation math with v1.
    assert model_v2.model.pl_set_prob is not None
    assert model_v2.model.all_set_probs is not None


# --- ReliabilityTracker ---------------------------------------------------------


def _steady_field(n_teams=8):
    """Rows for a stable background field: one clean finisher per team."""
    return [(f"bg{i}", f"bgcar{i}", "finished") for i in range(n_teams)]


def test_fresh_driver_gets_the_era_rate():
    tr = model_v2.ReliabilityTracker(half_life=20.0)
    # Establish a nonzero era: every race one background driver has a mech DNF.
    for _ in range(30):
        tr.observe_race(_steady_field() + [("crasher", "fragile", "mech")])
    fresh = tr.p_finish("never_seen", "never_seen_car")
    seasoned_clean = tr.p_finish("bg0", "bgcar0")
    assert 0.5 < fresh < 1.0
    # A driver with a long clean record must beat the era prior.
    assert seasoned_clean > fresh


def test_constructor_mech_dnfs_hit_both_of_its_drivers():
    tr = model_v2.ReliabilityTracker(half_life=20.0)
    for _ in range(20):
        tr.observe_race(
            _steady_field()
            + [("d1", "weakcar", "mech"), ("d2", "weakcar", "finished")]
            + [("d3", "strongcar", "finished"), ("d4", "strongcar", "finished")]
        )
    # d2 never failed personally, but the shared car drags them down too.
    assert tr.p_finish("d2", "weakcar") < tr.p_finish("d4", "strongcar")
    assert tr.p_finish("d1", "weakcar") < tr.p_finish("d3", "strongcar")


def test_incident_hazard_is_personal_not_car_wide():
    tr = model_v2.ReliabilityTracker(half_life=20.0)
    for _ in range(20):
        tr.observe_race(
            _steady_field() + [("wild", "shared", "inc"), ("calm", "shared", "finished")]
        )
    assert tr.p_finish("wild", "shared") < tr.p_finish("calm", "shared")


def test_old_dnf_decays_toward_the_era_rate():
    hl = 10.0
    tr = model_v2.ReliabilityTracker(half_life=hl)
    for _ in range(20):  # warm up a stable era
        tr.observe_race(_steady_field() + [("someone", "somecar", "mech")])
    # "a" and "b" join; "a" crashes once, then both run clean.
    tr.observe_race(_steady_field() + [("a", "cara", "inc"), ("b", "carb", "finished")])
    gap_early = tr.p_finish("b", "carb") - tr.p_finish("a", "cara")
    for _ in range(int(hl)):
        tr.observe_race(
            _steady_field()
            + [("a", "cara", "finished"), ("b", "carb", "finished"), ("someone", "somecar", "mech")]
        )
    gap_late = tr.p_finish("b", "carb") - tr.p_finish("a", "cara")
    assert 0 < gap_late < 0.7 * gap_early  # the lone incident's pull has ~halved


def test_dsq_counts_as_a_clean_start_for_reliability():
    tr = model_v2.ReliabilityTracker(half_life=20.0)
    for _ in range(15):
        tr.observe_race(_steady_field() + [("naughty", "finecar", "dsq")])
    # DSQ is a classification event, not a car failure: no reliability penalty.
    assert tr.p_finish("naughty", "finecar") >= tr.p_finish("bg0", "bgcar0") - 1e-9


# --- CircuitStats ----------------------------------------------------------------


def test_unknown_circuit_is_neutral():
    cs = model_v2.CircuitStats()
    assert cs.temp("nowhere", eta=1.0) == 1.0
    assert cs.dnf_logodds_delta("nowhere") == 0.0


def test_high_displacement_circuit_gets_higher_temperature():
    cs = model_v2.CircuitStats()
    for _ in range(20):
        cs.observe_race("calm", starters=20, dnfs=2, mean_disp=2.0)
        cs.observe_race("wild", starters=20, dnfs=2, mean_disp=6.0)
    assert cs.temp("wild", eta=1.0) > 1.0
    assert cs.temp("wild", eta=1.0) > cs.temp("calm", eta=1.0)
    # eta < 1 softens the deviation from neutral
    assert 1.0 < cs.temp("wild", eta=0.5) < cs.temp("wild", eta=1.0)


def test_dnf_delta_positive_for_attritional_circuit_and_shrunk_by_visits():
    seasoned = model_v2.CircuitStats()
    for _ in range(20):
        seasoned.observe_race("normal", starters=20, dnfs=2, mean_disp=None)
        seasoned.observe_race("carnage", starters=20, dnfs=8, mean_disp=None)
    one_visit = model_v2.CircuitStats()
    for _ in range(20):
        one_visit.observe_race("normal", starters=20, dnfs=2, mean_disp=None)
    one_visit.observe_race("carnage", starters=20, dnfs=8, mean_disp=None)

    assert seasoned.dnf_logodds_delta("carnage") > 0
    assert seasoned.dnf_logodds_delta("normal") < 0
    # One visit must be shrunk much closer to neutral than twenty.
    assert 0 < one_visit.dnf_logodds_delta("carnage") < seasoned.dnf_logodds_delta("carnage")


def test_temperature_clamps_hold_under_extreme_displacement():
    cs = model_v2.CircuitStats()
    for _ in range(50):
        cs.observe_race("insane", starters=20, dnfs=0, mean_disp=50.0)
        cs.observe_race("frozen", starters=20, dnfs=0, mean_disp=0.01)
    assert cs.temp("insane", eta=1.0) <= 2.2
    assert cs.temp("frozen", eta=1.0) >= 0.5


def test_disp_ratio_neutral_for_unknown_circuit():
    cs = model_v2.CircuitStats()
    assert cs.disp_ratio("nowhere") == 1.0


def test_temp_equals_disp_ratio_to_eta():
    cs = model_v2.CircuitStats()
    # calm circuit: half the displacement of the global average
    for _ in range(10):
        cs.observe_race("calm", starters=20, dnfs=2, mean_disp=1.0)
        cs.observe_race("wild", starters=20, dnfs=2, mean_disp=3.0)
    r = cs.disp_ratio("calm")
    assert 0.5 <= r < 1.0  # below the global mean, inside the clamp
    assert cs.temp("calm", 0.7) == pytest.approx(r**0.7)
    assert cs.temp("calm", 0.0) == pytest.approx(1.0)
    assert cs.disp_ratio("wild") > 1.0


# --- grid_offsets ---------------------------------------------------------------


def _gparams(w=0.2, beta=0.5):
    return dict(DEFAULT_PARAMS_V2, w_grid=w, grid_circuit_beta=beta)


def test_grid_offsets_centered_and_monotone():
    qpos = {f"d{g}": g for g in range(1, 11)}
    offs = model_v2.grid_offsets(qpos, 1.0, _gparams())
    assert sum(offs.values()) == pytest.approx(0.0, abs=1e-12)  # zero-sum across the field
    vals = [offs[f"d{g}"] for g in range(1, 11)]
    assert vals == sorted(vals, reverse=True)  # pole gets the biggest boost
    # log decay: the P1-P2 gap dwarfs the P9-P10 gap
    assert (vals[0] - vals[1]) > 3 * (vals[8] - vals[9])


def test_grid_offsets_circuit_modulation_direction():
    qpos = {"a": 1, "b": 2, "c": 3}
    p = _gparams(beta=1.0)
    monaco = model_v2.grid_offsets(qpos, 0.5, p)  # processional -> amplified
    neutral = model_v2.grid_offsets(qpos, 1.0, p)
    chaotic = model_v2.grid_offsets(qpos, 2.0, p)  # high churn -> dampened
    assert monaco["a"] > neutral["a"] > chaotic["a"]
    # beta=0 switches the modulation off entirely
    flat = _gparams(beta=0.0)
    assert model_v2.grid_offsets(qpos, 0.5, flat) == model_v2.grid_offsets(qpos, 2.0, flat)


def test_grid_offsets_zero_weight_and_empty():
    qpos = {"a": 1, "b": 2, "c": 3}
    assert model_v2.grid_offsets(qpos, 1.0, _gparams(w=0.0)) == {"a": 0.0, "b": 0.0, "c": 0.0}
    assert model_v2.grid_offsets({}, 1.0, _gparams()) == {}


# --- start_slots ------------------------------------------------------------------


def _grow(did, grid):
    return {"driverId": did, "grid": grid}


def test_start_slots_close_the_gap_a_missing_car_leaves():
    # the car that qualified 2nd never took the start: everyone behind moves up
    rows = [_grow("a", 1), _grow("c", 3), _grow("d", 4)]
    assert model_v2.start_slots(rows) == {"a": 1, "c": 2, "d": 3}


def test_start_slots_put_pit_lane_starts_behind_the_grid_in_quali_order():
    rows = [_grow("z", 0), _grow("b", 2), _grow("y", 0), _grow("a", 1)]
    assert model_v2.start_slots(rows, {"z": 3, "y": 9}) == {"a": 1, "b": 2, "z": 3, "y": 4}


def test_start_slots_never_read_the_row_order():
    # rows arrive in finishing order, so reading it would leak the result into
    # the grid: with no qualifying order to go by, driverId settles the pit lane
    rows = [_grow("z", 0), _grow("b", 2), _grow("y", 0), _grow("a", 1)]
    assert model_v2.start_slots(rows) == {"a": 1, "b": 2, "y": 3, "z": 4}
    assert model_v2.start_slots(list(reversed(rows))) == model_v2.start_slots(rows)


def test_start_slots_settle_a_shared_grid_number_by_driver_id():
    # the classification sometimes gives two cars the same grid number
    rows = [_grow("zed", 3), _grow("amy", 3), _grow("bob", 1)]
    assert model_v2.start_slots(rows) == {"bob": 1, "amy": 2, "zed": 3}


def _srow(did, status):
    return {"driverId": did, "status": status}


def test_starters_drop_non_starters_and_keep_a_shared_drives_first_start():
    rows = [
        _srow("a", "Finished"),
        _srow("b", "Did not start"),
        _srow("b", "+1 Lap"),  # b's car was taken over: his first row that started
        _srow("a", "Engine"),  # a's second (shared) row is dropped
        _srow("c", "Withdrew"),
    ]
    assert model_v2.starters(rows) == [rows[0], rows[2]]


def test_start_slots_empty_without_any_grid_on_record():
    assert model_v2.start_slots([_grow("a", 0), _grow("b", 0)]) == {}
    assert model_v2.start_slots([]) == {}


def test_start_slots_keep_a_shared_cars_first_row():
    rows = [_grow("a", 1), _grow("b", 2), _grow("a", 5)]
    assert model_v2.start_slots(rows) == {"a": 1, "b": 2}


# --- observe_order offsets --------------------------------------------------------


_ORDER3 = [("a", "ca"), ("b", "cb"), ("c", "cc")]


def test_offsets_of_zero_change_nothing():
    plain, zero = engine(), engine()
    plain.observe_order(_ORDER3)
    zero.observe_order(_ORDER3, offsets=[0.0, 0.0, 0.0])
    for d, c in _ORDER3:
        assert zero.driver(d).mu == plain.driver(d).mu
        assert zero.constructor(c).var == plain.constructor(c).var


def test_a_common_offset_changes_nothing():
    # worths are relative: the same constant on every entry is no information
    plain, shifted = engine(), engine()
    plain.observe_order(_ORDER3)
    shifted.observe_order(_ORDER3, offsets=[0.7, 0.7, 0.7])
    for d, _ in _ORDER3:
        assert shifted.driver(d).mu == pytest.approx(plain.driver(d).mu)


def test_an_expected_win_teaches_less_than_an_upset():
    order = [("a", "ca"), ("b", "cb")]
    plain, helped, hindered = engine(), engine(), engine()
    plain.observe_order(order)
    helped.observe_order(order, offsets=[1.0, -1.0])  # the winner had the better slot
    hindered.observe_order(order, offsets=[-1.0, 1.0])  # the winner came from behind

    def gain(eng):
        return eng.driver("a").mu - DEFAULT_PARAMS_V2["rookie_mu"]

    assert 0.0 < gain(helped) < gain(plain) < gain(hindered)


# --- HistoryFilter ----------------------------------------------------------------


def _rrow(did, cid, grid, pos, laps, status):
    return {
        "driverId": did,
        "constructorId": cid,
        "grid": grid,
        "position": pos,
        "laps": laps,
        "status": status,
    }


def _rrace(season, rnd, circuit, rows):
    return {
        "season": str(season),
        "round": str(rnd),
        "raceName": f"Race {rnd}",
        "date": "",
        "circuitId": circuit,
        "results": rows,
    }


def _two_car_race(season, rnd, winner, loser):
    return _rrace(
        season,
        rnd,
        "somewhere",
        [
            _rrow(winner, "car_" + winner, 1, 1, 50, "Finished"),
            _rrow(loser, "car_" + loser, 2, 2, 50, "Finished"),
        ],
    )


def test_step_snapshot_predates_the_race_outcome():
    hf = model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2))
    for rnd in range(1, 6):
        hf.step(_two_car_race(2020, rnd, "champ", "underdog"), None)
    # Underdog finally wins round 6 - but the snapshot must not know that yet.
    snap = hf.step(_two_car_race(2020, 6, "underdog", "champ"), None)
    assert snap["drivers"]["champ"][0] > snap["drivers"]["underdog"][0]
    assert snap["season"] == 2020
    # ...while the engine, after the update, has narrowed the gap.
    gap_before = snap["drivers"]["champ"][0] - snap["drivers"]["underdog"][0]
    gap_after = hf.engine.driver("champ").mu - hf.engine.driver("underdog").mu
    assert gap_after < gap_before


def test_step_applies_race_vs_season_dynamics():
    p = dict(DEFAULT_PARAMS_V2)
    hf = model_v2.HistoryFilter(p)
    hf.step(_two_car_race(2020, 1, "a", "b"), None)
    var_after_r1 = hf.engine.driver("a").var + hf.engine.constructor("car_a").var

    snap2 = hf.step(_two_car_race(2020, 2, "a", "b"), None)
    assert snap2["drivers"]["a"][1] == pytest.approx(
        var_after_r1 + p["tau_drv"] ** 2 + p["tau_con"] ** 2
    )
    var_after_r2 = hf.engine.driver("a").var + hf.engine.constructor("car_a").var

    snap3 = hf.step(_two_car_race(2021, 1, "a", "b"), None)  # 2021: no reg reset
    assert snap3["drivers"]["a"][1] == pytest.approx(
        var_after_r2 + p["season_var_drv"] + p["season_var_con"]
    )


def _quali(season, rnd, order):
    return {
        "season": str(season),
        "round": str(rnd),
        "results": [
            {"driverId": d, "constructorId": "car_" + d, "position": i + 1}
            for i, d in enumerate(order)
        ],
    }


def test_snapshot_after_quali_sees_the_quali_shock():
    # 5 races of champ>underdog; round 6 quali flips the order.
    pre, post = (model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2)) for _ in range(2))
    for rnd in range(1, 6):
        race = _two_car_race(2020, rnd, "champ", "underdog")
        pre.step(race, _quali(2020, rnd, ["champ", "underdog"]))
        post.step(race, _quali(2020, rnd, ["champ", "underdog"]))
    race6 = _two_car_race(2020, 6, "underdog", "champ")
    q6 = _quali(2020, 6, ["underdog", "champ"])
    snap_pre = pre.step(race6, q6)
    snap_post = post.step(race6, q6, snapshot_after_quali=True)
    # pre-quali snapshot can't know about the shock; post-quali one narrows the gap
    gap_pre = snap_pre["drivers"]["champ"][0] - snap_pre["drivers"]["underdog"][0]
    gap_post = snap_post["drivers"]["champ"][0] - snap_post["drivers"]["underdog"][0]
    assert gap_post < gap_pre
    # the quali is observed exactly once either way: end states must agree
    assert pre.engine.driver("champ").mu == pytest.approx(post.engine.driver("champ").mu)
    assert pre.engine.driver("underdog").var == pytest.approx(post.engine.driver("underdog").var)


def test_snapshot_carries_disp_ratio():
    # The snapshot always exposes a disp_ratio, and it is neutral (1.0) here:
    # round 1 is the circuit's first visit (unknown), and _two_car_race has both
    # cars finish at their grid slot, so there is no displacement to measure.
    hf = model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2))
    snap = hf.step(_two_car_race(2020, 1, "a", "b"), None)
    assert snap["disp_ratio"] == 1.0  # first visit: neutral
    snap2 = hf.step(_two_car_race(2020, 2, "a", "b"), None)
    assert snap2["disp_ratio"] == 1.0  # no grid->finish displacement recorded


def test_dsq_and_dns_channel_visibility():
    p = dict(DEFAULT_PARAMS_V2)
    hf = model_v2.HistoryFilter(p)
    race = _rrace(
        2020,
        1,
        "somewhere",
        [
            _rrow("winner", "cw", 1, 1, 50, "Finished"),
            _rrow("second", "cs", 2, 2, 50, "Finished"),
            _rrow("cheat", "cc", 3, None, 50, "Disqualified"),
            _rrow("ghost", "cg", 0, None, 0, "Did not start"),
        ],
    )
    hf.step(race, None)
    # DSQ: absent from pace and attrition -> rating untouched...
    assert hf.engine.driver("cheat").mu == p["rookie_mu"]
    # ...but visible to reliability as a clean start (same as the winner's record).
    assert hf.reliability.p_finish("cheat", "cc") == pytest.approx(
        hf.reliability.p_finish("winner", "cw")
    )
    # DNS: absent everywhere - rating untouched AND reliability never saw them.
    assert hf.engine.driver("ghost").mu == p["rookie_mu"]
    assert hf.reliability.p_finish("ghost", "cg") == pytest.approx(
        hf.reliability.p_finish("total_stranger", "strange_car")
    )


def test_attrition_order_and_pace_direction():
    # The tuner zeroed w_attr in the shipped defaults; force the channel on
    # here because this test verifies the attrition *mechanism* itself.
    p = dict(DEFAULT_PARAMS_V2, w_attr=0.5)
    hf = model_v2.HistoryFilter(p)
    race = _rrace(
        2020,
        1,
        "somewhere",
        [
            _rrow("a", "ca", 1, 1, 50, "Finished"),
            _rrow("b", "cb", 2, 2, 50, "Finished"),
            _rrow("c", "cc", 3, 3, 50, "Finished"),
            _rrow("d", "cd", 4, None, 10, "Engine"),
            _rrow("e", "ce", 5, None, 5, "Engine"),
        ],
    )
    hf.step(race, None)
    drv = hf.engine.driver
    # Pace: finishing order is respected.
    assert drv("a").mu > drv("b").mu > drv("c").mu
    # Attrition: e failed before d, so e is punished harder; both fell below prior.
    assert drv("e").mu < drv("d").mu < p["rookie_mu"]


def test_qualifying_channel_moves_ratings():
    on = model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2))
    off = model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2, w_qual=0.0))
    race = _two_car_race(2020, 1, "a", "b")
    quali = {
        "season": "2020",
        "round": "1",
        "results": [
            {"driverId": "b", "constructorId": "car_b", "position": 1},
            {"driverId": "a", "constructorId": "car_a", "position": 2},
        ],
    }
    on.step(race, quali)
    off.step(race, quali)
    # b out-qualified a, so with the quali channel on, b must end up better off.
    assert on.engine.driver("b").mu > off.engine.driver("b").mu
    assert on.engine.driver("a").mu < off.engine.driver("a").mu


# --- grid-aware pass ----------------------------------------------------------------


def _race_from(season, rnd, finish, grid):
    """``finish``: drivers in finishing order; ``grid``: driver -> the slot he started from."""
    return _rrace(
        season,
        rnd,
        "somewhere",
        [_rrow(d, "car_" + d, grid[d], i + 1, 50, "Finished") for i, d in enumerate(finish)],
    )


_FROM_POLE = {"a": 1, "b": 2, "c": 3}
_FROM_LAST = {"a": 3, "b": 2, "c": 1}


def test_plain_pass_ignores_the_grid():
    front, back = (model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2)) for _ in range(2))
    front.step(_race_from(2020, 1, ["a", "b", "c"], _FROM_POLE))
    back.step(_race_from(2020, 1, ["a", "b", "c"], _FROM_LAST))
    for d in "abc":
        assert front.engine.driver(d).mu == back.engine.driver(d).mu


def test_grid_aware_pass_credits_a_win_from_last_more_than_one_from_pole():
    p = dict(DEFAULT_PARAMS_V2)
    front, back = (model_v2.HistoryFilter(p, grid_aware=True) for _ in range(2))
    front.step(_race_from(2020, 1, ["a", "b", "c"], _FROM_POLE))
    back.step(_race_from(2020, 1, ["a", "b", "c"], _FROM_LAST))
    # the same win is worth more from the back...
    assert back.engine.driver("a").mu > front.engine.driver("a").mu
    # ...and finishing last costs more from pole than from the back
    assert back.engine.driver("c").mu < front.engine.driver("c").mu


def test_grid_aware_pass_leaves_the_snapshot_alone():
    # the flag changes what a result teaches, never what was known before it
    p = dict(DEFAULT_PARAMS_V2)
    plain, aware = model_v2.HistoryFilter(p), model_v2.HistoryFilter(p, grid_aware=True)
    race = _race_from(2020, 1, ["a", "b", "c"], _FROM_LAST)
    assert aware.step(race) == plain.step(race)


def test_grid_aware_pass_with_no_share_is_the_plain_pass():
    p = dict(DEFAULT_PARAMS_V2, grid_fit=0.0)
    plain, aware = model_v2.HistoryFilter(p), model_v2.HistoryFilter(p, grid_aware=True)
    for rnd in range(1, 4):
        race = _race_from(2020, rnd, ["a", "b", "c"], _FROM_LAST)
        plain.step(race)
        aware.step(race)
    for d in "abc":
        assert aware.engine.driver(d).mu == plain.engine.driver(d).mu
        assert aware.engine.constructor("car_" + d).var == plain.engine.constructor("car_" + d).var


def test_grid_aware_pass_needs_the_grid_term_itself():
    p = dict(DEFAULT_PARAMS_V2, w_grid=0.0)
    plain, aware = model_v2.HistoryFilter(p), model_v2.HistoryFilter(p, grid_aware=True)
    race = _race_from(2020, 1, ["a", "b", "c"], _FROM_LAST)
    plain.step(race)
    aware.step(race)
    assert aware.engine.driver("a").mu == plain.engine.driver("a").mu


def test_grid_aware_pass_falls_back_when_a_race_has_no_grid():
    p = dict(DEFAULT_PARAMS_V2)
    plain, aware = model_v2.HistoryFilter(p), model_v2.HistoryFilter(p, grid_aware=True)
    race = _race_from(2020, 1, ["a", "b", "c"], {"a": 0, "b": 0, "c": 0})
    plain.step(race)
    aware.step(race)
    for d in "abc":
        assert aware.engine.driver(d).mu == plain.engine.driver(d).mu


def test_grid_aware_pass_orders_the_pit_lane_by_qualifying():
    # b and c both start from the pit lane, so only qualifying says who lined up
    # ahead. Quali channel off, so the order can reach the ratings only this way.
    p = dict(DEFAULT_PARAMS_V2, w_qual=0.0)
    race = _race_from(2020, 1, ["a", "b", "c"], {"a": 1, "b": 0, "c": 0})
    b_ahead, b_behind = (model_v2.HistoryFilter(p, grid_aware=True) for _ in range(2))
    b_ahead.step(race, _quali(2020, 1, ["a", "b", "c"]))
    b_behind.step(race, _quali(2020, 1, ["a", "c", "b"]))
    # beating c is worth more to b when c had the slot in front
    assert b_behind.engine.driver("b").mu > b_ahead.engine.driver("b").mu


# --- predict_race -------------------------------------------------------------------


_MUS = {"a": 0.5, "b": 0.2, "c": 0.0, "d": -0.3, "e": -0.6}


def _predict(p_fin_a=1.0, seen=frozenset()):
    import math as _math

    params = dict(DEFAULT_PARAMS_V2, p_wild=0.0)
    entrants = sorted(_MUS)
    mu_var = {d: (m, 0.0) for d, m in _MUS.items()}
    p_fin = dict.fromkeys(_MUS, 1.0)
    p_fin["a"] = p_fin_a
    return model_v2.predict_race(entrants, mu_var, p_fin, 1.0, params, set(seen), n_draws=64), _math


def test_predict_race_bridge_matches_v1_closed_form():
    out, math_ = _predict()
    lam = {d: math_.exp(m) for d, m in _MUS.items()}
    exact = model_v2.model.all_set_probs(lam, sorted(_MUS))
    assert out["draws_used"] == 64
    assert sum(out["trio_probs"].values()) == pytest.approx(1.0, abs=1e-9)
    for trio, p in exact.items():
        assert out["trio_probs"][trio] == pytest.approx(p, abs=1e-9)


def test_predict_race_p_new_is_exact_complement_of_seen():
    seen = {("a", "b", "c"), ("c", "d", "e")}
    out, _ = _predict(seen=seen)
    expected = 1.0 - out["trio_probs"][("a", "b", "c")] - out["trio_probs"][("c", "d", "e")]
    assert out["p_new"] == pytest.approx(expected, abs=1e-12)
    assert all(t not in seen for t, _ in out["ranked_new"])
    probs = [p for _, p in out["ranked_new"]]
    assert probs == sorted(probs, reverse=True)


def test_predict_race_is_deterministic():
    out1, _ = _predict(seen={("a", "b", "c")})
    out2, _ = _predict(seen={("a", "b", "c")})
    assert out1 == out2


def test_predict_race_dnf_risk_drains_a_drivers_trios():
    sure, _ = _predict(p_fin_a=1.0)
    risky, _ = _predict(p_fin_a=0.5)
    assert risky["trio_probs"][("a", "b", "c")] < sure["trio_probs"][("a", "b", "c")]
    # mass moves to trios without a
    assert risky["trio_probs"][("b", "c", "d")] > sure["trio_probs"][("b", "c", "d")]


# --- constructor gauge ------------------------------------------------------------

_FIELD = [(f"d{t}{s}", f"t{t}") for t in range(1, 11) for s in (0, 1)]


def _grid_race(season, rnd, order):
    rows = [_rrow(did, cid, i + 1, i + 1, 50, "Finished") for i, (did, cid) in enumerate(order)]
    return _rrace(season, rnd, "somewhere", rows)


def _settled_field(seasons=20, rounds=10):
    """A long history with a stable pecking order — where the scale drifts."""
    hf = model_v2.HistoryFilter(dict(DEFAULT_PARAMS_V2))
    for season in range(2000, 2000 + seasons):
        for rnd in range(1, rounds + 1):
            hf.step(_grid_race(season, rnd, _FIELD))
    return hf


def _field_median(hf):
    mus = sorted(hf.engine.constructor(f"t{t}").mu for t in range(1, 11))
    return 0.5 * (mus[4] + mus[5])


def test_recenter_subtracts_one_common_offset():
    # Re-centring is a gauge fix, so it may not change any rating *difference*.
    eng = engine()
    eng.observe_order([("a", "x"), ("b", "y"), ("c", "z")])
    before = {c: eng.constructor(c).mu for c in "xyz"}
    var_before = {c: eng.constructor(c).var for c in "xyz"}
    eng.recenter(["x", "y", "z"])
    shifts = {round(before[c] - eng.constructor(c).mu, 12) for c in "xyz"}
    assert len(shifts) == 1
    assert all(eng.constructor(c).var == var_before[c] for c in "xyz")


def test_recenter_puts_the_field_median_at_the_origin():
    eng = engine()
    eng.observe_order([("a", "x"), ("b", "y"), ("c", "z")])
    eng.recenter(["x", "y", "z"])
    assert sorted(eng.constructor(c).mu for c in "xyz")[1] == pytest.approx(0.0, abs=1e-12)


def test_recenter_moves_constructors_that_are_not_racing():
    # A dormant team must keep its place relative to the field that is racing.
    eng = engine()
    eng.observe_order([("a", "x"), ("b", "y"), ("c", "z")])
    dormant = eng.constructor("mothballed")
    gap = dormant.mu - eng.constructor("x").mu
    eng.recenter(["x", "y", "z"])
    assert dormant.mu - eng.constructor("x").mu == pytest.approx(gap, rel=1e-12)


def test_recenter_follows_the_lineage_root():
    eng = engine()
    eng.observe_order([("a", "toro_rosso"), ("b", "y"), ("c", "z")])
    eng.recenter(["rb", "y", "z"])  # same lineage as toro_rosso
    assert sorted(eng.constructor(c).mu for c in ("minardi", "y", "z"))[1] == pytest.approx(
        0.0, abs=1e-12
    )


def test_constructor_scale_stays_anchored_over_a_long_history():
    # Ungauged, the constructor field drifts decade on decade, which silently
    # invalidates newteam_mu — an offset expressed on the absolute scale.
    assert abs(_field_median(_settled_field())) < 0.5


def test_a_debutant_enters_a_fixed_distance_below_the_settled_field():
    hf = _settled_field()
    seed = hf.engine.constructor("newco").mu
    assert seed - _field_median(hf) == pytest.approx(DEFAULT_PARAMS_V2["newteam_mu"], abs=1e-9)


def test_a_debutant_running_last_all_season_is_rated_last():
    hf = _settled_field()
    order = _FIELD + [("d7", "newco"), ("d8", "newco")]
    for rnd in range(1, 15):
        hf.step(_grid_race(2020, rnd, order))
    slowest = min(hf.engine.constructor(f"t{t}").mu for t in range(1, 11))
    assert hf.engine.constructor("newco").mu < slowest


def test_locked_priors_carry_their_derivation():
    # Both were re-derived in PR "power ranking" (2026-09-07); see model_v2's
    # DEFAULT_PARAMS_V2 comments for the evidence behind each.
    assert DEFAULT_PARAMS_V2["sigma0_drv"] == 1.0
    assert DEFAULT_PARAMS_V2["newteam_mu"] == -2.0


# --- lights-out ratings (grid term folded into the means) ---------------------


def _row(did, grid, pos, status="Finished"):
    return {
        "driverId": did,
        "constructorId": "x",
        "grid": grid,
        "position": pos,
        "laps": 10,
        "status": status,
    }


def test_lights_out_means_adds_grid_offsets_from_the_classification():
    race = {"results": [_row("a", 2, 1), _row("b", 1, 2)]}
    mu = {"a": (0.0, 0.5), "b": (0.0, 0.5)}
    params = dict(DEFAULT_PARAMS_V2)
    out = model_v2.lights_out_means(mu, race, None, 1.0, params)
    offs = model_v2.grid_offsets({"b": 1, "a": 2}, 1.0, params)
    assert out == {"a": (offs["a"], 0.5), "b": (offs["b"], 0.5)}
    assert out["b"][0] > out["a"][0]  # pole beats P2


def test_lights_out_means_ignores_drivers_outside_mu_var():
    # "z" started from pole but has no rating: it must not push "a" and "b"
    # down a slot, so the result equals the two-car race above.
    race = {"results": [_row("z", 1, 3), _row("a", 3, 1), _row("b", 2, 2)]}
    mu = {"a": (0.0, 0.5), "b": (0.0, 0.5)}
    params = dict(DEFAULT_PARAMS_V2)
    out = model_v2.lights_out_means(mu, race, None, 1.0, params)
    offs = model_v2.grid_offsets({"b": 1, "a": 2}, 1.0, params)
    assert set(out) == set(mu)
    assert out == {"a": (offs["a"], 0.5), "b": (offs["b"], 0.5)}


def test_lights_out_means_falls_back_to_qualifying_without_a_grid():
    race = {"results": [_row("a", 0, 1), _row("b", 0, 2)]}
    quali = {"results": [{"driverId": "a", "position": 2}, {"driverId": "b", "position": 1}]}
    mu = {"a": (0.0, 0.5), "b": (0.0, 0.5)}
    params = dict(DEFAULT_PARAMS_V2)
    out = model_v2.lights_out_means(mu, race, quali, 1.0, params)
    offs = model_v2.grid_offsets({"b": 1, "a": 2}, 1.0, params)
    assert out == {"a": (offs["a"], 0.5), "b": (offs["b"], 0.5)}


# --- trio_probability: the low-noise estimator for one exact trio ------------

_TRIO = ("a", "b", "c")


def _field(n_rivals, var=0.0):
    """A trio of mid-field drivers among rivals that are mostly quicker."""
    mu = {"a": -0.2, "b": -0.4, "c": -0.6}
    for i in range(n_rivals):
        mu[f"r{i}"] = 0.5 - 0.15 * i
    return {d: (m, var) for d, m in mu.items()}


def _brute_force(mu_var, p_fin, temp):
    """Exact P(trio is the top-3 set) with no skill noise: every rival
    finish/retire combination, enumerated."""
    from itertools import product

    from compute import model

    lam = {d: math.exp(mu_var[d][0] / temp) for d in mu_var}
    rivals = [d for d in sorted(mu_var) if d not in _TRIO]
    p3 = p_fin["a"] * p_fin["b"] * p_fin["c"]
    total = 0.0
    for alive in product((False, True), repeat=len(rivals)):
        q = 1.0
        pool = lam["a"] + lam["b"] + lam["c"]
        for d, up in zip(rivals, alive, strict=True):
            q *= p_fin[d] if up else 1.0 - p_fin[d]
            pool += lam[d] if up else 0.0
        total += q * model.pl_set_prob(_TRIO, lam, pool)
    return p3 * total


def test_trio_probability_is_exact_without_noise_or_retirements():
    from compute import model

    mu = _field(3)
    ones = dict.fromkeys(mu, 1.0)
    lam = {d: math.exp(mu[d][0] / 1.3) for d in mu}
    want = model.pl_set_prob(_TRIO, lam, sum(lam.values()))
    got = model_v2.trio_probability(_TRIO, mu, ones, 1.3, DEFAULT_PARAMS_V2, draws=1, seed=1)
    assert got == pytest.approx(want, rel=1e-12)


def test_trio_probability_sums_rival_retirements_exactly():
    mu = _field(3)
    p_fin = dict.fromkeys(mu, 0.7)
    want = _brute_force(mu, p_fin, 1.0)
    got = model_v2.trio_probability(_TRIO, mu, p_fin, 1.0, DEFAULT_PARAMS_V2, draws=1, seed=1)
    assert got == pytest.approx(want, rel=1e-12)


def test_trio_probability_stays_unbiased_past_the_exact_rivals():
    mu = _field(9)
    p_fin = dict.fromkeys(mu, 0.7)
    want = _brute_force(mu, p_fin, 1.0)
    got = model_v2.trio_probability(
        _TRIO, mu, p_fin, 1.0, DEFAULT_PARAMS_V2, draws=4000, seed=5, exact_rivals=2
    )
    assert got == pytest.approx(want, rel=0.05)


def test_trio_probability_agrees_with_predict_race():
    mu = _field(3, var=0.3)
    p_fin = dict.fromkeys(mu, 0.9)
    pr = model_v2.predict_race(
        sorted(mu), mu, p_fin, 1.0, DEFAULT_PARAMS_V2, {_TRIO}, n_draws=20000, seed=3, screen=0
    )
    got = model_v2.trio_probability(_TRIO, mu, p_fin, 1.0, DEFAULT_PARAMS_V2, draws=4000, seed=4)
    assert got == pytest.approx(pr["trio_probs"][_TRIO], rel=0.08)


def test_trio_probability_is_deterministic_for_a_seed():
    mu = _field(6, var=0.5)
    p_fin = dict.fromkeys(mu, 0.8)

    def run():
        return model_v2.trio_probability(_TRIO, mu, p_fin, 1.0, DEFAULT_PARAMS_V2, draws=50, seed=9)

    assert run() == run()

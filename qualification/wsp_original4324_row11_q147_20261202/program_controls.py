"""Q constraints, patch isolation, cached-word gates and coupled-value controls."""
from fractions import Fraction as F
import copy
import json
from pathlib import Path
import tempfile
import numpy as np
import inputs as inp
import lp_program as lp
import parameter_gates as pg
import plan_math as pm
import value_audit as audit


def reject(operation):
    try:
        operation()
    except AssertionError:
        return
    raise AssertionError("invalid synthetic case accepted")


def fixture():
    state = {"tick": 6, "charges": 0.0}
    key = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
    state_sha = inp.sha(key)
    legal = [True, False, False, False, True, True]
    hidden = [0.]*48 + [1.]
    hidden[11] = -.25
    phi = list(hidden)
    phi[11] = .25
    bank = [0.]*9
    bank[7] = .75
    heads = [-.5, -.5, -.5, -.2]
    scores = [0., -.5, -.5, -.5, .1, -.1]
    new_heads = [.01, -.01, .03, .5]
    new_scores = [0., .01, -.01, .03, -.2, .2]
    old = {"native_state_index": 0, "state_sha256": state_sha, "state_key_hex": key.hex(),
        "state": state, "legal": legal, "baseline_action": 4, "candidate_action": 5, "branches": [],
        "hidden_f64_le_hex": pm.words(hidden), "base_head_f64_le_hex": pm.words(heads),
        "baseline_scores_f64_le_hex": pm.words(scores), "bank_f64_le_hex": pm.words(bank),
        "verifier_endpoint_f64_le_hex": pm.words([.75, .75])}
    row = {key: copy.deepcopy(value) for key, value in old.items() if key not in ("hidden_f64_le_hex", "base_head_f64_le_hex")}
    row.update({"baseline_hidden_f64_le_hex": pm.words(hidden), "baseline_head_f64_le_hex": pm.words(heads),
        "candidate_hidden_f64_le_hex": pm.words(phi), "candidate_head_f64_le_hex": pm.words(new_heads),
        "candidate_scores_f64_le_hex": pm.words(new_scores), "verifier_endpoint": [.75, .75],
        "native_endpoint_f64_le_hex": pm.words([.75]), "external_hidden_or_scores_accepted": False,
        "native_baseline_body_calls": 1, "native_candidate_body_calls": 1,
        "native_baseline_head_folds": 4, "native_candidate_head_folds": 4})
    public = "11"*32
    planned = {"candidate_hidden": np.asarray([phi], dtype="<f8"), "candidate_belief_head": np.asarray([.5]),
        "candidate_belief_scores": np.asarray([[-.2, .2]]), "targets": np.asarray([5]),
        "state_sha256": np.asarray([state_sha], dtype="S64"), "public_sha256": np.asarray([public], dtype="S64")}
    return old, row, planned, {"states": 1, "offset": 0, "expected_public_sha256": public}


def main():
    with tempfile.TemporaryDirectory(prefix="hepta-row11-q147-controls-") as directory:
        out = Path(directory)
        phi = np.zeros((4, 49), dtype="<f8")
        phi[:, 48] = 1
        phi[:, 0] = (1, -1, .5, -.5)
        data = {"candidate_hidden": phi, "candidate_belief_scores": np.asarray([[-.1, .1], [-.2, .2], [.7, -.7], [-.7, .7]]),
            "legal": np.ones((4, 6), dtype=np.bool_), "old_actions": np.asarray([1, 2, 4, 5]),
            "targets": np.asarray([1, 2, 4, 5])}
        matrix, rhs, objective, bounds, state, kind, a, b, summary = lp.construct(data, np.zeros(147), out, lambda: None)
        assert matrix.shape == (306, 294) and summary["stored_coefficients"] == 1372
        expected = np.zeros((12, 294))
        blocks = [[(0, -1)], [(0, -1), (1, 1)], [(0, -1), (2, 1)],
                  [(1, -1)], [(0, 1), (1, -1)], [(1, -1), (2, 1)],
                  [(0, 1)], [(1, 1)], [(2, 1)], [(0, 1)], [(1, 1)], [(2, 1)]]
        for row, pieces in enumerate(blocks):
            for head, sign in pieces:
                expected[row, 49*head:49*(head+1)] = sign*phi[row//3]
        assert np.array_equal(matrix[:12].toarray(), expected)
        e, m = F(pm.ERROR_UPPER), pm.MARGIN
        bound = [-F(.1)-e-m, -2*e-m, -2*e-m, -F(.2)-e-m, -2*e-m, -2*e-m] + [F(.7)-e-m]*6
        assert all(F(float(rhs[i])) <= value < F(np.nextafter(rhs[i], np.inf)) for i,value in enumerate(bound))
        assert np.array_equal(objective, np.r_[np.zeros(147), np.ones(147)])
        assert bounds[:147] == [(-8., 8.)]*147 and all(lo == 0 and np.isposinf(hi) for lo,hi in bounds[147:])
        zero_dir = out / "zero"
        zero_dir.mkdir()
        zero = lp.exact_residuals(data, np.zeros(294), rhs, state, kind, a, b, np.zeros(147), zero_dir, lambda: None)
        assert zero["action_row_violations"] == zero["all_row_violations"] == 6
        x = np.r_[np.asarray([(j%11-5)/32 for j in range(147)]), np.full(147, 2.)]
        ref_dir = out / "reference"
        ref_dir.mkdir()
        checked = lp.exact_residuals(data, x, rhs, state, kind, a, b, np.zeros(147), ref_dir, lambda: None)
        reference = []
        for row in range(matrix.shape[0]):
            lo, hi = matrix.indptr[row:row+2]
            lhs = sum((F(float(matrix.data[p]))*F(float(x[matrix.indices[p]])) for p in range(lo, hi)), F(0))
            reference.append(F(float(rhs[row]))-lhs)
        assert F(checked["minimum_exact_residual"]) == min(reference)
        assert checked["all_row_violations"] == sum(v < 0 for v in reference)
        with np.load(ref_dir / "EXACT_RESIDUALS.private.npz", allow_pickle=False) as z:
            assert all(F(float(z["lower"][i])) <= value <= F(float(z["upper"][i])) for i,value in enumerate(reference))
        invalid = copy.deepcopy(data)
        invalid["candidate_belief_scores"][2] = 0
        reject(lambda: lp.construct(invalid, np.zeros(147), out / "unused", lambda: None))
        invalid = copy.deepcopy(data)
        invalid["legal"][2, 4] = False
        reject(lambda: lp.construct(invalid, np.zeros(147), out / "unused", lambda: None))
        network = {"w1": [[0.]*85 for _ in range(48)], "b1": [0.]*48,
            "w2": [[0.]*48 for _ in range(4)], "b2": [0.]*4}
        network["w1"][11][0] = .25
        network["w2"][3][0] = .25
        network["w2"][0][0] = .125
        network["b2"][1] = .0625
        original = {"network": network, "physical_sentinel": {"preserved": True}}
        candidate = pg.fixed_checkpoint(original)
        candidate["network"]["w2"][0][0] = .5
        candidate["network"]["b2"][2] = -.125
        before, after, changed, report = pg.verify(original, candidate)
        assert F(report["joint_squared_exact"]) == F(297, 32)
        assert F(report["radius_fixed_body_B_square_exact"]) == F(73, 8)
        bound, square, _, _ = pg.radius(original)
        assert F(np.nextafter(bound, -np.inf))**2 < square <= F(bound)**2
        invalid = copy.deepcopy(candidate)
        invalid["network"]["w1"][0][0] = .1
        reject(lambda: pg.verify(original, invalid))
        invalid = copy.deepcopy(candidate)
        invalid["network"]["w2"][3][11] = 2.0000000000000004
        reject(lambda: pg.verify(original, invalid))
        invalid = copy.deepcopy(candidate)
        invalid["network"]["w2"][2][4] = 8.000000000000002
        reject(lambda: pg.verify(original, invalid))
        invalid = copy.deepcopy(candidate)
        invalid["physical_sentinel"]["preserved"] = False
        reject(lambda: pg.verify(original, invalid))
        materialized, _ = pg.materialize({"checkpoint": original}, after[pg.INDICES].copy(), out)
        assert materialized == report
        with np.load(out / "PARAMETER_WORDS.private.npz", allow_pickle=False) as z:
            assert z["original"].tobytes() == z["inverse"].tobytes()
        old, row, planned, world = fixture()
        complete = out / "native-correct"
        complete.mkdir()
        verdict = audit.audit_world(complete, 0, {"rows": [row]}, {"rows": [old]}, world, planned, lambda: None)
        assert verdict["strict_all_word_parity"] and verdict["cached_body_and_B_words_match"]
        assert verdict["candidate_Q_head_score_identity"] and verdict["candidate_action_mismatches"] == 0
        assert verdict["all_state_gross_noninferiority"] and verdict["root_exact"]["gross_delta"] == ["1", "1"]
        for field, values, expected_flag in (
            ("candidate_hidden_f64_le_hex", [0.]*48+[1.], "cached_body_and_B_words_match"),
            ("candidate_head_f64_le_hex", [.01, -.01, .03, .6], "cached_body_and_B_words_match"),
            ("candidate_scores_f64_le_hex", [0., .02, -.01, .03, -.2, .2], "candidate_Q_head_score_identity")):
            altered = copy.deepcopy(row)
            altered[field] = pm.words(values)
            destination = out / ("corrupt-"+field)
            destination.mkdir()
            verdict = audit.audit_world(destination, 0, {"rows": [altered]}, {"rows": [old]}, world, planned, lambda: None)
            assert not verdict["strict_all_word_parity"] and not verdict[expected_flag]
        rows = [{"state": {"tick": 0}, "baseline_action": 1, "candidate_action": 1},
                {"state": {"tick": 1}, "baseline_action": 4, "candidate_action": 5}]
        posterior = [(F(3, 4), F(3, 4))]*2
        branches = [[[(1, (F(1), F(1)), F(0))], [], []], [[], [], []]]
        before_v, after_v, delta, old_visits, new_visits, _ = audit.full_values(rows, posterior, branches, lambda: None)
        assert before_v == [(F(-1, 2), F(-1, 2))]*2 and after_v == [(F(1, 2), F(1, 2))]*2
        assert delta == [(F(1), (F(1)))]*2 and old_visits == new_visits
    print(json.dumps({"schema": "hepta.row11-q147.program-controls.v1", "pass": True,
        "synthetic_action_rows": 12, "all_row_exact_reference_checks": 306,
        "strict_terminal_admission_rejections": 2, "patch_scope_box_metadata_rejections": 4,
        "exact_patch_inverse_and_source_radius": True, "changed_Q_outputs_accepted_when_consistent": True,
        "three_cached_body_B_or_Q_identity_corruptions_detected": True,
        "coupled_delta_and_path_identity": True, "solver_calls": 0, "model_calls": 0, "private_inputs": 0}))


if __name__ == "__main__":
    main()

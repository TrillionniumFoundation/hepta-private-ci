"""Compile the frozen cost-only retention repair into the existing Q147 head.

This is an exposed finite-model feasibility experiment, not a hidden-test result.
Only the three continuation readouts may change; no state lookup is installed.
"""
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def unpack(word):
    values = struct.unpack("<" + "d" * (len(word) // 16), bytes.fromhex(word))
    assert all(math.isfinite(x) for x in values)
    return tuple(F(x) for x in values)


def floor_f64(x):
    result = float(x)
    if F(result) > x:
        result = math.nextafter(result, -math.inf)
    return result


def main():
    root = Path(sys.argv[1]).resolve()
    plan_raw = (root / "PLAN.json").read_bytes()
    assert digest(plan_raw) == sys.argv[2]
    plan = json.loads(plan_raw)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    out = root / "output"
    out.mkdir(mode=0o700, exist_ok=False)
    start, cpu_start = time.perf_counter(), time.process_time()
    inputs = {}
    for name, pin in plan["inputs"].items():
        raw = Path(pin["path"]).read_bytes()
        assert len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], name
        inputs[name] = raw
    model = json.loads(inputs["joint_model"])
    response = json.loads(gzip.decompress(inputs["joint_response"]))
    assert response["candidate_sha256"] == digest(inputs["joint_model"])
    head = [F(x) for a in range(3)
            for x in model["network"]["w2"][a] + [model["network"]["b2"][a]]]
    n = len(head)
    assert n == 147
    overrides = {(v["world"], v["state"]): (v["from"], v["to"])
                 for v in plan["interventions"]}
    assert 1 <= len(overrides) == len(plan["interventions"]) <= 8
    margin = F(plan["margin"])
    rows, rhs, descriptions, targets = [], [], [], []
    for wi, wid in enumerate(("0000", "0032")):
        audit = json.loads(inputs["audit_" + wid])
        states = response["worlds"][wi]["rows"]
        assert len(audit["rows"]) == len(states) == (442, 350)[wi]
        world_targets = []
        for i, (row, old) in enumerate(zip(states, audit["rows"])):
            for key in ("state_sha256", "state_key_hex", "legal"):
                assert row[key] == old[key]
            assert row["native_state_index"] == old["native_state_index"] == i
            h = unpack(old["hidden_f64_le_hex"])
            assert len(h) == 49 and h[-1] == 1 and all(abs(x) <= 1 for x in h)
            scores = unpack(row["candidate_scores_f64_le_hex"])
            terminal = max((a for a in (0, 4, 5) if row["legal"][a]),
                           key=lambda a: (scores[a], -a))
            chosen = row["candidate_action"]
            if (wi, i) in overrides:
                previous, chosen = overrides[wi, i]
                assert row["candidate_action"] == previous and row["legal"][chosen]
            continuations = [a for a in (1, 2, 3) if row["legal"][a]]
            base = {a: sum((h[k] * head[(a - 1) * 49 + k] for k in range(49)), F(0))
                    for a in continuations}

            def append(positive, negative, bound, competitor):
                coeff = {}
                for action, sign in ((positive, 1), (negative, -1)):
                    if action is not None:
                        for k, value in enumerate(h):
                            j = (action - 1) * 49 + k
                            coeff[j] = coeff.get(j, F(0)) + sign * value
                rows.append(coeff)
                rhs.append(bound)
                descriptions.append([wi, i, chosen, competitor])

            if chosen in continuations:
                append(None, chosen, base[chosen] - scores[terminal], terminal)
                for other in continuations:
                    if other != chosen:
                        append(other, chosen, base[chosen] - base[other], other)
            else:
                assert chosen == terminal
                for other in continuations:
                    append(other, None, scores[terminal] - base[other], other)
            world_targets.append([i, row["state_sha256"], chosen])
        targets.append({"world": wi, "public_sha256": response["worlds"][wi]["public_sha256"],
                        "rows": world_targets})
    action_count = len(rows)
    final_rhs = [x - margin for x in rhs]
    internal_rhs = [x - 2 * margin for x in rhs]
    for j in range(n):
        rows.extend(({j: F(1), n + j: F(-1)}, {j: F(-1), n + j: F(-1)}))
        final_rhs.extend((F(0), F(0)))
        internal_rhs.extend((F(0), F(0)))
    rows.append({n + j: F(1) for j in range(n)})
    final_rhs.append(F(128))
    internal_rhs.append(F(128))
    ri, ci, vs = [], [], []
    for i, row in enumerate(rows):
        for j, value in row.items():
            if value:
                assert F(float(value)) == value
                ri.append(i)
                ci.append(j)
                vs.append(float(value))
    matrix = csr_matrix((vs, (ri, ci)), shape=(len(rows), 2 * n))
    t0 = time.perf_counter()
    result = linprog(np.r_[np.zeros(n), np.ones(n)], A_ub=matrix,
                     b_ub=np.array([floor_f64(x) for x in internal_rhs]),
                     bounds=[(-16., 16.)] * n + [(0., 16.)] * n,
                     method="highs", options={"time_limit": 30.,
                     "primal_feasibility_tolerance": 1e-9,
                     "dual_feasibility_tolerance": 1e-9})
    record = {"schema": "hepta.ndu-retention-q147-result.v1", "plan_sha256": digest(plan_raw),
              "script_sha256": digest(Path(__file__).read_bytes()), "solver_calls": 1,
              "solver_seconds": time.perf_counter() - t0, "solver_status": int(result.status),
              "solver_message": result.message, "action_constraints": action_count,
              "all_constraints": len(rows), "candidate_accepted": False,
              "hidden_holdout": False, "gradient_steps": 0, "native_calls": 0,
              "production_adoption": False}
    if result.success:
        candidate = copy.deepcopy(model)
        for a in range(3):
            revised = [float(float(head[49 * a + k]) + result.x[49 * a + k]) for k in range(49)]
            candidate["network"]["w2"][a] = revised[:48]
            candidate["network"]["b2"][a] = revised[48]
        raw = encoded(candidate)
        (out / "CANDIDATE_PROPOSAL.json").write_bytes(raw)
        candidate = json.loads(raw)
        updated = [F(x) for a in range(3)
                   for x in candidate["network"]["w2"][a] + [candidate["network"]["b2"][a]]]
        delta = [a - b for a, b in zip(updated, head)]
        violations, internal_violations = [], []
        for i in range(action_count):
            actual = sum((value * delta[j] for j, value in rows[i].items()), F(0))
            if actual > final_rhs[i]:
                violations.append([i, str(actual - final_rhs[i])])
            if actual > internal_rhs[i]:
                internal_violations.append([i, str(actual - internal_rhs[i])])
        changed = [i for i, (a, b) in enumerate(zip(head, updated)) if a != b]
        l1, linf = sum(map(abs, delta)), max(map(abs, delta))
        restored = copy.deepcopy(candidate)
        for a in range(3):
            restored["network"]["w2"][a] = model["network"]["w2"][a]
            restored["network"]["b2"][a] = model["network"]["b2"][a]
        assert restored == model
        accepted = not violations and l1 <= 128 and linf <= 16
        record.update({"candidate_accepted": accepted, "changed_q_coordinates": changed,
                       "changed_q_words": len(changed), "delta_l1": str(l1), "delta_linf": str(linf),
                       "delta_l1_display": float(l1), "delta_linf_display": float(linf),
                       "final_margin_violations": violations, "internal_margin_violations": internal_violations,
                       "candidate_sha256": digest(raw), "candidate_bytes": len(raw),
                       "exact_delta": [str(x) for x in delta]})
        if accepted:
            (out / "CANDIDATE_APPROVED.json").write_bytes(raw)
    constraints = {"action_count": action_count, "descriptions": descriptions,
                   "rows": [{str(j): str(v) for j, v in row.items()} for row in rows],
                   "final_rhs": [str(x) for x in final_rhs], "internal_rhs": [str(x) for x in internal_rhs]}
    (out / "CONSTRAINTS.json.gz").write_bytes(gzip.compress(encoded(constraints), mtime=0))
    (out / "TARGETS.json").write_bytes(encoded(targets))
    record["inputs_unchanged"] = all(Path(plan["inputs"][name]["path"]).read_bytes() == raw
                                     for name, raw in inputs.items())
    assert record["inputs_unchanged"]
    record["wall_seconds"] = time.perf_counter() - start
    record["cpu_seconds"] = time.process_time() - cpu_start
    (out / "RESULT.json").write_bytes(encoded(record))
    print(json.dumps({k: v for k, v in record.items()
                      if k not in ("exact_delta", "changed_q_coordinates", "internal_margin_violations")}, indent=2))


if __name__ == "__main__":
    main()

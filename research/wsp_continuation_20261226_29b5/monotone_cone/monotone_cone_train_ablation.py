"""TRAIN-only ablation of globally one-way affine continuation heads.

The hidden-box claim is about stored F64 coefficients over the reals, not an
arbitrary BLAS implementation. No holdout is read or generated. The frozen
seven-arm experiment and production checkpoints are unchanged.
"""
import time
START_WALL, START_CPU = time.perf_counter(), time.process_time()
import argparse, hashlib, json, platform, sys
from fractions import Fraction as F
from pathlib import Path

def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "archive", "selected", "checkpoint", "outdir"):
        parser.add_argument("--" + name, type=Path, required=True)
    a = parser.parse_args()
    a.outdir.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(a.reference))
    import numpy as np
    import scipy
    import solve_safe_subset as original
    inputs = {name: pin(getattr(a, name)) for name in ("archive", "selected", "checkpoint")}
    sources = {name: pin(a.reference / name) for name in ("solve_safe_subset.py", "shared147_recovery_v2.py")}
    margins = (F(0), F(1, 1 << 24))
    protocol = {
        "schema": "hepta.wsp.monotone-cone-train.protocol.v1",
        "menus_fixed_before_calls": [{"roundoff_reserve": str(m), "ticks": list(range(6))} for m in margins],
        "purpose": "Isolate the cost of the sufficient all-hidden-box one-way condition.",
        "same_original_TRAIN_support_and_objective": True,
        "new_constraint": "sum(u_hidden) - v_bias <= -reserve; u_j >= abs(v_j)",
        "existing_L1_v_budget": "1/2", "existing_stored_L2_budget": "1",
        "exact_acceptance": "all stored row delta_bias + sum(abs(delta_hidden)) <= 0, plus original saved-support verification",
        "head_eligible_coordinates": 147, "family_independent_coordinates": 49,
        "holdout_reads": 0, "production_writes": 0,
        "full_Actor_or_BLAS_guarantee": False,
        "source_and_input_pins": {"inputs": inputs, "sources": sources}}
    pp = a.outdir / "PROTOCOL.public.json"
    pp.write_text(json.dumps(protocol, indent=2, sort_keys=True) + "\n")
    bank, gains, model, parent, archive, baseline = original.load_inputs(a.archive, a.selected, a.checkpoint)
    scipy_linprog = original.linprog
    cases, lp_calls = [], 0
    for reserve in margins:
        def constrained_linprog(objective, **kwargs):
            nonlocal lp_calls
            lp_calls += 1
            row = np.zeros(len(objective)); row[49:97] = 1.0; row[48] = -1.0
            kwargs["A_ub"] = np.vstack((kwargs["A_ub"], row))
            kwargs["b_ub"] = np.r_[kwargs["b_ub"], -float(reserve)]
            return scipy_linprog(objective, **kwargs)
        original.linprog = constrained_linprog
        for tick in range(6):
            case, child = original.search(bank, gains, parent, tick)
            case["roundoff_reserve"] = str(reserve)
            if case.get("proposal_generated"):
                stored = np.frombuffer(bytes.fromhex(case["actual_child_3x49_f64le_hex"]), dtype="<f8").reshape(3, 49)
                delta = [[F(float(stored[i, j])) - F(float(parent[i, j])) for j in range(49)] for i in range(3)]
                maxima = [d[-1] + sum(map(abs, d[:-1]), F()) for d in delta]
                case["exact_stored_hidden_box_max_score_change"] = [str(v) for v in maxima]
                case["exact_global_affine_nonincrease"] = all(v <= 0 for v in maxima)
                case["actual_changed_F64_words"] = sum(v != 0 for d in delta for v in d)
                case["accepted_in_exact_affine_model"] = bool(child is not None and all(v <= 0 for v in maxima))
            else:
                case["accepted_in_exact_affine_model"] = False
            cases.append(case)
            print(json.dumps({k: case.get(k) for k in ("tick", "roundoff_reserve", "LP_status", "changed_rows", "exact_global_affine_nonincrease", "accepted_in_exact_affine_model")}), flush=True)
    original.linprog = scipy_linprog
    unchanged = all(pin(getattr(a, n)) == identity for n, identity in inputs.items())
    if not unchanged: raise ValueError("INPUTS_CHANGED")
    result = {
        "schema": "hepta.wsp.monotone-cone-train.result.v1",
        "protocol": pin(pp), "source": pin(Path(__file__)),
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "LP_calls": lp_calls, "cases": cases,
        "accepted_cases": sum(c["accepted_in_exact_affine_model"] for c in cases),
        "source_support_rows": len(bank), "baseline": baseline, "inputs_unchanged": unchanged,
        "new_Actor_forwards": 0, "new_PMF_calls": 0, "holdout_numeric_reads": 0,
        "checkpoint_writes": 0, "new_seven_arm_candidates_changed": False,
        "actual_BLAS_verified": False, "production_eligible": False,
        "CPU_seconds_including_numeric_imports_excluding_interpreter_start": time.process_time()-START_CPU,
        "wall_seconds_including_numeric_imports_excluding_interpreter_start": time.perf_counter()-START_WALL}
    private = a.outdir / "RESULT.private.json"
    private.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    public = {k: v for k, v in result.items() if k != "cases"}
    public["cases"] = [{**{k: v for k, v in c.items() if k not in ("actual_child_3x49_f64le_hex", "all_changed_rows", "action_violations")}, "action_violation_count": len(c.get("action_violations", []))} for c in cases]
    public["private_result"] = pin(private)
    (a.outdir / "RESULT.public.json").write_text(json.dumps(public, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: result[k] for k in ("LP_calls", "accepted_cases", "CPU_seconds_including_numeric_imports_excluding_interpreter_start")}))

if __name__ == "__main__": main()

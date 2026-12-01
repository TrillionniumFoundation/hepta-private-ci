"""Project two old Q147 directions onto exact-advantage calibration constraints."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from scipy.optimize import LinearConstraint, minimize


def run(original_root, output):
    start = time.process_time()
    output.mkdir(exist_ok=False)
    reference = original_root / "authenticated_v1/044/outer/source/reference"
    sys.path.insert(0, str(reference))
    sys.path.insert(0, str(original_root / "source"))
    import data_contract as dc
    import frame_groups
    import world_journal
    import value_graph as vg
    verify_source = Path(__file__).parent.parent / "wsp_robust_actual_replay_20261201"
    sys.path.insert(0, str(verify_source))
    from validate import exact_values

    with zipfile.ZipFile(original_root / "cohort_recovery/ORIGINAL_COHORT.zip") as z:
        manifest = json.loads(z.read("COMPLETE_MEMBERS.json"))
        models = {}
        for arm in ("KEEP", "EDIT", "GD128_EIGHTH", "GD128_FULL"):
            name = f"cohort/{arm}.MODEL.json.gz"
            raw = z.read(name)
            assert len(raw) == manifest[name]["bytes"] and hashlib.sha256(raw).hexdigest() == manifest[name]["sha256"]
            models[arm] = json.loads(gzip.decompress(raw))
            (output / f"{arm}.MODEL.json.gz").write_bytes(raw)
    heads = {a: dc.head(model) for a, model in models.items()}
    base = heads["KEEP"]
    constraints, lower, contexts = [], [], []
    work = {}
    for domain in ("IID", "OOD"):
        frame = (original_root / f"actual_v1/owner/science/INPUT_frame_{domain}.original").read_bytes()
        _, body = frame_groups.decode(frame, work, lambda: None)
        prefix = world_journal.recover(body, work, lambda: None)["checkpoint"]["prefix"]
        graph, hidden, raw = prefix["graph"], prefix["hidden"], prefix["raw"]["KEEP"]
        values = exact_values(graph, raw["actions"])
        advantages = []
        for i, incumbent in enumerate(raw["actions"]):
            incumbent = int(incumbent)
            row = []
            for action, legal in enumerate(graph["masks"][i]):
                if not legal:
                    row.append(None)
                    continue
                q = F(graph["terminal"][i][action]) if action in (0, 4, 5) else sum(
                    (F(p) * (values[j]-F(fee)) for p, j, fee in graph["edges"][i][action-1]), F(0))
                advantage = q-values[i]
                row.append(advantage)
                if action == incumbent or advantage >= 0:
                    continue
                v = np.zeros((3, 49))
                if incumbent in (1, 2, 3): v[incumbent-1] += hidden[i]
                if action in (1, 2, 3): v[action-1] -= hidden[i]
                margin = F(float(raw["scores"][i, incumbent])) - F(float(raw["scores"][i, action]))
                assert margin >= 0
                if not np.any(v):
                    continue
                constraints.append(v.reshape(-1))
                lower.append(-float(margin/2))
            advantages.append(row)
        contexts.append((domain, graph, hidden, advantages))
    matrix, lower = np.asarray(constraints), np.asarray(lower)
    np.savez_compressed(output / "CALIBRATION.private.npz", constraints=matrix, lower=lower)
    results = {}
    for target in ("EDIT", "GD128_EIGHTH"):
        delta = (heads[target][:3]-base[:3]).reshape(-1)
        before = time.process_time()
        solution = minimize(lambda x: .5*np.dot(x-delta, x-delta), np.zeros(147),
            jac=lambda x: x-delta, method="SLSQP", constraints=LinearConstraint(matrix, lower, np.inf),
            options={"maxiter": 512, "ftol": 1e-12})
        attempts, selected = [], None
        for k in range(21):
            candidate = base.copy()
            candidate[:3] += (solution.x * 2.0**(-k)).reshape(3, 49)
            norm = dc.exact_radius(base, candidate)
            violations, changed = 0, 0
            for domain, graph, hidden, advantages in contexts:
                scores, _, _ = vg.strict_scores(candidate, hidden)
                actions = np.where(graph["masks"], scores, -np.inf).argmax(1)
                violations += sum(advantages[i][int(a)] < 0 for i, a in enumerate(actions))
            attempts.append({"k": k, "harmful_calibration_actions": int(violations), "within_radius": norm["within_shared_ball"]})
            if norm["within_shared_ball"] and violations == 0:
                selected = candidate
                break
        if selected is None:
            selected = base.copy()
        candidate_model, radius = dc.model_with_head(models["KEEP"], selected, "Q")
        name = "REPAIR_" + target
        raw = (dc.canonical(candidate_model) + "\n").encode()
        packed = gzip.compress(raw, mtime=0)
        (output / f"{name}.MODEL.json.gz").write_bytes(packed)
        (output / f"{name}.HEAD.f64").write_bytes(selected.tobytes())
        results[name] = {"source_target": target, "solver_success": bool(solution.success),
            "solver_status": int(solution.status), "solver_message": str(solution.message),
            "iterations": int(solution.nit), "objective": float(solution.fun),
            "linear_minimum_slack": float(np.min(matrix @ solution.x - lower)),
            "selection_attempts": attempts, "is_nonzero_repair": selected.tobytes() != base.tobytes(),
            "numeric_norm": radius["numeric_delta_norm"], "exact_radius": radius,
            "B49_unchanged": selected[3].tobytes() == base[3].tobytes(),
            "head_sha256": hashlib.sha256(selected.tobytes()).hexdigest(),
            "model_gzip": {"bytes": len(packed), "sha256": hashlib.sha256(packed).hexdigest()},
            "cpu_seconds": time.process_time()-before}
    result = {"status": "CANDIDATES_FROZEN", "calibration_states": sum(len(g["states"]) for _, g, _, _ in contexts),
        "linear_constraints": len(lower), "results": results, "source_work": dict(vg.WORK),
        "self_cpu_seconds": time.process_time()-start, "neural_backward_passes": 0,
        "uses_analytic_optimization_jacobian": True, "new_confirmation_worlds": 0}
    (output / "CANDIDATE_SEAL.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"constraints":len(lower), "candidates": {k: {x:v[x] for x in ("solver_success","iterations","is_nonzero_repair","numeric_norm","cpu_seconds")} for k,v in results.items()}}))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))

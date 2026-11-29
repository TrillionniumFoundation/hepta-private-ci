"""Seal all five prescribed arms and available failed raw heads before entropy."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_bound(path, expected):
    raw = Path(path).read_bytes()
    if sha(raw) != expected:
        raise ValueError("source-bound evidence changed: " + str(path))
    return raw


def encoded(rows):
    array = np.asarray(rows)
    if array.shape != (4, 49) or array.dtype != np.dtype("float64") or not np.isfinite(array).all():
        raise ValueError("actual finite F64 head required")
    return np.ascontiguousarray(array, dtype="<f8").tobytes()


def save(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False, separators=(",", ":"))
        stream.write("\n")


def seal(args):
    start, wall = time.process_time(), time.monotonic()
    protocol = json.loads((ROOT / "COHORT_PROTOCOL.json").read_text())
    for name, pin in protocol["source_sha256"].items():
        read_bound(ROOT / name, pin)
    design = json.loads(read_bound(ROOT / "PROTOCOL_DESIGN.json", protocol["design_sha256"]))
    original = json.loads(read_bound(args.original_protocol, protocol["original_protocol_sha256"]))
    v2 = json.loads(read_bound(args.v2_result, protocol["v2_result_sha256"]))
    v3 = json.loads(read_bound(args.v3_result, protocol["v3_result_sha256"]))
    proof = json.loads(read_bound(args.b_proof, protocol["b_exact_result_sha256"]))
    read_bound(args.r2_heads, protocol["r2_heads_sha256"])
    if args.bp_result_sha != protocol["bp_result_sha256"]:
        raise ValueError("a different baseline attempt cannot replace the completed one")
    bp = json.loads(read_bound(args.bp_result, protocol["bp_result_sha256"]))
    budget_path = args.bp_result.parent / "BUDGETS_FROZEN.json"
    if bp["frozen_budget_sha256"] != protocol["bp_budget_sha256"]:
        raise ValueError("actual completed baseline budget receipt changed")
    budgets = json.loads(read_bound(budget_path, protocol["bp_budget_sha256"]))
    if (bp["execution_protocol_sha256"] != protocol["bp_execution_protocol_sha256"]
            or budgets["execution_protocol_sha256"] != protocol["bp_execution_protocol_sha256"]
            or budgets["v2_result_sha256"] != protocol["v2_result_sha256"]
            or budgets["v3_result_sha256"] != protocol["v3_result_sha256"]):
        raise ValueError("baseline came from another sealed procedure or budget source")
    contract_path = args.pinned / "vendor/data_contract.py"
    read_bound(contract_path, protocol["data_contract_sha256"])
    spec = importlib.util.spec_from_file_location("cohort_original_data_contract", contract_path)
    dc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dc)
    if original["fit_ids"] != protocol["fits"] or [a["id"] for a in design["arms"]] != protocol["arms"]:
        raise ValueError("five-parent/five-arm preregistration changed")
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    stat = args.output.stat()
    owned = stat.st_dev, stat.st_ino
    arrays, parents, work = {}, {}, dict(parent_models_read=0, candidate_models_read=0, exact_radius_checks=0)

    def head(rows, anchor, family, expected):
        raw = encoded(rows)
        if sha(raw) != expected:
            raise ValueError("actual represented head differs from its frozen source")
        if family == "Q" and encoded(rows)[3 * 49 * 8:] != encoded(anchor)[3 * 49 * 8:]:
            raise ValueError("protected B49 bytes changed")
        if family == "B" and encoded(rows)[:3 * 49 * 8] != encoded(anchor)[:3 * 49 * 8]:
            raise ValueError("protected Q147 bytes changed")
        work["exact_radius_checks"] += 1
        if not dc.exact_radius(anchor, rows)["within_shared_ball"]:
            raise ValueError("actual represented head exceeds original radius")
        return np.array(rows, dtype=np.float64, copy=True)

    def model_head(path, model_sha, head_sha, base, anchor):
        if not path.is_file():
            return None
        read_bound(path, model_sha)
        model = dc.read(path)
        work["candidate_models_read"] += 1
        rows = head(dc.head(model), anchor, "Q", head_sha)
        expected_model, _ = dc.model_with_head(base, rows, "Q")
        work["exact_radius_checks"] += 1
        if dc.canonical(model) != dc.canonical(expected_model):
            raise ValueError("a nonhead model field changed")
        return rows

    try:
        with np.load(args.r2_heads, allow_pickle=False) as archive:
            for fit in protocol["fits"]:
                key, fixed = str(fit), protocol["candidate_pins"][str(fit)]
                parent_pin = original["fits"][key]["model"]
                relative = Path(parent_pin["path"])
                if relative.is_absolute() or ".." in relative.parts:
                    raise ValueError("bounded original parent path")
                parent_path = (args.inputs / relative).resolve()
                parent_path.relative_to(args.inputs.resolve())
                read_bound(parent_path, parent_pin["sha256"])
                base = dc.read(parent_path)
                work["parent_models_read"] += 1
                anchor = dc.head(base)
                parent_sha = sha(encoded(anchor))
                prefix = "fit" + key + "__"
                arrays[prefix + "KEEP"] = anchor.copy()
                records = {"KEEP": dict(raw_key=prefix+"KEEP", routed_key=prefix+"KEEP",
                    raw_head_sha256=parent_sha, routed_head_sha256=parent_sha, adopted_for_confirmation=True)}
                b = head(archive["fit" + key + "_B_chosen"], anchor, "B", fixed["b_head_sha256"])
                b_ok = (proof["parents"][key]["status"] == "EXACT_FIXED_B_ABSORPTION_VERIFIED"
                        and proof["parents"][key]["original_gen_gate"] is True
                        and proof["parents"][key]["fixed_case"]["head_sha256"] == fixed["b_head_sha256"])
                arms = [("R2_B_FIXED", b, b_ok, "existing exact initial-state absorption certificate")]
                for name, result, directory, prefix_pin in (
                    ("Q147_STRICT_V2", v2, args.v2_models, "v2"),
                    ("Q147_ACTIVE_SET", v3, args.v3_models, "v3")):
                    row = result["parents"][key]["methods"]["safe_qp"]
                    if row["model_sha256"] != fixed[prefix_pin + "_model_sha256"]:
                        raise ValueError("frozen Q model result identity changed")
                    candidate = model_head(directory/key/"safe_qp.model.json.gz",
                        fixed[prefix_pin+"_model_sha256"], fixed[prefix_pin+"_head_sha256"], base, anchor)
                    valid = row["status"] == "PATH_SAFE_STRICT_TRAIN_REPAIR" and candidate is not None
                    arms.append((name, candidate, valid, row["status"]))
                outcome = bp["parents"][key]
                child = outcome.get("child_result", {})
                raw = child.get("raw_candidate")
                candidate = None
                if raw is not None:
                    if (raw["model_sha256"] != fixed["bp_model_sha256"]
                            or raw["head_sha256"] != fixed["bp_head_sha256"]):
                        raise ValueError("completed baseline raw head identity changed")
                    if raw["filename"] != "RAW_CANDIDATE.model.json.gz":
                        raise ValueError("fixed baseline candidate name changed")
                    candidate = model_head(args.bp_result.parent/key/raw["filename"],
                        raw["model_sha256"], raw["head_sha256"], base, anchor)
                allowance = budgets["parents"][key]["allowance_seconds"]
                if allowance != protocol["bp_allowances_seconds"][key]:
                    raise ValueError("baseline allowance changed")
                bp_ok = outcome.get("admitted") is True
                if bp_ok and not (candidate is not None and outcome["returncode"] == 0
                        and outcome["timeout"] is False and child["status"] == "PHASE_COMPLETED"
                        and child["original_generation_quality_gate"] is True
                        and child["represented_radius"]["within_shared_ball"] is True
                        and math.isfinite(child["phase_cpu_seconds"])
                        and child["phase_cpu_seconds"] <= allowance):
                    raise ValueError("inconsistent baseline admission evidence")
                arms.append(("BP_Q147", candidate, bp_ok, outcome.get("routing", "KEEP")))
                for name, candidate, valid, reason in arms:
                    raw_key = None if candidate is None else prefix + "RAW_" + name
                    if raw_key is not None:
                        arrays[raw_key] = candidate
                    routed = raw_key if valid else prefix + "KEEP"
                    records[name] = dict(raw_key=raw_key, routed_key=routed,
                        raw_head_sha256=None if candidate is None else sha(encoded(candidate)),
                        routed_head_sha256=sha(encoded(arrays[routed])),
                        adopted_for_confirmation=valid, preconfirmation_reason=reason,
                        missing_raw_candidate=candidate is None)
                parents[key] = dict(parent_model_sha256=parent_pin["sha256"],
                    parent_head_sha256=parent_sha, arms=records,
                    v2_entire_parent_cpu_seconds=v2["parents"][key]["cpu_seconds"],
                    v3_entire_parent_cpu_seconds=v3["parents"][key]["cpu_seconds"],
                    bp_admitted_allowance_seconds=allowance,
                    bp_actual_process_cpu_seconds=outcome["child_process_cpu_seconds"],
                    bp_phase_cpu_seconds=child.get("phase_cpu_seconds"),
                    bp_optimization_work=child.get("optimization", {}).get("work"),
                    bp_forest_counters=child.get("original_forest_counters"),
                    bp_hard_work=child.get("original_hard_work"))
        path = args.output / "RAW_AND_ROUTED_HEADS.npz"
        with path.open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        with np.load(path, allow_pickle=False) as reread:
            if set(reread.files) != set(arrays) or any(
                    encoded(reread[key]) != encoded(rows) for key, rows in arrays.items()):
                raise ArithmeticError("sealed cohort archive changed represented heads")
        result = dict(schema="hepta-renewal-confirmation-cohort-v1", parents=parents,
            arms=protocol["arms"], fits=protocol["fits"], head_archive_sha256=sha(path.read_bytes()),
            head_archive_filename=path.name, cohort_protocol_sha256=sha((ROOT/"COHORT_PROTOCOL.json").read_bytes()),
            original_protocol_sha256=protocol["original_protocol_sha256"],
            confirmation_design_sha256=protocol["design_sha256"], bp_actual_result_sha256=args.bp_result_sha,
            bp_frozen_budget_sha256=bp["frozen_budget_sha256"], source_result_sha256=dict(
                v2=protocol["v2_result_sha256"], v3=protocol["v3_result_sha256"], fixed_b=protocol["b_exact_result_sha256"]),
            work=work, cpu_seconds=time.process_time()-start, wall_seconds=time.monotonic()-wall,
            entropy_calls=0, fresh_worlds=0, new_candidates=0, forwards=0, gradients=0, production_promotions=0,
            admission_scope="Only fixed GEN evidence; failed raw heads retained separately. No fresh outcome used.")
        stat = args.output.stat()
        if (stat.st_dev, stat.st_ino) != owned:
            raise RuntimeError("owned cohort output directory changed")
        save(args.output / "COHORT_SEAL.json", result)
        return result
    except Exception:
        stat = args.output.stat()
        if (stat.st_dev, stat.st_ino) == owned:
            try:
                save(args.output/"FAILURE.json", dict(error=traceback.format_exc(), completed_parents=parents,
                    work=work, cpu_seconds=time.process_time()-start, new_entropy_calls=0))
            except Exception:
                pass
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "v2-result", "v3-result",
                 "v2-models", "v3-models", "r2-heads", "b-proof", "bp-result", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--bp-result-sha", required=True)
    args = parser.parse_args()
    seal(args)

"""Export actual adaptive Fisher outcomes, HIA parity and independent RN64 cases."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
HCSN = HERE.parent
REPO = HCSN.parents[1]
FIXTURES = REPO/"codex-rs/hepta-learning-artifacts/tests/fixtures/hcsn_v3"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def digest(value):
    return hashlib.sha256(value).digest()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def run():
    FIXTURES.mkdir(parents=True, exist_ok=True)
    if (FIXTURES/"fisher.vector").exists():
        raise FileExistsError("refusing to replace frozen V3 source vectors")
    native_root = HCSN/"hia_coupled_drift_20261225"
    native_manifest = json.loads((native_root/"MANIFEST.json").read_text())
    for entry in native_manifest["files"]:
        if digest((native_root/entry["path"]).read_bytes()).hex() != entry["sha256"]:
            raise ValueError("frozen HIA evidence changed: "+entry["path"])
    parity = json.loads((native_root/"EXPORTED_VECTORS.json").read_text())
    report_path = HCSN/"fisher_update_20261225/RESULTS_CPU2.json"
    raw = report_path.read_bytes()
    report = json.loads(raw)
    for name, expected in report["source_sha256"].items():
        if digest((HCSN/name).read_bytes()).hex() != expected:
            raise ValueError("frozen Fisher source changed: "+name)
    protocol = json.loads((HCSN/"coupled_force_20261225/PROTOCOL.json").read_text())
    curve_sha = digest((HCSN/"coupled_force_20261225/CURVES.json").read_bytes()).hex()
    feature = canonical({"family": "PersistentCallPutDrift5", "order": ["1", "u1", "u2", "-Call", "-Put"],
                         "input_range": [-.35, .35], "curves_sha256": curve_sha})
    dynamics = canonical({"memory": "persistent", "grid": protocol["grid"],
                           "coefficient_lower": protocol["lower"], "coefficient_upper": protocol["upper"],
                           "curves_sha256": curve_sha, "full_filter_native": False})
    normalization = canonical({"kind": "fixed E/b and P/pb fields", "learned_fields": False})
    contract = digest(feature)+digest(dynamics)+digest(normalization)
    contract_digest = digest(b"hepta.hcsn.persistent-call-put-drift5.v3.rn64-ordered-dot53\0"+contract)
    native = canonical({"scope": "actual bounded HIA drift parity, not full filter or solver",
                        "execution": json.loads((native_root/"ACTUAL_NATIVE_RESULT.json").read_text()),
                        "manifest_sha256": digest((native_root/"MANIFEST.json").read_bytes()).hex(),
                        "exported_vectors_sha256": digest((native_root/"EXPORTED_VECTORS.json").read_bytes()).hex()})
    (HERE/"native_parity.json").write_bytes(native)
    (HERE/"feature.json").write_bytes(feature)
    (HERE/"dynamics.json").write_bytes(dynamics)
    (HERE/"normalization.json").write_bytes(normalization)
    records, selected = [], []
    for index, row in enumerate(report["runs"]):
        if row["method"] != "explicit_fisher":
            continue
        if row["status"] != "stationarity_at_iterate" or row["failure"] is not None or row.get("validation_failure"):
            raise ValueError("this V3 handoff covers actually evaluated stationarity-at-iterate outcomes only")
        if not all(update["accepted"] for update in row["updates"]):
            raise ValueError("completed Fisher update trace contains an unaccepted step")
        updates, attempts = len(row["updates"]), row["full_filter_attempts"]
        if row["full_filter_completed"] != attempts or not 2*updates+1 <= attempts <= 96 or updates > 40:
            raise ValueError("adaptive completion/cost trace is inconsistent")
        vector = next(v for v in parity["vectors"] if v["fit_index"] == index)
        if row["parameters"] != vector["coefficients"] or row["data_sha256"]["train"] != vector["data_sha256"]:
            raise ValueError("actual native parameter/data source mismatch")
        payload = b"HCSNCP03"+contract+struct.pack(">5d", *row["parameters"])
        initial = next(value["parameters"] for value in protocol["initializations"] if value["name"] == row["initialization"])
        operation = f"hcsn-v3-fisher-{index:02d}-synthetic-owner-test"
        request = canonical({"operation": operation, "family": "PersistentCallPutDrift5",
            "method": "BoundedObservedFisher", "max_updates": 40, "max_full_filter_calls": 96,
            "max_seconds": 15, "dataset": row["data_sha256"]["train"],
            "contract_digest": contract_digest.hex(), "native_parity_digest": digest(native).hex(),
            "source_use": "explicit synthetic owner fixture; no external Replay grant"})
        fields = {"request": digest(request), "training_code": digest(canonical(report["source_sha256"])),
            "runtime_tuple": digest(canonical(report["environment"])),
            "graph": digest(canonical({"family": "persistent Call/Put finite-grid drift", "dimension": 5,
                                       "source": report["source_sha256"]["coupled_force_20261225/coupled.py"]})),
            "time_profile": digest(canonical({"windows": protocol["steps"], "grid": protocol["grid"],
                                               "persistent": True, "dataset": row["data_sha256"]["train"]})),
            "base_checkpoint": digest(struct.pack(">5d", *initial)),
            "dataset": bytes.fromhex(row["data_sha256"]["train"]),
            "objective_class": digest(canonical({"kind": "observed endpoint NLL plus ridge", "ridge": protocol["ridge"],
                                                   "fisher": "normalized conditional finite-CTMC endpoint Fisher"}))}
        binding = digest(b"hepta.hcsn.bounded-observed-fisher-binding.v3\0"+digest(operation.encode())
                         +b"".join(fields.values())+contract_digest+digest(native)+struct.pack(">QQQ", 1, 40, 96))
        solver = canonical({"source_panel_sha256": digest(raw).hex(), "fit_index": index,
                            "method": row["method"], "status": row["status"], "updates": row["updates"],
                            "history": row["history"], "selected_parameters": row["parameters"],
                            "selection": row["selection"]})
        evaluation = canonical({"source_panel_sha256": digest(raw).hex(), "fit_index": index,
            "selected_parameters": row["parameters"], "verified_objective": row["verified_objective"],
            "selected_projected_gradient": row["observed_projected_gradient"],
            "stop_at_iterate_is_not_selected_best_stationarity": True,
            "validation": row["validation"], "test": row["test"], "data_sha256": row["data_sha256"],
            "native_case_id": vector["id"], "native_expected_output_hex": vector["independent_output_hex"]})
        cost = canonical({"source_panel_sha256": digest(raw).hex(), "fit_index": index,
            **{key: row[key] for key in ["training_seconds", "training_cpu_seconds", "setup_seconds",
                "validation_seconds", "full_filter_attempts", "full_filter_completed", "linear_solves", "wall_cap_overrun"]},
            "max_updates": 40, "max_full_filter_calls": 96, "max_seconds": 15,
            "completed_updates": updates, "native_qualification_cost_separate": True})
        handoff = (b"hepta.hcsn.coupled-fisher-handoff.v3\0"+bytes([0, 0])+binding+digest(payload)
                   +digest(solver)+digest(evaluation)+digest(cost)+digest(native)+struct.pack(">QQ", updates, attempts))
        record = {"schema": "hepta.hcsn.coupled-fisher-vector.v3", "operation_id": operation,
            "binding_digest": binding.hex(), "feature_digest": digest(feature).hex(),
            "dynamics_digest": digest(dynamics).hex(), "normalization_digest": digest(normalization).hex(),
            "native_parity_digest": digest(native).hex(), "max_updates": "40", "max_full_filter_calls": "96",
            **{key+"_digest": value.hex() for key, value in fields.items()},
            "payload": payload.hex(), "handoff": handoff.hex(), "solver_hex": solver.hex(),
            "evaluation_hex": evaluation.hex(), "cost_hex": cost.hex(), "native_hex": native.hex(),
            "weights": ",".join(repr(v) for v in row["parameters"]),
            "features": ",".join(repr(v) for v in vector["fields"]),
            "output_word": struct.pack("<d", vector["ordered_drift"])[::-1].hex()}
        records.append("\n".join(key+"="+value for key, value in record.items()))
        selected.append({"fit_index": index, "updates": updates, "attempts": attempts,
                         "selected_projected_gradient": row["observed_projected_gradient"],
                         "payload_sha256": digest(payload).hex(), "binding_digest": binding.hex()})
        for name, value in (("solver", solver), ("evaluation", evaluation), ("cost", cost), ("request", request)):
            (HERE/f"fisher_{index:02d}_{name}.json").write_bytes(value)
    if len(records) != 16:
        raise ValueError("all sixteen actual Fisher outcomes required")
    (FIXTURES/"fisher.vector").write_text("\n\n".join(records)+"\n")
    reference = load("rn64_oracle_v3", native_root/"upstream/reference.py")
    axis = load("rn64_axis_v3", HERE/"upstream/CASES.py")
    primitive = [row for group in axis.grouped_cases().values() for row in group]
    def lines(cases):
        output = []
        for case in cases:
            word = reference.expected(case)
            output.append("|".join([case["id"], case["function"], case["arguments"][0]["bytes_hex"],
                case["arguments"][1]["bytes_hex"], str(reference.result_status(word)), f"{word:016x}"]))
        return "\n".join(output)+"\n"
    (FIXTURES/"rn64.vector").write_text(lines(primitive))
    (FIXTURES/"native70.vector").write_text(lines(parity["cases"]))
    (HERE/"EXPORT.json").write_bytes(canonical({"schema": "hcsn.coupled_fisher_contract.export.v3",
        "source_panel_sha256": digest(raw).hex(), "source_HIA_manifest_sha256": digest((native_root/"MANIFEST.json").read_bytes()).hex(),
        "fisher_candidates": selected, "independent_primitive_cases": len(primitive), "actual_native_cases": len(parity["cases"]),
        "new_fits": 0, "new_native_executions": 0, "V2_modified": False}))
    print(json.dumps({"actual_Fisher_candidates": len(records), "primitive_cases": len(primitive), "native_cases": len(parity["cases"])}))


if __name__ == "__main__":
    run()

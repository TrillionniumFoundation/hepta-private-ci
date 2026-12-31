"""Bind one completed predeclared fit to already frozen replay rules."""
import argparse
import hashlib
import json
from pathlib import Path


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def publish(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    assert path.read_bytes() == raw
    return {"file": path.name, **pin(path)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--solve-result", required=True); parser.add_argument("--candidate-manifest", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    rules_path = here / "EVAL_RULES.declared.public.json"
    rules = json.loads(rules_path.read_bytes())
    assert rules["schema"] == "hepta.head-refit.evaluation-rules.v1"
    for name, row in rules["sources"].items():
        assert pin(here / name) == row
    fit_path, manifest_path = Path(args.solve_result).resolve(), Path(args.candidate_manifest).resolve()
    fit, manifest = json.loads(fit_path.read_bytes()), json.loads(manifest_path.read_bytes())
    assert fit["status"] == "COMPLETED_ALL_TRAIN_ONLY_HEAD_CANDIDATES_FROZEN"
    assert all(fit[key] is True for key in ("execution_completed", "matrix_completed", "all_before_after_identities_pass"))
    assert fit["protocol_sha256"] == rules["solve_protocol"]["sha256"] == manifest["solve_protocol_sha256"]
    assert fit["frozen_candidates"] == {"file": "CANDIDATES.frozen.public.json", **pin(manifest_path)}
    assert manifest["status"] == "FROZEN_ALL_24_COMPLETE_HOST_PARAMETER_PAYLOADS"
    assert [row["arm"] for row in manifest["arms"]] == rules["arm_order"] == [row["arm"] for row in fit["arms"]]
    assert fit["Predictor_calls"] == fit["original_parameter_writes"] == 0 and fit["validation_test_or_external_used_for_selection"] is False
    remote = Path(rules["expected_task_directory"])
    solve_root = Path(rules["solve_protocol"]["path"]).parent
    protocol = {**rules, "schema": "hepta.head-refit.evaluation-protocol.v1", "rules": {"path": str(remote / rules_path.name), "label": "evaluation_rules", **pin(rules_path)},
        "solve_result": {"path": str(solve_root / "output/RESULT.public.json"), "label": "solve_result", **pin(fit_path)},
        "candidate_manifest": {"path": str(solve_root / "output/CANDIDATES.frozen.public.json"), "label": "candidate_manifest", **pin(manifest_path)},
        "solve_private_directory": str(solve_root / "output/private")}
    protocol["read_only_inputs"] = list(rules["read_only_inputs"])
    for key in ("rules", "solve_result", "candidate_manifest"):
        protocol["read_only_inputs"].append(protocol[key])
    for fit_arm, arm in zip(fit["arms"], manifest["arms"]):
        assert fit_arm["methods"] == arm["methods"] and fit_arm["selected_gamma"] == arm["selected_gamma"]
        assert [m["method"] for m in arm["methods"]] == rules["matrix"]["methods"][1:]
        for method in arm["methods"]:
            row = method["private_weights"]
            assert row["file"] == arm["arm"] + "." + method["method"] + ".f64le" and row["bytes"] == 2129920
            protocol["read_only_inputs"].append({"path": str(solve_root / "output/private" / row["file"]), "label": "candidate/" + row["file"], **row})
    assert len({row["label"] for row in protocol["read_only_inputs"]}) == len(protocol["read_only_inputs"])
    protocol_pin = publish(here / "EVAL_PROTOCOL.declared.public.json", protocol)
    request = dict(rules["request_template"])
    request["args"] = [value.replace("__EVAL_PROTOCOL_SHA256__", protocol_pin["sha256"]) for value in request["args"]]
    assert "__EVAL_PROTOCOL_SHA256__" not in json.dumps(request)
    staging = list(rules["staging_files"]) + [{"file": rules_path.name, "local_path": str(rules_path), "remote_path": str(remote / rules_path.name), **pin(rules_path)},
        {"file": protocol_pin["file"], "local_path": str(here / protocol_pin["file"]), "remote_path": str(remote / protocol_pin["file"]), **{k: protocol_pin[k] for k in ("bytes", "sha256")}}]
    receipt = publish(here / "EVAL_REQUEST.declared.private.json", {"schema": "hepta.head-refit.evaluation-dispatch.v1", "state": "PREPARED_NOT_EXECUTED",
        "planned_single_request": request, "protocol": protocol_pin, "staging_files": staging,
        "candidate_manifest_local": str(manifest_path), "solve_result_local": str(fit_path), "no_hyperparameter_or_candidate_changes": True})
    print(json.dumps({"protocol": protocol_pin, "request": receipt, "candidate_count": 24}))


if __name__ == "__main__":
    main()

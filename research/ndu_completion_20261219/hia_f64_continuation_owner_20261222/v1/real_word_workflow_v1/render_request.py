"""Render a reviewed HIA request from actual completed predecessor envelopes.
This file calls no HIA tool, service, compiler, native image, model, or network.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def unwrap(value):
    if type(value) is dict and type(value.get("structuredContent")) is dict:
        value = value["structuredContent"]
    elif type(value) is dict and "contract_version" not in value and "content" in value:
        texts = [x["text"] for x in value["content"] if x.get("type") == "text"]
        need(len(texts) == 1, "one_server_envelope")
        value = json.loads(texts[0])
    need(type(value) is dict and value.get("contract_version") == "hepta.hia.agent-native.v1",
         "actual_hia_envelope_required")
    return value


def gate(step, response, installation):
    expected = step["expected"]
    need(response.get("status") == expected["status"], "unexpected_or_unresolved:" + step["id"])
    if expected["status"] == "rejected":
        error = response.get("error", {})
        need(all(error.get(k) == expected[k] for k in ("code", "phase", "message")),
             "exact_ABI_rejection_required")
        return
    result = response.get("result")
    need(type(result) is dict, "completed_result_required")
    tool = step["tool"]
    if tool == "hia_candidate":
        need(result.get("core_admitted") is True and result.get("adopted") is False, "candidate_admission")
    elif tool == "hia_verify":
        checks = result.get("checks", [])
        need(len(checks) == len(step["arguments"]["claims"]) and
             {x["claim"] for x in checks} == set(step["arguments"]["claims"]), "exact_proof_claims")
        for check in checks:
            need(check.get("status") == "proved" and
                 all(check["checker"]["installation"].get(k) == v for k, v in installation.items()) and
                 check.get("global_safety_proved") is False and
                 check.get("execution_authority_granted") is False, "scoped_proof_required")
            if check["claim"] == "lowering_refinement":
                need(check["checker"]["method"] == "independent_safe_core_machine_validation",
                     "independent_native_method_required")
    elif tool == "hia_emit":
        need(result.get("codegen_backend") == "hia-direct" and
             result.get("llvm_codegen_used") is False and result.get("external_assembler_used") is False and
             result.get("native_execution_observed") is False and result.get("adopted") is False,
             "actual_direct_emit_required")
    elif tool == "hia_evaluate":
        need(all(type(result.get(k)) is type(v) and result.get(k) == v for k, v in expected.items() if k != "status") and
             result.get("adopted") is False, "complete_finite_evaluation_required")
    elif tool == "hia_context":
        need(result.get("context_is_execution_authority") is False and
             result.get("resource_reservation_held") is False, "context_scope")


def pointer(value, path):
    for key in path.strip("/").split("/"):
        value = value[int(key)] if type(value) is list else value[key]
    return value


def replace(value, path, item):
    keys = path.strip("/").split("/")
    for key in keys[:-1]:
        value = value[int(key)] if type(value) is list else value[key]
    key = int(keys[-1]) if type(value) is list else keys[-1]
    need(value[key] is None, "binding_slot_was_not_null")
    need(type(item) is dict and type(item.get("id")) is str and
         type(item.get("sha256")) is str and DIGEST.fullmatch(item["sha256"]), "issued_reference_required")
    if "uri" in item:
        need(type(item["uri"]) is str and item["uri"].startswith("hia://artifacts/"), "issued_artifact_uri")
    need(set(item) in ({"id", "sha256"}, {"id", "sha256", "uri"}), "exact_reference_fields")
    value[key] = item


def main():
    need(len(sys.argv) == 5, "flow_step_response_dir_new_request")
    flow_path, step_id, response_root, destination = sys.argv[1:]
    flow = json.loads(Path(flow_path).read_bytes())
    steps = flow["steps"]; ids = [s["id"] for s in steps]
    need(len(ids) == len(set(ids)) == 35 and step_id in ids, "fixed_flow")
    index = ids.index(step_id); actual = {}
    for step in steps[:index]:
        response = unwrap(json.loads((Path(response_root) / (step["id"] + ".json")).read_bytes()))
        gate(step, response, flow["installation"])
        actual[step["id"]] = response
    step = steps[index]
    args = json.loads(json.dumps(step["arguments"]))
    for slot, binding in step["bindings"].items():
        replace(args, slot, pointer(actual[binding["step"]], binding["pointer"]))
    need(args["catalog_sha256"] == flow["catalog_sha256"], "fixed_catalog")
    output = (json.dumps({"tool": step["tool"], "arguments": args}, sort_keys=True,
                         separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(destination).open("xb") as f:
        f.write(output)
    print(json.dumps({"bytes": len(output), "sha256": hashlib.sha256(output).hexdigest(),
                      "dispatched": False}, sort_keys=True))


if __name__ == "__main__":
    main()

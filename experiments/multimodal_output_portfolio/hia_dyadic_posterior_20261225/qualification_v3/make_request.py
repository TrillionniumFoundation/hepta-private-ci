"""Write one MCP request as data. This program never calls a tool or native code."""
import argparse
import re
from pathlib import Path

from qualification_io import admit_prepared, artifact_ref, create_json, read_json, sha256

from identity_contract import STAGES, expected_identity, validate_request_identity


def build_request(stage, prepared, references):
    prepared = Path(prepared)
    admit_prepared(prepared)
    return build_payload(stage, prepared / "source_snapshot", prepared / "WORKLOAD.json", references)


def build_payload(stage, source, workload, references):
    """Pure request construction; synthetic identity precheck never submits it."""
    source, workload = Path(source), Path(workload)
    profile = read_json(source / "CONTEXT_PROFILE.json")
    identity = expected_identity(stage, source)
    common = {"catalog_sha256": identity["catalog_sha256"],
              "request_key": identity["request_key"]}
    paths = {"source": source / "posterior16.hia", "workload": workload,
             "objective": source / "OBJECTIVE.json", "cost": source / "COST_POLICY.json"}

    def ref(name):
        value = artifact_ref(references[name])
        if name in paths and value["sha256"] != sha256(paths[name].read_bytes()):
            raise ValueError("returned input artifact differs from frozen bytes: " + name)
        return value

    def context():
        value = references["context"]
        if set(value) != {"id", "sha256"} or not value["id"].startswith("ctx-"):
            raise ValueError("copy the exact returned context identity")
        if not re.fullmatch("[0-9a-f]{64}", value["sha256"]):
            raise ValueError("invalid context digest")
        return dict(value)

    if stage in paths:
        text = paths[stage].read_bytes().decode("utf-8")
        if len(text) > 65536:
            raise ValueError("input exceeds discovered inline character bound")
        tool, extra = "hia_artifact", {
            "artifact_profile": profile["artifact_profile"],
            "source": {"kind": "utf8", "text": text}}
    elif stage == "context":
        tool, extra = "hia_context", {
            "compiler_profile": profile["compiler_profile"],
            "target_profile": profile["target_profile"], "baseline_program": None,
            "objective": ref("objective"), "workload": ref("workload"),
            "budget": dict(profile["budget"], cost_policy=ref("cost"))}
    elif stage == "candidate":
        tool, extra = "hia_candidate", {
            "context": context(), "change": {
                "kind": "import", "format": "hia-asm.v1", "source": ref("source")}}
    elif stage in ("core_verify", "encoding", "lowering"):
        subject = {"kind": "core"} if stage == "core_verify" else {
            "kind": "native_artifact", "backend_profile": profile["backend_profile"],
            "native_artifact": ref("native_artifact"), "build_receipt": ref("build_receipt")}
        claims = {"core_verify": ["core_admission", "behavior_equivalence"],
                  "encoding": ["encoding_check"], "lowering": ["lowering_refinement"]}[stage]
        tool, extra = "hia_verify", {
            "context": context(), "candidate": ref("candidate"),
            "base_program": ref("candidate") if stage == "core_verify" else None,
            "validation_profile": profile["validation_profile"],
            "subject": subject, "claims": claims}
    elif stage == "emit":
        tool, extra = "hia_emit", {
            "context": context(), "candidate": ref("candidate"),
            "backend_profile": profile["backend_profile"], "output_kind": "shared",
            "codegen": {"kind": "canonical", "lowering_profile": profile["lowering_profile"]},
            "verification_receipts": [ref("core_receipt")]}
    elif stage == "evaluate":
        tool, extra = "hia_evaluate", {
            "context": context(), "baseline_artifact": ref("native_artifact"),
            "candidate_artifact": ref("native_artifact"), "build_receipt": ref("build_receipt"),
            "verification_receipts": [ref(x) for x in
                                      ("core_receipt", "encoding_receipt", "lowering_receipt")]}
    else:
        raise ValueError("unknown frozen request stage")
    request = {"tool": "mcp__codex_apps__h_" + tool, "arguments": dict(common, **extra)}
    validate_request_identity(request, identity)
    return request


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    refs = read_json(args.references)
    request = build_request(args.stage, args.prepared, refs)
    request["references_file_sha256"] = sha256(args.references.read_bytes())
    request["prepared_manifest_sha256"] = sha256(
        (args.prepared / "PREPARED_MANIFEST.json").read_bytes())
    request["tool_called_by_this_program"] = False
    create_json(args.output, request)


if __name__ == "__main__":
    main()

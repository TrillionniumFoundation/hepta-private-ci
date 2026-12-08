"""Complete public state migration/update/restore; no owner data selection."""

import argparse
import json
import sys
import time

from .belief import SCHEMA as LEGACY_STATE
from .child import ARTIFACT, MAX_BYTES, read_entries
from .child_identity import identity as legacy_identity
from .common import canonical, fields, name, nonce, sha
from .stage_belief import SCHEMA as STATE, restore, update
from .stage_identity import identity


REQUEST = "hepta.public-stage-window-child-request.v1"
RESPONSE = "hepta.public-stage-window-child-response.v1"


def execute(raw, expected_sha256):
    wall, cpu = time.perf_counter(), time.process_time()
    nonce(expected_sha256)
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES or sha(raw) != expected_sha256:
        raise ValueError("complete bounded stdin bytes and original SHA required")
    request = json.loads(raw)
    if raw != (canonical(request)+"\n").encode():
        raise ValueError("canonical complete stdin request required")
    fields(request, ("schema", "operation_id", "mode", "expected_identity", "prior_artifact",
        "prior_artifact_sha256", "sources", "stage_windows"))
    name(request["operation_id"])
    mode = request["mode"]
    if request["schema"] != REQUEST or mode not in ("migrate", "continue", "restore"):
        raise ValueError("registered public stage-state child mode required")
    actual_identity = identity()
    if canonical(request["expected_identity"]) != canonical(actual_identity):
        raise ValueError("public source or declared runtime differs from the frozen epoch")
    prior = request["prior_artifact"]
    nonce(request["prior_artifact_sha256"])
    fields(prior, ("schema", "identity", "checkpoint"))
    if sha((canonical(prior)+"\n").encode()) != request["prior_artifact_sha256"]:
        raise ValueError("complete original prior artifact bytes changed")
    expected_prior = legacy_identity() if mode == "migrate" else actual_identity
    if prior["schema"] != ARTIFACT or canonical(prior["identity"]) != canonical(expected_prior):
        raise ValueError("prior must belong to the explicitly selected derivation epoch")
    old = prior["checkpoint"]
    if type(old) is not dict or old.get("schema") != (LEGACY_STATE if mode == "migrate" else STATE):
        raise ValueError("explicit migration or current state schema required")
    sources, manifest = read_entries(request["sources"], 256)
    windows = request["stage_windows"]
    if mode == "restore":
        previous, previous_windows = restore(old)
        if set(previous) != set(sources) or canonical(windows) != canonical(previous_windows):
            raise ValueError("restore requires exactly the prior complete source and window sets")
        current, derivations = old, [old]
    else:
        current = update(old, sources, windows)
        derivations = [old, current]
    artifact = dict(schema=ARTIFACT, identity=actual_identity, checkpoint=current)
    encoded = (canonical(artifact)+"\n").encode()
    if canonical(identity()) != canonical(actual_identity):
        raise ValueError("public source or declared runtime changed while processing")
    return dict(schema=RESPONSE, status="COMPLETED", mode=mode, operation_id=request["operation_id"],
        request_sha256=expected_sha256, request_bytes=len(raw), prior_artifact_sha256=request["prior_artifact_sha256"],
        artifact=artifact, artifact_sha256=sha(encoded), artifact_bytes=len(encoded),
        actual_source_read_manifest=manifest,
        actual_window_read_manifest=[dict(descriptor=w, descriptor_sha256=sha(canonical(w).encode())) for w in windows],
        prior_source_copies=len(old["sources"]), prior_window_records=len(old.get("stage_windows", [])),
        checkpoint_recomputations=len(derivations),
        arithmetic_function_evaluations=sum(s["derived"]["arithmetic_function_evaluations"] for s in derivations),
        enumeration_nodes=sum(s["derived"]["enumeration_nodes"] for s in derivations),
        source_set_changed=current["sources"] != old["sources"],
        window_set_changed=current["stage_windows"] != old.get("stage_windows", []),
        process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="complete stdin validation, declared identity reads, all prior/current derivations and artifact encoding; imports/stdin read/response encoding excluded",
        source_authorization="external owner must authorize sources and bind historical windows; child grants no custody or current rights",
        native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION", independent_science_n=0,
        additional_tool_calls=0, neural_forwards=0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        result = execute(sys.stdin.buffer.read(MAX_BYTES+1), args.request_sha256)
    except Exception as error:
        result = dict(schema=RESPONSE, status="FAILED", artifact=None,
            error_type=type(error).__name__, error=str(error) if type(error) is ValueError else "public request processing failed",
            native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION", independent_science_n=0,
            process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

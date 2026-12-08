"""One bounded stdin request; actual source permissions remain with the native owner."""

import argparse
import json
import sys
import time

from .public_belief import checkpoint, restore
from .public_child_identity import identity, sha
from .public_exposure import nonce, parse
from .store import canonical, fields, name


REQUEST = "hepta.public-tool-learner-request.v1"
ARTIFACT = "hepta.public-tool-learner-artifact.v1"
MAX_BYTES = 6*1024*1024


def execute(raw, expected_sha256):
    wall, cpu = time.perf_counter(), time.process_time()
    nonce(expected_sha256)
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES or sha(raw) != expected_sha256:
        raise ValueError("complete bounded stdin bytes and exact digest required")
    request = json.loads(raw)
    if raw != (canonical(request)+"\n").encode():
        raise ValueError("canonical complete request required")
    fields(request, ("schema", "operation_id", "mode", "expected_identity", "prior_artifact", "sources"))
    name(request["operation_id"])
    mode = request["mode"]
    if request["schema"] != REQUEST or mode not in ("fit", "continue", "restore"):
        raise ValueError("registered public learning operation required")
    entries = request["sources"]
    if type(entries) is not list or not 1 <= len(entries) <= 256:
        raise ValueError("bounded nonempty complete current source set required")
    sources, read_manifest = [], []
    for entry in entries:
        fields(entry, ("body_utf8", "body_sha256"))
        if type(entry["body_utf8"]) is not str:
            raise ValueError("actual complete public body required")
        body = entry["body_utf8"].encode("ascii")
        if sha(body) != entry["body_sha256"]:
            raise ValueError("current source bytes differ from the supplied body digest")
        value = parse(body)
        if body in sources:
            raise ValueError("duplicate source copy in the complete current set")
        sources.append(body)
        read_manifest.append(dict(source_id=value["source_id"], body_sha256=sha(body), bytes=len(body)))
    actual_identity = identity()
    if canonical(actual_identity) != canonical(request["expected_identity"]):
        raise ValueError("public learner implementation or declared runtime changed")
    prior = request["prior_artifact"]
    old_work, old_nodes, old_state = 0, 0, None
    if mode == "fit":
        if prior is not None:
            raise ValueError("fit starts from an explicit empty prior")
    else:
        fields(prior, ("schema", "identity", "checkpoint"))
        if prior["schema"] != ARTIFACT or canonical(prior["identity"]) != canonical(actual_identity):
            raise ValueError("prior artifact requires the same implementation epoch")
        old_state = prior["checkpoint"]
        fields(old_state, ("schema", "sources", "derived"))
        if type(old_state["sources"]) is not list or any(type(s) is not str for s in old_state["sources"]):
            raise ValueError("prior must carry its complete public source bodies")
        old_bytes = [s.encode("ascii") for s in old_state["sources"]]
        if not set(old_bytes) <= set(sources):
            raise ValueError("prior data cannot bypass complete current source admission")
        if mode == "restore" and set(old_bytes) != set(sources):
            raise ValueError("restore requires exactly the retained complete source set")
        restore(old_state)
        old_work, old_nodes = old_state["derived"]["arithmetic_function_evaluations"], old_state["derived"]["enumeration_nodes"]
    current = old_state if mode == "restore" else checkpoint(sources)
    artifact = dict(schema=ARTIFACT, identity=actual_identity, checkpoint=current)
    encoded = (canonical(artifact)+"\n").encode()
    if canonical(identity()) != canonical(actual_identity):
        raise ValueError("public learner source or runtime changed during the operation")
    extra = current["derived"] if mode != "restore" else dict(arithmetic_function_evaluations=0, enumeration_nodes=0)
    return dict(schema="hepta.public-tool-learner-response.v1", status="COMPLETED", operation_id=request["operation_id"],
        mode=mode, request_sha256=expected_sha256, request_bytes=len(raw), artifact=artifact,
        artifact_sha256=sha(encoded), artifact_bytes=len(encoded), actual_read_manifest=read_manifest,
        source_set_changed=old_state is None or current["sources"] != old_state["sources"],
        conditional_state_changed=old_state is None or canonical(current["derived"]) != canonical(old_state["derived"]),
        arithmetic_function_evaluations=old_work+extra["arithmetic_function_evaluations"],
        enumeration_nodes=old_nodes+extra["enumeration_nodes"],
        process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="stdin validation, declared identity reads twice, prior recomputation, current derivation and artifact serialization; imports/stdin read/response serialization excluded",
        source_authorization="external owner must authorize all input bodies before this process is launched",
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
        result = dict(schema="hepta.public-tool-learner-response.v1", status="FAILED", artifact=None,
            error_type=type(error).__name__, error=str(error) if type(error) is ValueError else "public request processing failed",
            native_authority=False,
            process_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
            adoption_status="NO_ADOPTION", independent_science_n=0)
    sys.stdout.write(canonical(result)+"\n")
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

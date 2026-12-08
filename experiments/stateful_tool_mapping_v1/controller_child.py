"""Bounded public stdin only; neither private world data nor owner requests enter."""
import argparse
import json
import sys
import time
from experiments.stateful_tool_loop_v2.child import ARTIFACT, MAX_BYTES, read_entries
from experiments.stateful_tool_loop_v2.common import canonical, fields, name, nonce, sha
from .controller_identity import identity
from .protocol import continued_readiness, next_fixed_probe

REQUEST = "hepta.fixed-mapping-controller-request.v1"
RESPONSE = "hepta.fixed-mapping-controller-response.v1"


def artifact(text, digest, expected):
    if type(text) is not str:
        raise ValueError("complete public Artifact text required")
    nonce(digest)
    raw = text.encode("ascii")
    if not 1 <= len(raw) <= MAX_BYTES or sha(raw) != digest:
        raise ValueError("complete public Artifact pin changed")
    value = json.loads(raw)
    fields(value, ("schema", "identity", "checkpoint"))
    if raw != (canonical(value)+"\n").encode("ascii") or value["schema"] != ARTIFACT or value["identity"] != expected:
        raise ValueError("canonical original Artifact and unchanged producer identity required")
    return value


def execute(raw, expected_sha):
    wall, cpu = time.perf_counter(), time.process_time()
    nonce(expected_sha)
    if type(raw) is not bytes or not 1 <= len(raw) <= MAX_BYTES or sha(raw) != expected_sha:
        raise ValueError("complete bounded original stdin pin required")
    request = json.loads(raw)
    fields(request, ("schema", "operation_id", "mode", "expected_identity", "prior_artifact_utf8",
        "prior_artifact_sha256", "probe_entries", "continued_artifact_utf8", "continued_artifact_sha256",
        "run_id", "world_id", "episode_id"))
    name(request["operation_id"])
    current = identity()
    if raw != (canonical(request)+"\n").encode("ascii") or request["schema"] != REQUEST or request["expected_identity"] != current:
        raise ValueError("original canonical request and actual public implementation required")
    prior = artifact(request["prior_artifact_utf8"], request["prior_artifact_sha256"], current["producer"])
    entries = request["probe_entries"]
    probes, manifest = ([], []) if type(entries) is list and not entries else read_entries(entries, 3)
    if request["mode"] == "next_probe":
        if request["continued_artifact_utf8"] is not None or request["continued_artifact_sha256"] is not None:
            raise ValueError("future continued state cannot enter an earlier probe decision")
        answer = next_fixed_probe(prior["checkpoint"], probes, request["run_id"], request["world_id"], request["episode_id"])
    elif request["mode"] == "continued_ready":
        updated = artifact(request["continued_artifact_utf8"], request["continued_artifact_sha256"], current["producer"])
        answer = continued_readiness(prior["checkpoint"], probes, updated["checkpoint"],
                                     request["run_id"], request["world_id"], request["episode_id"])
    else:
        raise ValueError("closed controller mode required")
    if identity() != current:
        raise ValueError("public source/runtime changed during calculation")
    return dict(schema=RESPONSE, status="COMPLETED", request_sha256=expected_sha, request_bytes=len(raw),
        operation_id=request["operation_id"], mode=request["mode"], implementation=current,
        prior_artifact_sha256=request["prior_artifact_sha256"], continued_artifact_sha256=request["continued_artifact_sha256"],
        actual_probe_read_manifest=manifest, answer=answer, process_cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.perf_counter()-wall, cost_scope="full validation, identity twice and all conditional derivations; imports/stdio excluded",
        additional_tool_calls=0, model_updates=0, native_authority=False, independent_science_n=0, adoption="NO_ADOPTION")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        value = execute(sys.stdin.buffer.read(MAX_BYTES+1), args.request_sha256)
    except Exception as error:
        value = dict(schema=RESPONSE, status="FAILED", error_type=type(error).__name__,
            error=str(error) if type(error) is ValueError else "public controller failed",
            wall_seconds=time.perf_counter()-wall, process_cpu_seconds=time.process_time()-cpu,
            native_authority=False, independent_science_n=0, adoption="NO_ADOPTION")
    sys.stdout.write(canonical(value)+"\n")
    return 0 if value["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Execute the already derived v1 stale-stage counterexample in one new owned world."""

import argparse
import json
from pathlib import Path
import secrets
import time

from experiments.stateful_tool_dev1 import store
from experiments.stateful_tool_dev1.boundary_io import write
from experiments.stateful_tool_dev1.public_child_identity import identity, sha


def run(output):
    output.mkdir()
    wall, cpu = time.perf_counter(), time.process_time()
    original_identity = identity()
    info = store.create_database(output / "world.sqlite", "public_cas_counterexample", "legacy_v1",
        dict(zip((f"k{i}" for i in range(8)), store.FUNCTIONS, strict=True)), secrets.token_bytes(32), dict(a=13))
    schedule = [
        ("writer_a", "a_read", "read", dict(object_key="a")),
        ("writer_a", "a_stage", "stage", dict(object_key="a", token="k2", expected_version=0)),
        ("writer_a", "a_check_stage", "read", dict(object_key="a")),
        ("writer_b", "b_replace_stage", "stage", dict(object_key="a", token="k0", expected_version=0)),
        ("writer_a", "a_commit_old_version", "commit", dict(object_key="a", expected_version=0)),
        ("goal_readback", "final_read", "read", dict(object_key="a"))]
    requests = [dict(schema=store.SCHEMA, request_id=key, **{k: info[k] for k in
        ("deployment_id", "revision", "environment_commitment")}, operation=operation, arguments=arguments)
        for _, key, operation, arguments in schedule]
    plan = dict(schema="hepta.stage-cas-v1-counterexample-plan.v1", goal=dict(object_key="a", target_value=26),
        actual_store_sha256=sha(Path(store.__file__).read_bytes()), supporting_runtime_identity=original_identity,
        runner_sha256=sha(Path(__file__).read_bytes()), actors=[row[0] for row in schedule], requests=requests,
        execution="two logical writers interleaved through six actual SQLite transactions in one process",
        expected_final_value=14, automatic_retries=0, independent_science_n=0)
    plan_sha = write(output / "PLAN.json", plan)
    responses, error = [], None
    try:
        for index, request in enumerate(requests, 1):
            raw = (store.canonical(request)+"\n").encode()
            write(output / f"ATTEMPT-{index:02}.json", dict(plan_sha256=plan_sha, actor=schedule[index-1][0],
                raw_request_utf8=raw.decode(), raw_request_sha256=sha(raw)))
            response = store.apply_request(output / "world.sqlite", raw)
            write(output / f"RESPONSE-{index:02}.json", response)
            responses.append(response)
    except Exception as failure:
        error = dict(type=type(failure).__name__, message=str(failure))
    final = store.owner_snapshot(output / "world.sqlite")
    observed = error is None and len(responses) == 6 and (
        responses[2]["receipt"]["outcome"]["staged_value"] == 26
        and responses[4]["receipt"]["outcome"] == dict(status="ACCEPTED", version=1)
        and responses[5]["receipt"]["outcome"]["value"] == 14
        and final["world"] == [dict(object_key="a", value=14, version=1, staged_value=None, staged_base=None)])
    if identity() != original_identity:
        error = dict(type="SourceChanged", message="frozen v1 implementation changed during the counterexample")
        observed = False
    result = dict(schema="hepta.stage-cas-v1-counterexample-result.v1",
        status="COUNTEREXAMPLE_OBSERVED" if observed else "FAILED", error=error,
        actual_tool_calls=len(responses), attempted_tool_calls=index, final_world=final,
        expected_goal=26, actual_final_value=final["world"][0]["value"],
        goal_met_at_final_read=False if observed else None, process_cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.perf_counter()-wall, additional_os_workers=0, independent_science_n=0,
        native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION")
    write(output / "RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    result = run(parser.parse_args().output)
    print(json.dumps(result, sort_keys=True))
    raise SystemExit(result["status"] != "COUNTEREXAMPLE_OBSERVED")

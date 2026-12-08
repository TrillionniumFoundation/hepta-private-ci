"""Run three fresh public-only learning processes against already frozen tool observations."""

import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from .boundary_io import write
from .public_child import REQUEST
from .public_child_identity import FILES, ROOT, identity, sha
from .public_exposure import parse
from .store import canonical


MANIFEST_SHA = "83a8fda06a65293c328f277ea64eaf12c44929224ce31245d1f4bffe23e8bf5c"
BOOTSTRAP = "import sys; sys.path.insert(0,sys.argv.pop(1)); from experiments.stateful_tool_dev1.public_child import main; raise SystemExit(main())"


def sources_from(public):
    manifest_raw = (public / "MANIFEST.json").read_bytes()
    if sha(manifest_raw) != MANIFEST_SHA:
        raise ValueError("frozen public manifest changed before process admission")
    manifest = json.loads(manifest_raw)
    sources = []
    for index, entry in enumerate(manifest["sources"], 1):
        if entry["file"] != f"source-{index:02}.json":
            raise ValueError("ordered frozen public source filename differs")
        path = public / entry["file"]
        if path.is_symlink():
            raise ValueError("public body link rejected")
        raw = path.read_bytes()
        body = parse(raw)
        if sha(raw) != entry["body_sha256"] or len(raw) != entry["bytes"] or body["source_id"] != entry["source_id"]:
            raise ValueError("frozen public source bytes changed")
        sources.append(raw)
    if len(sources) != 20:
        raise ValueError("complete original twenty public sources required")
    return sources


def private_guards(public):
    # This owner audit stays in this parent process; none is sent to the learner.
    audit = json.loads((public.parent / "owner/AUDIT.json").read_bytes())
    values = [audit[k] for k in ("original_environment_commitment", "original_index_sha256", "original_plan_sha256", "original_sqlite_sha256")]
    for row in audit["private_to_public_rows"]:
        values.extend(value for key, value in row["original"].items() if key.endswith("_sha256"))
    return sorted(set(values))


def check_public_input(raw, guards):
    if any(value.encode() in raw for value in guards):
        raise ValueError("private owner original digest entered actual child stdin")
    for forbidden in ("owner_world_sha256", "environment_commitment", "original_plan", "private_to_public_rows", "reception_payload"):
        if forbidden.encode() in raw:
            raise ValueError("private field entered actual child stdin")


def save_raw(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def run(output, public):
    wall, cpu = time.perf_counter(), time.process_time()
    sources, guards, pinned = sources_from(public), private_guards(public), identity()
    output.mkdir()
    results, processes, prior, failed = [], [], None, None
    try:
        runtime = output / "runtime"
        package = runtime / "experiments/stateful_tool_dev1"
        package.mkdir(parents=True)
        for name in FILES:
            raw = (ROOT / name).read_bytes()
            if sha(raw) != pinned["project_module_sha256"][name]:
                raise ValueError("source changed while copying the public runtime")
            save_raw(package / name, raw)
        plan = dict(schema="hepta.public-tool-child-boundary-plan.v1", public_manifest_sha256=MANIFEST_SHA,
            child_identity=pinned, boundary_source_sha256=sha(Path(__file__).read_bytes()),
            workers=[dict(mode="fit", current_entries=2, prior_entries=0),
                dict(mode="continue", current_entries=20, prior_entries=2), dict(mode="restore", current_entries=20, prior_entries=20)],
            expected_compatible_bijections=[720, 24, 24], expected_arithmetic_function_evaluations=[16, 48, 32],
            timeout_seconds=30, automatic_retries=0, new_tool_calls=0, independent_science_n=0)
        plan_sha = write(output / "PLAN.json", plan)
        for index, phase in enumerate(plan["workers"], 1):
            incoming = sources[:phase["current_entries"]]
            request = dict(schema=REQUEST, operation_id=f"public_boundary_{index}", mode=phase["mode"],
                expected_identity=pinned, prior_artifact=prior,
                sources=[dict(body_utf8=s.decode(), body_sha256=sha(s)) for s in incoming])
            raw = (canonical(request)+"\n").encode()
            check_public_input(raw, guards)
            folder = output / f"worker-{index:02}"
            folder.mkdir()
            save_raw(folder / "STDIN.json", raw)
            argv = [sys.executable, "-I", "-S", "-B", "-c", BOOTSTRAP, str(runtime.resolve()), "--request-sha256", sha(raw)]
            write(folder / "ATTEMPT.json", dict(plan_sha256=plan_sha, worker=index, argv=argv,
                stdin_sha256=sha(raw), stdin_bytes=len(raw), current_entries=len(incoming), prior_entries=phase["prior_entries"],
                environment=dict(LANG="C.UTF-8", LC_ALL="C.UTF-8"), no_private_originals_in_stdin=True))
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            start = time.perf_counter()
            record = dict(worker=index, pid=None, returncode=None, timed_out=False, stdout_sha256=None, stderr_sha256=None)
            processes.append(record)
            process = subprocess.Popen(argv, cwd=runtime, env={"LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            record["pid"] = process.pid
            try:
                stdout, stderr = process.communicate(raw, timeout=30)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                process.kill()
                stdout, stderr = process.communicate()
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record.update(returncode=process.returncode, wall_seconds=time.perf_counter()-start,
                process_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
            save_raw(folder / "STDOUT.bin", stdout)
            save_raw(folder / "STDERR.bin", stderr)
            write(folder / "PROCESS.json", record)
            if process.returncode or record["timed_out"]:
                raise RuntimeError("original public child failed; no automatic retry")
            result = json.loads(stdout)
            expected_manifest = [dict(source_id=parse(s)["source_id"], body_sha256=sha(s), bytes=len(s)) for s in incoming]
            artifact_raw = (canonical(result["artifact"])+"\n").encode()
            if (result["status"] != "COMPLETED" or result["request_sha256"] != sha(raw)
                    or result["artifact_sha256"] != sha(artifact_raw) or result["artifact"]["identity"] != pinned
                    or result["actual_read_manifest"] != expected_manifest or result["native_authority"] is not False):
                raise ValueError("actual response does not bind the complete public request and artifact")
            save_raw(folder / "ARTIFACT.json", artifact_raw)
            results.append(result)
            prior = result["artifact"]
        copied = {p.name: sha(p.read_bytes()) for p in package.glob("*.py")}
        gates = dict(three_distinct_fresh_processes=len({p["pid"] for p in processes}) == 3,
            complete_read_entries=[len(r["actual_read_manifest"]) for r in results] == [2, 20, 20],
            compatible_bijections=[r["artifact"]["checkpoint"]["derived"]["contexts"][0]["compatible_bijections"] for r in results] == [720, 24, 24],
            all_recomputation_counted=[r["arithmetic_function_evaluations"] for r in results] == [16, 48, 32],
            exact_cold_restore=results[1]["artifact_sha256"] == results[2]["artifact_sha256"],
            unchanged_public_runtime=copied == pinned["project_module_sha256"] == identity()["project_module_sha256"],
            all_original_exposures_retained=len(prior["checkpoint"]["sources"]) == 20,
            original_conflict_retained=len(prior["checkpoint"]["derived"]["quarantined_requests"]) == 1,
            no_private_owner_originals_in_inputs=True)
        if not all(gates.values()):
            raise ValueError("declared public process boundary gate failed: "+canonical(gates))
    except Exception as error:
        failed = dict(type=type(error).__name__, message=str(error))
    result = dict(schema="hepta.public-tool-child-boundary-result.v1", status="BOUNDARY_PASS" if failed is None else "FAILED",
        error=failed, processes=processes, planned_workers=3, attempted_workers=len(processes), completed_workers=len(results),
        unresolved_worker_results=len(processes)-len(results),
        gates=locals().get("gates", {}), private_digest_guard_count=len(guards),
        completed_worker_current_body_entries_read=sum(len(r["actual_read_manifest"]) for r in results),
        prior_embedded_body_entries=[0, 2, 20][:len(results)], unique_original_tool_exposures=20,
        artifact_sha256=[r["artifact_sha256"] for r in results],
        arithmetic_function_evaluations=sum(r["arithmetic_function_evaluations"] for r in results),
        enumeration_nodes=sum(r["enumeration_nodes"] for r in results),
        completed_worker_internal_cpu_seconds=sum(r["process_cpu_seconds"] for r in results),
        parent_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        full_child_cpu_seconds=sum(p["process_cpu_seconds"] for p in processes)
            if all("process_cpu_seconds" in p for p in processes) else None,
        cost_scope="parent starts before input validation/runtime copying; includes preattempt fsync and original child processes; final RESULT serialization excluded; internal child CPU is an included subtotal",
        actual_new_tool_calls=0, automatic_retries=0, neural_forwards=0, independent_science_n=0,
        native_authority=False, qualified_risk=None, adoption_status="NO_ADOPTION")
    write(output / "RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--public", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.output, args.public)
    print(canonical(result))
    raise SystemExit(result["status"] != "BOUNDARY_PASS")

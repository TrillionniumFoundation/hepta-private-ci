"""Read original process bytes and make a complete immutable index; no model invocation."""

import hashlib
import json
from pathlib import Path
import time


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    root = Path(__file__).resolve().parent
    run = root / "child-execution-v1"
    files = {}
    for path in sorted(run.rglob("*")):
        if path.is_symlink():
            raise ValueError("unexpected link in preserved actual bytes")
        if path.is_file():
            raw = path.read_bytes()
            files[path.relative_to(run).as_posix()] = dict(sha256=sha(raw), bytes=len(raw))
    summary = json.loads((run / "RESULT.json").read_bytes())
    plan = json.loads((run / "PLAN.json").read_bytes())
    rows = []
    for index in range(1, 4):
        folder = run / f"worker-{index:02}"
        stdin = (folder / "STDIN.json").read_bytes()
        stdout = (folder / "STDOUT.bin").read_bytes()
        artifact = (folder / "ARTIFACT.json").read_bytes()
        attempt = json.loads((folder / "ATTEMPT.json").read_bytes())
        process = json.loads((folder / "PROCESS.json").read_bytes())
        request, response = json.loads(stdin), json.loads(stdout)
        if (attempt["stdin_sha256"] != sha(stdin) or response["request_sha256"] != sha(stdin)
                or process["stdout_sha256"] != sha(stdout) or process["returncode"] != 0
                or process["stderr_sha256"] != sha((folder / "STDERR.bin").read_bytes())
                or response["artifact_sha256"] != sha(artifact)
                or artifact != (canonical(response["artifact"])+"\n").encode()
                or summary["processes"][index-1] != process
                or response["artifact"]["identity"] != plan["child_identity"]):
            raise ValueError("original process identity or bytes do not join")
        sources = request["sources"]
        expected = [dict(source_id=json.loads(s["body_utf8"])["source_id"],
            body_sha256=sha(s["body_utf8"].encode()), bytes=len(s["body_utf8"].encode())) for s in sources]
        if response["actual_read_manifest"] != expected:
            raise ValueError("original actual read manifest differs")
        rows.append(dict(worker=index, pid=process["pid"], current_entries=len(sources),
            prior_entries=0 if request["prior_artifact"] is None else len(request["prior_artifact"]["checkpoint"]["sources"]),
            stdin_sha256=sha(stdin), artifact_sha256=sha(artifact),
            functional_facts=response["artifact"]["checkpoint"]["derived"]["functional_facts"],
            compatible_bijections=response["artifact"]["checkpoint"]["derived"]["contexts"][0]["compatible_bijections"],
            arithmetic_function_evaluations=response["arithmetic_function_evaluations"], enumeration_nodes=response["enumeration_nodes"]))
    copy = {p.name: sha(p.read_bytes()) for p in (run / "runtime/experiments/stateful_tool_dev1").glob("*.py")}
    if copy != plan["child_identity"]["project_module_sha256"] or rows[1]["artifact_sha256"] != rows[2]["artifact_sha256"]:
        raise ValueError("saved implementation or cold artifact differs")
    value = dict(schema="hepta.public-tool-child-original-index.v1", files=files, file_count=len(files),
        total_bytes=sum(v["bytes"] for v in files.values()), original_rows=rows, original_status=summary["status"],
        additional_worker_processes=0, additional_tool_calls=0, additional_model_derivations=0,
        independent_science_n=0, native_authority=False, cpu_seconds=time.process_time()-cpu,
        wall_seconds=time.perf_counter()-wall)
    with (root / "CHILD-READONLY-INDEX.json").open("x") as stream:
        stream.write(canonical(value)+"\n")
    print(canonical({key: value[key] for key in ("file_count", "total_bytes", "original_status", "cpu_seconds", "wall_seconds")}))


if __name__ == "__main__":
    main()

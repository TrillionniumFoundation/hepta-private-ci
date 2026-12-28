"""Wrap a frozen offline experiment and retain complete or partial results."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

TEMPLATE = '''import base64, hashlib, io, json, os, pathlib, platform, resource, subprocess, sys, tempfile, time, zipfile
out = pathlib.Path.cwd()
started = time.perf_counter()
cpu = time.process_time()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
raw = base64.b64decode(PAYLOAD, validate=True)
if hashlib.sha256(raw).hexdigest() != BUNDLE_SHA:
    raise ValueError("bundle identity")
with tempfile.TemporaryDirectory(prefix="hepta-r17-fast-") as directory:
    root = pathlib.Path(directory)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or sum(x.file_size for x in archive.infolist()) > 8000000:
            raise ValueError("bundle bounds")
        for name in names:
            path = pathlib.PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("bundle path")
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    result_dir = root / "results"
    result_dir.mkdir()
    error = None
    print(json.dumps({"stage":"running", "bundle_sha256":BUNDLE_SHA}), flush=True)
    with (result_dir / "process_stdout.txt").open("w") as stdout, (result_dir / "process_stderr.txt").open("w") as stderr:
        try:
            process = subprocess.run([sys.executable, "-B", str(root / "run.py"), "--mode", "full",
                                      "--output", str(result_dir)], cwd=root,
                                     stdout=stdout, stderr=stderr, timeout=1750)
            code = process.returncode
        except subprocess.TimeoutExpired:
            code = 124
            error = "exceeded 1750 seconds; partial evidence retained"
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    summary_path = result_dir / "results.json"
    summary = json.loads(summary_path.read_bytes()) if summary_path.is_file() else {}
    files = []
    for path in sorted(result_dir.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            files.append(dict(path=str(path.relative_to(result_dir)), bytes=len(data),
                              sha256=hashlib.sha256(data).hexdigest()))
    (result_dir / "collected_manifest.json").write_text(json.dumps({"files":files}, indent=2, sort_keys=True)+"\\n")
    with zipfile.ZipFile(out / "fast_artifacts.zip", "x", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(result_dir.rglob("*")):
            if path.is_file():
                archive.write(path, str(path.relative_to(result_dir)))
    report = dict(schema="hepta.r17.cloud-fast-experiment.v1", bundle_sha256=BUNDLE_SHA,
                  experiment_exit_code=code, error=error,
                  complete=code == 0 and summary.get("completed_mode") == "full",
                  python=sys.version, platform=platform.platform(), cpu_count=os.cpu_count(),
                  requested_device="cpu", semantic_runs=len(summary.get("semantic_replays", [])),
                  timing_runs=len(summary.get("timing_runs", [])),
                  self_cpu_seconds=time.process_time()-cpu,
                  child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                  wall_seconds=time.perf_counter()-started,
                  artifact_sha256=hashlib.sha256((out / "fast_artifacts.zip").read_bytes()).hexdigest())
    (out / "fast_execution.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\\n")
    print(json.dumps(report), flush=True)
    if code != 0:
        raise SystemExit(code)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.bundle.read_bytes()
    task = ("BUNDLE_SHA = " + repr(hashlib.sha256(raw).hexdigest()) + "\n"
            + "PAYLOAD = " + repr(base64.b64encode(raw).decode()) + "\n" + TEMPLATE)
    compile(task, "r17_fast_cloud_task.py", "exec")
    with args.output.open("x") as stream:
        stream.write(task)
    print(json.dumps(dict(source=str(args.output), bytes=len(task.encode()),
                          sha256=hashlib.sha256(task.encode()).hexdigest())))


if __name__ == "__main__":
    main()

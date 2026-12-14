"""Submit or reconcile the frozen observation experiment through HeptaRuntime."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

REQUEST = "cell12-visible-observations-b139"
CLI = "/home/qian-qi/.local/bin/hepta-compute"
ARTIFACTS = ("results.json", "measurements.json", "native.json", "choose6.hepta",
             "credit_add.hepta", "observation_now.jsonl.gz", "both_delayed.jsonl.gz", "mixed.jsonl.gz")


def step(command, *arguments):
    result = subprocess.run([CLI, command, "--request-id", REQUEST, *arguments],
                            capture_output=True, text=True, timeout=420)
    if not result.stdout.strip():
        print(json.dumps(dict(command=command, state="UNKNOWN", exitcode=result.returncode)), flush=True)
        return "UNKNOWN"
    response = json.loads(result.stdout)
    job = response.get("result", response.get("error", {}).get("details", {}).get("job", {}))
    visible = {key: job[key] for key in ("request_id", "state", "provider", "provider_request_id",
                                        "updated_at", "outcome") if key in job}
    visible.update(command=command, ok=response.get("ok"), code=response.get("error", {}).get("code"))
    print(json.dumps(visible, sort_keys=True), flush=True)
    if job.get("state") == "COLLECTED":
        directory = Path(job["outputs"]["directory"]) / "artifacts"
        manifest = {name: dict(bytes=(directory / name).stat().st_size,
                               sha256=hashlib.sha256((directory / name).read_bytes()).hexdigest())
                    for name in ARTIFACTS if (directory / name).exists()}
        summary = None
        if (directory / "results.json").exists():
            data = json.loads((directory / "results.json").read_text())
            summary = {key: data[key] for key in ("schema", "sanity", "streams", "points_per_stream",
                                                  "comparisons", "native_boundary_samples", "checks", "sources")}
            summary["mode_totals"] = {name: result["totals"] for name, result in data["modes"].items()}
        print(json.dumps(dict(artifact_directory=str(directory), artifacts=manifest, summary=summary),
                         sort_keys=True), flush=True)
    return job.get("state", "UNKNOWN")


def main():
    if sys.argv[1:] == ["start"]:
        with tempfile.TemporaryDirectory(prefix="cell12-visible-") as temporary:
            source = Path(temporary) / "visible.py"
            source.write_text(sys.stdin.read())
            print(json.dumps(dict(request_id=REQUEST, source_bytes=source.stat().st_size,
                                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())), flush=True)
            arguments = ["--provider", "kaggle", "--accelerator", "cpu", "--timeout", "300",
                         "--source", str(source)]
            for name in ARTIFACTS:
                arguments += ["--artifact", name]
            state = step("plan", *arguments)
            if state != "PLANNED":
                return
            state = step("execute")
    elif sys.argv[1:] == ["inspect"]:
        state = step("inspect")
    else:
        raise SystemExit("start once; inspect the same request thereafter")
    for _ in range(24):
        if state in ("REMOTE_TERMINAL", "RELEASE_PENDING"):
            state = step("collect", "--max-bytes", "67108864")
        if state in ("COLLECTED", "REJECTED", "CLEANED_NOT_EXECUTED", "RECONCILIATION_REQUIRED", "UNKNOWN"):
            return
        time.sleep(12)
        state = step("inspect")


if __name__ == "__main__":
    main()

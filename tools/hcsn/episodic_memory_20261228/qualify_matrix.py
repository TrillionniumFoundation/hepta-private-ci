"""Sequential, fresh-process GPU checks; never retry a failed qualification."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys


def run(parent, prepared, output, device):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    report = {
        "runs": [],
        "status": "running",
        "automatic_retry": False,
        "started_utc": datetime.now(timezone.utc).isoformat(),
    }

    def save():
        (root / "matrix.json").write_text(json.dumps(report, indent=2) + "\n")

    save()
    plan = [("smoke", False)] + [
        (p, cold) for p in ("0.1B", "0.5B", "1B") for cold in (False, True)
    ]
    for preset, cold in plan:
        name = preset + ("_cold" if cold else "")
        command = [
            sys.executable,
            "-m",
            "tools.hcsn.episodic_memory_20261228.qualify_scales",
            "--parent",
            parent,
            "--prepared",
            prepared,
            "--preset",
            preset,
            "--output",
            str(root / name),
            "--device",
            device,
        ]
        if cold:
            command += ["--cold-reference", str(root / preset)]
        row = {"preset": preset, "cold": cold, "command": command, "state": "pending"}
        report["runs"].append(row)
        save()
        try:
            with (
                (root / (name + ".stdout")).open("wb") as out,
                (root / (name + ".stderr")).open("wb") as err,
            ):
                result = subprocess.run(
                    command, stdout=out, stderr=err, timeout=1200, check=False
                )
            row["exit_code"] = result.returncode
            evidence = json.loads((root / name / "report.json").read_text())
            row["status"] = evidence["status"]
            row["state"] = "completed"
            ok = result.returncode == 0 and evidence["status"] == "passed"
        except BaseException as exc:
            row.update(
                state="failed", error={"type": type(exc).__name__, "message": str(exc)}
            )
            ok = False
        save()
        print(json.dumps({"run": name, "ok": ok}), flush=True)
        if not ok:
            report["status"] = "failed"
            break
    else:
        report["status"] = "passed"
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    save()
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--prepared", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args()
    raise SystemExit(run(args.parent, args.prepared, args.output, args.device))

"""Reserve a new result directory before invoking the frozen qualification."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        parser.error("source commit must be a full published SHA")
    output = args.output_dir.expanduser().absolute()
    try:
        output.mkdir(parents=True, exist_ok=False)
    except OSError as error:
        print(
            json.dumps(
                {
                    "state": "output_reservation_rejected",
                    "output_dir": str(output),
                    "error_type": type(error).__name__,
                    "error": str(error),
                    "qualifier_started": False,
                }
            ),
            file=sys.stderr,
        )
        return 2

    qualifier = HERE / "qualify.py"
    command = [
        sys.executable,
        "-B",
        str(qualifier),
        "--source-commit",
        args.source_commit,
        "--output",
        str(output / "summary.json"),
    ]
    receipt = {
        "schema": "hepta.hcsn.cusp-vjp.fresh-launch.v1",
        "source_commit": args.source_commit,
        "started_utc": datetime.now(UTC).isoformat(),
        "command": command,
        "output_dir": str(output),
        "qualifier_launch_attempted": False,
        "qualifier_exit_code": None,
        "state": "output_reserved",
    }
    write_json(output / "launcher_started.json", receipt)
    exit_code = 2
    try:
        frozen = json.loads((HERE / "frozen_sources.json").read_text())
        expected = frozen["source_sha256"]["renewal_cusp_vjp/qualify.py"]
        actual = hashlib.sha256(qualifier.read_bytes()).hexdigest()
        receipt["qualifier_sha256_before"] = actual
        receipt["qualifier_sha256_expected"] = expected
        receipt["launcher_sha256"] = hashlib.sha256(
            Path(__file__).read_bytes()
        ).hexdigest()
        if actual != expected:
            raise RuntimeError("frozen qualification source hash mismatch")
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
            env[key] = "1"
        with (output / "qualification.log").open("x", encoding="utf-8") as log:
            receipt["qualifier_launch_attempted"] = True
            completed = subprocess.run(
                command,
                cwd=HERE,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        receipt["qualifier_exit_code"] = completed.returncode
        receipt["state"] = "qualifier_exited"
        exit_code = (
            completed.returncode
            if completed.returncode >= 0
            else 128 - completed.returncode
        )
    except KeyboardInterrupt:
        receipt["state"] = "launcher_interrupted"
        receipt["error"] = {"type": "KeyboardInterrupt"}
        exit_code = 130
    except Exception as error:  # noqa: BLE001 - retain any launcher failure in its receipt
        receipt["state"] = "launcher_error"
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
    finally:
        receipt["finished_utc"] = datetime.now(UTC).isoformat()
        receipt["launcher_exit_code"] = exit_code
        if qualifier.is_file():
            receipt["qualifier_sha256_after"] = hashlib.sha256(
                qualifier.read_bytes()
            ).hexdigest()
        receipt["artifacts"] = {}
        for name in ("summary.json", "summary.partial.json", "qualification.log"):
            path = output / name
            receipt["artifacts"][name] = (
                {
                    "present": True,
                    "bytes": path.stat().st_size,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
                if path.is_file()
                else {"present": False}
            )
        write_json(output / "launcher_receipt.json", receipt)
    print(json.dumps({"state": receipt["state"], "exit_code": exit_code}))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

"""Restore only original T, or fit both models' common parameters from it."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from estimate import T_BYTES, T_SHA256, fit_original_t

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[1]
REFERENCE = RESEARCH / "cell_system_audit_20261222" / "state_risk_v1"


def identity(path):
    raw = path.read_bytes()
    return {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def source_identities():
    paths = [HERE / name for name in ("estimate.py", "observer.py", "prepare.py", "qualify.py", "run_pair.py", "PROTOCOL.json")]
    paths += [HERE.parent / "bounded_uniform_v1" / "bounded_filter.py"]
    paths += [REFERENCE / name for name in ("uniform_filter_v1/quantized_filter.py", "uniform_mixture_v1/mixture_filter.py",
                                           "belief_kernel.py", "v2/data.py", "original/observations.py")]
    return {str(path.relative_to(RESEARCH)): identity(path) for path in paths}


def restore_t(output, transport_override=None):
    manifest = json.loads((REFERENCE / "v2/BINARY_TRANSPORT.json").read_text())
    selected = [row for row in manifest["files"] if row["path"] == "v2/development/T_data.npz"]
    if len(selected) != 1 or len(selected[0]["parts"]) != 1:
        raise ValueError("one frozen T transport part required")
    item, part = selected[0], selected[0]["parts"][0]
    if part["path"] != "v2/encoded_artifacts/025_000.json":
        raise ValueError("only original T transport may be opened")
    transport = transport_override if transport_override is not None else REFERENCE / part["path"]
    if identity(transport)["sha256"] != part["transport_sha256"]:
        raise ValueError("T transport identity changed")
    record = json.loads(transport.read_text())
    if record["artifact"] != item["path"] or record["index"] != 0:
        raise ValueError("T transport declaration")
    raw = bytes.fromhex(record["hex"])
    if len(raw) != T_BYTES or hashlib.sha256(raw).hexdigest() != T_SHA256:
        raise ValueError("decoded original T identity mismatch")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(raw)
    return {"status": "RESTORED_T_ONLY", "training": identity(output), "transport": identity(transport),
            "scientific_E_reads": 0, "other_data_parts_opened": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    restore = modes.add_parser("restore-t")
    restore.add_argument("--output", type=Path, required=True)
    restore.add_argument("--transport", type=Path, help="optional materialized copy of the same pinned T transport")
    fit = modes.add_parser("fit")
    fit.add_argument("--train", type=Path, required=True)
    fit.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "restore-t":
        report = restore_t(args.output, args.transport)
        args.output.with_suffix(".receipt.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, sort_keys=True))
        return
    args.output.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    report = {"status": "RUNNING", "scientific_E_runs": 0, "development_runs": 0,
              "shared_fit_attempts": 1, "completed_shared_fits": 0,
              "python": sys.version, "numpy": np.__version__}
    try:
        before = source_identities()
        parameters = fit_original_t(args.train)
        target = args.output / "PARAMETERS.json"
        target.write_text(json.dumps(parameters, indent=2, sort_keys=True, allow_nan=False) + "\n")
        if source_identities() != before:
            raise RuntimeError("source changed during fit")
        report.update(status="PASS", completed_shared_fits=1, training=identity(args.train), parameters=identity(target), sources=before)
    except BaseException as error:
        report.update(status="FAIL", error=repr(error))
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - start, cpu_seconds=time.process_time() - cpu)
        (args.output / "FIT.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()

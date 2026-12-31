"""Materialize the three declared HCSN parameter fields without optimization."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import time

from .program import specification, write_model


def build_sweep(root, labels=("0.1B", "0.5B", "1B")):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    models = root / "models"
    models.mkdir(exist_ok=True)
    if models.is_symlink():
        raise ValueError("models directory must not be a symlink")
    report_path = root / "build_report.json"
    if report_path.exists():
        raise ValueError("build report already exists; inspect prior run before continuing")
    required = sum(specification(label)["stored_parameter_count"] * 4 for label in labels)
    if shutil.disk_usage(root).free < required + (1 << 30):
        raise ValueError("insufficient disk space for complete physical parameter arrays")
    for label in labels:
        if (models / label).exists():
            raise ValueError(f"checkpoint already exists: {label}")
    report = dict(schema="hepta.hcsn.materialization-run.v1", models=[],
                  execution_utc=datetime.now(timezone.utc).isoformat(),
                  client_date="2026-12-27", python=platform.python_version(),
                  gradient_steps=0, optimizer_steps=0, training_gpu_used=False,
                  interpretation="materialized declared numerical rules; no semantic pretraining")
    for label in labels:
        directory = models / label
        print(json.dumps(dict(starting=label, expected_parameters=specification(label)[
            "stored_parameter_count"])), flush=True)
        started = time.perf_counter()
        manifest = write_model(directory, label)
        receipt = dict(label=label, path=str(directory),
                       seconds=time.perf_counter() - started,
                       counts=manifest["counts"],
                       manifest_sha256=hashlib.sha256((directory / "manifest.json").read_bytes()).hexdigest())
        report["models"].append(receipt)
        temporary = root / ".build_report.json.new"
        temporary.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
                             encoding="utf-8")
        temporary.replace(report_path)
        print(json.dumps(dict(built=label, **receipt)), flush=True)
    return report


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    report = build_sweep(args.root)
    print(json.dumps(dict(complete=True, checkpoints=len(report["models"]))), flush=True)


if __name__ == "__main__":
    main()

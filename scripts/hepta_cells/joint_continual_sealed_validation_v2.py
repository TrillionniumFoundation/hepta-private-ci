"""Fresh-process checks of an existing real development cold replay; never fit."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(root):
    return {str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file()}


def run(source, original, replay, output):
    output.mkdir(parents=True, exist_ok=False)
    before = snapshot(original)
    old = json.loads((original / "RESULT.json").read_text())
    new = json.loads((replay / "RESULT.json").read_text())
    if (
        old["partition"] != "development"
        or new["fit_performed"] is not False
        or old["seed_aggregates"] != new["seed_aggregates"]
        or old["primary_mean_delta"] != new["primary_mean_delta"]
    ):
        raise ValueError("existing real cold replay differs from development fit")
    scripts = Path(__file__).parent
    driver = scripts / "joint_continual_sealed_v2.py"
    verifier = scripts / "joint_continual_verify_v2.py"
    records = []

    def call(name, path, arguments, wanted):
        result = subprocess.run(
            [sys.executable, "-B", str(path), *arguments],
            capture_output=True,
            text=True,
            timeout=90,
        )
        (output / (name + ".stdout")).write_text(result.stdout)
        (output / (name + ".stderr")).write_text(result.stderr)
        if (result.returncode == 0) != (wanted is None) or (
            wanted is not None and wanted not in result.stderr
        ):
            raise ValueError("unexpected fresh-process outcome: " + name)
        records.append(
            dict(name=name, returncode=result.returncode, expected_error=wanted)
        )

    call(
        "positive-cold-verifier",
        verifier,
        [
            "--source",
            str(source),
            "--run",
            str(replay),
            "--output",
            str(output / "REPLAY_VERIFIED.json"),
        ],
        None,
    )
    seal = original / "SEALED_MODELS.json"
    common = [
        "confirm",
        "--source",
        str(source),
        "--fit-shards",
        str(original),
        str(original),
        "--global-seal",
        str(seal),
    ]
    wrong_out, duplicate_out = output / "wrong-seal-output", output / "duplicate-output"
    call(
        "wrong-global-sha",
        driver,
        [*common, "--seal-sha256", "0" * 64, "--output", str(wrong_out)],
        "external global seal SHA differs",
    )
    call(
        "duplicate-fit-shards",
        driver,
        [*common, "--seal-sha256", sha(seal), "--output", str(duplicate_out)],
        "exactly two distinct fixed fit shards required",
    )
    broken = output / "changed-development-input"
    # Other artifacts stay read-only. Detach the sole changed file before writing.
    shutil.copytree(original, broken, copy_function=os.link)
    model = broken / "2026121931-1/models/initial-pred.npz"
    model.unlink()
    shutil.copyfile(original / "2026121931-1/models/initial-pred.npz", model)
    with model.open("ab") as stream:
        stream.write(b"deliberate-validation-change")
    changed_out = output / "changed-model-output"
    call(
        "changed-original-checkpoint",
        driver,
        [
            "replay-development",
            "--source",
            str(source),
            "--development-run",
            str(broken),
            "--output",
            str(changed_out),
        ],
        "fit artifact differs",
    )
    if (
        any(path.exists() for path in (wrong_out, duplicate_out, changed_out))
        or snapshot(original) != before
    ):
        raise ValueError("rejected input generated output or original evidence changed")
    result = dict(
        status="PASS",
        fresh_processes=records,
        original_input_sha256=before,
        driver_sha256=sha(driver),
        validation_sha256=sha(Path(__file__)),
        original_result_sha256=sha(original / "RESULT.json"),
        replay_result_sha256=sha(replay / "RESULT.json"),
        fit_performed=False,
        new_confirmation_seeds_run=False,
        limits="Real development restoration/scoring and rejection of wrong seal, duplicate shard inputs, and a changed checkpoint. Does not execute either 12-case confirmation fitting shard or validate a successful complete 24-case confirmation run.",
    )
    (output / "RESULT.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n"
    )
    return {k: v for k, v in result.items() if k != "original_input_sha256"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "original", "replay", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                args.source.resolve(),
                args.original.resolve(),
                args.replay.resolve(),
                args.output.resolve(),
            )
        )
    )


if __name__ == "__main__":
    main()

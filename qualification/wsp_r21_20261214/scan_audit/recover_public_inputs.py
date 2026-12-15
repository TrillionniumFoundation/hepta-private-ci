"""Restore WeightCode inputs and replay its edit without the frozen F reader.

No new edit is discovered here. Only the hash-locked published program may use
the upstream UnisolatedRunner, as explicitly supported by WeightCode examples.
The training/C-selection archives are separate inputs to the frozen F reader.
Raw public test text is restored, and the published program makes unlabeled
grammar forwards that may overlap public F command inputs. No final-comparison
metrics are computed here; this is not a new independent held-out experiment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

COMMIT = "297c24db4b63c09a78d3552ac5f90865eaf95c9a"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--action", choices=("fetch", "replay"), required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not sys.flags.optimize, "Upstream assertions require normal Python")
    source, root = args.source.resolve(), args.root.resolve()
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source,
                                   text=True).strip() == COMMIT, "Source commit changed")
    require(subprocess.run(["git", "diff", "--quiet", "HEAD", "--"],
                           cwd=source, check=False).returncode == 0,
            "Tracked source differs from the frozen commit")
    require(not args.receipt.exists(), "Receipt already exists")
    require(os.environ.get("HF_ENDPOINT", "https://huggingface.co").rstrip("/")
            == "https://huggingface.co", "Only the pinned official origin is used")
    os.environ.update(OPENBLAS_NUM_THREADS="2", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    sys.path.insert(0, str(source))
    from weightcode.examples.fetch import hf_files, checked_files, file_sha256
    from weightcode.examples.scan import (INSTANCE_ID, SESSION_PREFIXES, SESSION_ID,
                                         PROGRAM_SHA256, CHILD_SHA256, SCAN_RAW_URL)
    from weightcode.data import scan as scan_data

    began = time.monotonic()
    downloads = root / "downloads"
    files = hf_files([f"weights/instances/{INSTANCE_ID}/", *SESSION_PREFIXES],
                     downloads / "hf")
    rows = {"hf/" + name: {"sha256": file_sha256(path), "bytes": path.stat().st_size}
            for name, path in files.items()}
    raw = checked_files({path: SCAN_RAW_URL.format(commit=scan_data.SCAN_COMMIT, path=path)
                         for path in scan_data.RAW_SHA256}, scan_data.RAW_SHA256,
                        downloads / "scan")
    rows.update({"scan/" + name: {"sha256": file_sha256(path), "bytes": path.stat().st_size}
                 for name, path in raw.items()})
    result = {"schema": "hepta.wsp.r21.public-input-recovery.v1", "action": args.action,
              "source_commit": COMMIT, "files": rows, "frozen_F_reader_invoked": False,
              "final_comparison_metrics_computed": False,
              "published_program_uses_unlabeled_grammar_forwards": args.action == "replay",
              "program_grammar_may_overlap_public_F_command_inputs": True,
              "new_LLM_discovery": False, "optimizer_run": False}
    if args.action == "replay":
        from weightcode.baselines.instance_io import load_instance
        from weightcode.examples.replay import replay_session, recorded_experience_sha256
        from weightcode.harness.seqskill import scan_experience
        from weightcode.sandbox.program import UnisolatedRunner
        instance = load_instance(downloads / "hf/weights/instances" / INSTANCE_ID)
        session = downloads / "hf/records/sessions" / SESSION_ID
        experience = scan_experience(instance)
        require(experience[1]["content_sha256"] == recorded_experience_sha256(session),
                "Published experience identity changed")
        runner = UnisolatedRunner(python=Path(sys.executable), memory_bytes=4 * 2**30, threads=2)
        replay = replay_session(instance, session, PROGRAM_SHA256, CHILD_SHA256, runner,
                                root / "runs/r21_public_replay/replay", experience=experience)
        require(replay.exact and replay.n_changed == 257, "Published edit did not reproduce")
        result["replay"] = replay.record
        result["base_params_sha256"] = instance.params_sha256
        result["weights"] = sum(value.size for value in instance.params.values())
    result["seconds_including_cached_input_verification"] = time.monotonic() - began
    result["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    with args.receipt.open("x", encoding="utf-8") as output:
        output.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"complete": True, "receipt": str(args.receipt),
                      "frozen_F_reader_invoked": False,
                      "final_comparison_metrics_computed": False,
                      "replay": result.get("replay")}, sort_keys=True))


if __name__ == "__main__":
    main()

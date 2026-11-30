"""Replay the pinned public WeightCode SCAN experiment with the author harness.

Requires Python >=3.12 and NumPy; this run used Python 3.12.14 / NumPy 2.3.5.
The reviewed published program is allowed to execute without bubblewrap. Its
source SHA, the dataset revision, every downloaded file, the test split, and
the reconstructed child are independently checked by the upstream harness.
"""

import argparse
import contextlib
import json
from pathlib import Path
import subprocess
import sys
import time


REPOSITORY_COMMIT = "297c24db4b63c09a78d3552ac5f90865eaf95c9a"


class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for stream in self.streams:
            stream.write(text)
            stream.flush()
        return len(text)

    def flush(self):
        for stream in self.streams:
            stream.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    actual = subprocess.check_output(
        ["git", "-C", str(args.checkout), "rev-parse", "HEAD"], text=True
    ).strip()
    if actual != REPOSITORY_COMMIT:
        raise RuntimeError(f"Expected {REPOSITORY_COMMIT}, got {actual}")
    if subprocess.check_output(
        ["git", "-C", str(args.checkout), "diff", "--name-only", "HEAD"], text=True
    ).strip():
        raise RuntimeError("Author checkout has modified tracked files")
    sys.path.insert(0, str(args.checkout))
    from weightcode.application.cli import main as author_main

    args.out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    started_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    exit_code = 1
    had_downloads = (args.out / "downloads").exists()
    with (args.out / "reproduction.log").open("w") as log:
        with contextlib.redirect_stdout(Tee(sys.stdout, log)), contextlib.redirect_stderr(Tee(sys.stderr, log)):
            try:
                exit_code = author_main(["--threads", "4", "reproduce", "scan", "--out", str(args.out)])
            except SystemExit as exc:
                exit_code = int(exc.code or 0)
            finally:
                timing = {
                    "repository_commit": actual,
                    "start_utc": started_utc,
                    "end_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "elapsed_seconds": time.perf_counter() - started,
                    "download_directory_existed_at_start": had_downloads,
                    "exit_code": exit_code,
                    "author_code_unchanged": True,
                    "new_llm_synthesis": False,
                    "base_training_reproduced": False,
                    "bp_comparison_reproduced": False,
                }
                (args.out / "reproduction_timing.json").write_text(json.dumps(timing, indent=2) + "\n")
                print(json.dumps(timing, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

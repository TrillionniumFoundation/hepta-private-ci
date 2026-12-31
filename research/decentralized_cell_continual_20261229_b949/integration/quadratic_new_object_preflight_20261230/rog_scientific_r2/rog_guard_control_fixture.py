"""Zero-model parent/child/grandchild fixture for the actual session guard."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("normal", "deadline"), required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--role", choices=("root", "child", "grandchild"), required=True)
    args = parser.parse_args()
    if args.case == "deadline":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    fields = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()
    identity = {"pid": os.getpid(), "ppid": os.getppid(), "pgrp": os.getpgrp(),
                "session": os.getsid(0), "start_ticks": int(fields[19]),
                "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                "role": args.role, "case": args.case, "model_calls": 0}
    with (args.directory / (args.role + ".json")).open("x") as stream:
        json.dump(identity, stream, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    child = None
    if args.role != "grandchild":
        following = "child" if args.role == "root" else "grandchild"
        child = subprocess.Popen([sys.executable, "-I", "-B", str(Path(__file__).resolve()),
            "--case", args.case, "--directory", str(args.directory), "--role", following])
    if args.case == "deadline":
        time.sleep(3600)
    elif child is not None:
        if child.wait(timeout=2) != 0:
            return 2
    else:
        time.sleep(0.2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

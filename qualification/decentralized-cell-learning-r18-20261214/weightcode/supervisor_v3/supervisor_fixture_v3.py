"""Bounded, non-model descendant fixtures for the four supervisor controls."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def status():
    fields = {}
    for line in Path("/proc/thread-self/status").read_text().splitlines():
        key, sep, value = line.partition(":")
        if sep and key in ("Pid", "PPid", "NSpid"):
            fields[key] = value.strip()
    return fields


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("role", choices=("descendant", "timeout", "leak"))
    parser.add_argument("--marker", required=True, type=Path)
    parser.add_argument("--command-pid", type=int)
    parser.add_argument("--command-pgid", type=int)
    args = parser.parse_args()
    if args.role == "descendant":
        fields = status()
        raw_stat = Path("/proc/thread-self/stat").read_text()
        marker = dict(pid=os.getpid(), parent_pid=os.getppid(), pgid=os.getpgrp(), sid=os.getsid(0),
            command_pid=args.command_pid, command_pgid=args.command_pgid,
            proc_visible_pid=int(fields["Pid"]), proc_visible_parent_pid=int(fields["PPid"]),
            nspid=[int(x) for x in fields["NSpid"].split()],
            proc_start_ticks=int(raw_stat.rsplit(")",1)[1].split()[19]),
            bounded_self_exit_seconds=8)
        temporary = args.marker.with_name(args.marker.name+".tmp")
        with temporary.open("x") as stream:
            json.dump(marker, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, args.marker)
        temporary.unlink()
        time.sleep(8)
        return 0
    child = subprocess.Popen([sys.executable, "-B", __file__, "descendant",
        "--marker", str(args.marker), "--command-pid", str(os.getpid()),
        "--command-pgid", str(os.getpgrp())], start_new_session=True)
    deadline = time.monotonic()+1.5
    while not args.marker.exists():
        if time.monotonic() >= deadline:
            return 4
        time.sleep(0.01)
    marker = json.loads(args.marker.read_text())
    if marker["pid"] != child.pid or marker["pgid"] == os.getpgrp():
        return 5
    if args.role == "timeout":
        time.sleep(8)
    return 0


if __name__ == "__main__":
    sys.exit(main())

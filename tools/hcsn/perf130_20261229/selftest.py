"""Offline checks for replay, deadlines, descriptors, isolated roots and the relay plan."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from component import build, emit, migrations
from history import HELPER, PINS, PREFIX, check, raw
from prepare130 import helper, sha, stage, write
from transport130 import exchange, receive, unpack


def test(root):
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    refused = []

    def rejects(name, function):
        try:
            function()
        except (ValueError, OSError, KeyError):
            refused.append(name)
        else:
            raise AssertionError(name)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name in PINS["sha256"]:
            raw(root, name)
        staged = work / "staged"
        patched = stage(root, staged)
        check((staged / HELPER).read_bytes() == helper(root), "overlay")
        rejects("overwrite", lambda: stage(root, staged))
        rejects("source drift", lambda: helper(source=raw(root, HELPER) + b" "))
        package = staged / "package"
        # Import the exact installed protocol in a new interpreter without site-packages.
        subprocess.run([sys.executable, "-BS", "-c",
                        "import peer130,review130,controller130,relay130"],
                       cwd=package, check=True)
        sys.path.insert(0, str(package))
        from controller130 import ORDER, sequence
        from relay130 import route
        from review130 import inspect_transport, summarize, STAGES
        args = dict(routes={"AC": ["a", "/a"], "B": ["b", "/b"]},
                    program="codex_hepta_agentd-0000000000000000", label="TestA",
                    ix=8, images=True, package="Bench130", pin="c"*64)
        for role in ("actor", "scorer"):
            left, right = [route(dict(args, variant=v), role)[-1] for v in (0, 1)]
            check(left.replace(" R ", " T ") == right, "unequal routing")
            check(all(s in left for s in ("CPUQuota=25%", "CPUQuotaPeriodSec=100ms",
                  "MemoryMax=2G", "MemorySwapMax=0", "TasksMax=256", "--cpu-list 1")), "caps")
            if role == "actor":
                check(left.count("trial130Build/signedcheck") == 2
                      and args["program"] in left, "same program")
            else:
                check(args["program"] not in left and "HEPTA_" not in left, "isolation")
        def journal_check():
            return sequence(work, "test-only", "Bench130")
        first = dict(pin="test-only", label="Pair00Try00", ix=6, package="Bench130", variant=0)
        write(work / "0000.intent", first)
        rejects("missing outcome", journal_check)
        result = dict(first, complete=False, failure="connection", status={}, marks=[],
                      streams={"actor": [255]})
        write(work / "0000.result", result)
        check(journal_check() == ([], 1, 1), "pre-start handling")
        (work / "0000.result").write_text(json.dumps(dict(result, startup_ns=1)))
        rejects("retry after start", journal_check)

        rows = [dict(lanes={6: 2, 8: 16}[ix], arm="RT"[v], window_ns=4_000_000_000)
                for ix, v in ORDER]
        check(summarize(rows)["candidate_timing_gate"], "inclusive deadline")
        rows[3]["window_ns"] += 1
        rows[-1]["window_ns"] -= 100
        check(not summarize(rows)["candidate_timing_gate"], "one late")
        rejects("missing pair", lambda: summarize(rows[:-1]))
        rejects("wrong order", lambda: summarize(rows[::-1]))

        m, e, tag = build(migrations(root), work)
        with exchange(lambda fd, nonce: emit(root, work, fd, nonce)) as (spec, report):
            _, fd, nonce, h = spec.split()
            fd = int(fd)
            nonce = bytes.fromhex(nonce)
            data = os.pread(fd, os.fstat(fd).st_size, 0)
            check(receive(fd, nonce, h) == (m, e, tag), "same fresh SQL")
            check(subprocess.check_output([
                sys.executable, "-BS", "-c",
                "from component import read_spec;import sys;print(len(read_spec(sys.argv[1])[0]))",
                spec], cwd=Path(__file__).resolve().parent, text=True).strip() == str(len(m)),
                "separate reader")
            rejects("write sealed", lambda: os.pwrite(fd, b"x", 0))
            rejects("truncate sealed", lambda: os.ftruncate(fd, 1))
            rejects("digest mismatch", lambda: unpack(data, nonce, "e"*64))
            rejects("cross-batch", lambda: unpack(data, bytes(32), h))
            for label, bad in (("size", data[:40] + bytes(8) + data[48:]),
                               ("signature", data[:48] + b"!" + data[49:]),
                               ("zero end", data[:-32] + bytes(32)), ("long", data + b"!"),
                               ("short", data[:-1]), ("version", b"!" + data[1:])):
                rejects(label, lambda: unpack(bad, nonce, sha256(bad).hexdigest()))
            sample = dict(report, wall_ns=5, cpu_before=3, cpu_after=4)
            # Synthetic unit inputs to the helper only. Never written as run records.
            marker = f"REG130_RECEIVED {nonce.hex()} {h}"
            log = [f"ACCOUNT {k} 0 0 0 0" for k in STAGES] + ["1 passed; 0 failed"]
            def lines(marks):
                return ["\n".join(log[:1] + marks + log[1:]).encode()]
            check(inspect_transport("T", sample, lines([marker]), 1, 10, 20) == (1, 5), "T")
            check(inspect_transport("R", None, lines([]), 1, 10, 20) == (0, 0), "R")
            rejects("R with template", lambda: inspect_transport("R", sample, lines([]), 1, 10, 20))
            for name, bad in (("missing confirmation", []), ("duplicate", [marker, marker]),
                              ("mismatched ID", [marker + "!"])):
                rejects(name, lambda: inspect_transport("T", sample, lines(bad), 1, 10, 20))
            rejects("outside window", lambda: inspect_transport(
                "T", dict(sample, cpu_after=11), lines([marker]), 1, 10, 20))
            rejects("bad split", lambda: inspect_transport("T", sample, lines([marker]), 1, 1, 20))
        rejects("descriptor closed", lambda: os.fstat(fd))
        free = os.memfd_create("negative", os.MFD_ALLOW_SEALING)
        try:
            rejects("unsealed", lambda: receive(free, nonce, h))
        finally:
            os.close(free)
        return dict(checked_source_files=len(PINS["sha256"]), helper_sha256=patched,
                    checked_routes=["actor", "scorer"], refused=refused, rejected=len(refused),
                    exact_deadline_inclusive=True, one_ns_late_rejected=True, active_agentd_runs=0)


if __name__ == "__main__":
    print(json.dumps(test(Path(sys.argv[1]).resolve()), indent=2, sort_keys=True))

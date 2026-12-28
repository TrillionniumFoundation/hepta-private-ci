"""Exercise marker-scoped directory failures before running ignored runtime tests."""
import argparse
import errno
import json
import os
from pathlib import Path
import tempfile


def probe():
    checks = []
    with tempfile.TemporaryDirectory(prefix="runtime-fsync-probe-", dir=os.environ["TMPDIR"]) as raw:
        directory = Path(raw)
        marker = directory / ".hepta-cell-split-fsync-fault"
        journal = directory / "cell-split.journal"
        observed = directory / ".hepta-cell-split-fsync-observed"
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)

        def sync(name, expect_eio):
            try:
                os.fsync(descriptor)
                actual = None
            except OSError as error:
                actual = error.errno
            expected = errno.EIO if expect_eio else None
            if actual != expected:
                raise ValueError(f"{name}: expected errno {expected}, received {actual}")
            checks.append({"name": name, "passed": True, "errno": actual})

        try:
            sync("unmarked directory uses kernel fsync", False)
            marker.write_text("prepared")
            sync("phase marker without journal does not inject", False)
            journal.write_text('{"phase":"empty"}')
            sync("different journal phase does not inject", False)
            journal.write_text('{"phase":"prepared"}')
            sync("matching directory phase returns EIO", True)
            regular = os.open(journal, os.O_RDONLY)
            try:
                os.fsync(regular)
            finally:
                os.close(regular)
            checks.append({"name": "regular file fsync succeeds with armed directory marker",
                           "passed": True})
            marker.unlink()
            sync("removing marker restores kernel fsync", False)
            journal.unlink()
            marker.write_text("any")
            sync("ancestor marker returns EIO without journal", True)
            marker.unlink()
            sync("clearing ancestor marker restores kernel fsync", False)
            if observed.read_text().splitlines() != ["directory fsync returned EIO"] * 2:
                raise ValueError("directory failure observations differ from the two selected calls")
            checks.append({"name": "exactly the two selected directory calls were recorded",
                           "passed": True})
        finally:
            os.close(descriptor)
    return {"status": "passed", "checks": checks, "skipped": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = probe()
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))

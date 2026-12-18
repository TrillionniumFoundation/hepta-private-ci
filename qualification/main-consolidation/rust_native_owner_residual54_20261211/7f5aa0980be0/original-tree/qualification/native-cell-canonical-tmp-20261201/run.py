"""Run unchanged subject 343 under an explicit private canonical TMPDIR."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import time
import traceback

from short_tmp import OwnedTempRoot

SOURCE = "343cbf11238db2a320bbbe7f34df92bd3614bf98"


def save(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def retain_diagnostics(temporary, output):
    records = {}
    total = 0
    for path in sorted(temporary.rglob("*.log")):
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() \
                or path.resolve(strict=True) != path:
            continue
        relative = path.relative_to(temporary)
        limit = min(1024 * 1024, 16 * 1024 * 1024 - total)
        if limit <= 0:
            records[str(relative)] = dict(omitted="total diagnostic byte limit")
            continue
        with path.open("rb") as stream:
            stream.seek(max(0, info.st_size - limit))
            raw = stream.read(limit)
        destination = output / "temporary_logs" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        total += len(raw)
        after = path.stat()
        records[str(relative)] = dict(original_bytes=info.st_size, retained_bytes=len(raw),
            tail_only=info.st_size > len(raw), changed_during_read=info.st_size != after.st_size
            or info.st_mtime_ns != after.st_mtime_ns, sha256=hashlib.sha256(raw).hexdigest())
    return records


def run(args):
    subject = args.repo.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    observed = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=subject, text=True).strip()
    if observed != SOURCE or subprocess.check_output(["git", "status", "--porcelain"], cwd=subject):
        raise ValueError("subject must be clean exact 343 source")
    wrapper_repo = Path(__file__).resolve().parents[2]
    wrapper_source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=wrapper_repo, text=True).strip()
    if wrapper_source != os.environ.get("EXPECTED_RUNNER_SOURCE"):
        raise ValueError("qualification wrapper source differs")
    original = subject / "qualification/native-cell-integration-20261201/run_ci.py"
    owner = OwnedTempRoot()
    record = dict(subject=observed, wrapper_source=wrapper_source,
        temporary_root=owner.created, parent=owner.parent,
        original_runner_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
        environment_keys=["TMPDIR", "TMP", "TEMP"], test_threads=2, retries=0,
        test_deadlines="unchanged original nextest configuration",
        scope="valid test-environment prerequisite; no production path-rule change")
    save(output / "TEMP_SETUP.json", record)
    old_argv = sys.argv
    old_expected = os.environ.get("EXPECTED_SOURCE")
    started = time.perf_counter()
    errors = []
    primary = None
    try:
        with owner:
            try:
                os.environ["EXPECTED_SOURCE"] = SOURCE
                sys.argv = [str(original), "--output", str(output / "original")]
                # Same process: the original runner retains its SIGTERM handling,
                # process-group ownership, deadlines and finally preservation.
                runpy.run_path(str(original), run_name="__main__")
            finally:
                primary = sys.exc_info()
                try:
                    record["diagnostics"] = retain_diagnostics(owner.path, output)
                except Exception as error:
                    errors.append(dict(stage="diagnostics", error=repr(error)))
    except BaseException:
        if not primary or primary[0] is None:
            primary = sys.exc_info()
        raise
    finally:
        sys.argv = old_argv
        if old_expected is None:
            os.environ.pop("EXPECTED_SOURCE", None)
        else:
            os.environ["EXPECTED_SOURCE"] = old_expected
        record.update(cleaned=owner.cleaned, root_exists=owner.path.exists(),
            cleanup_error=owner.cleanup_error,
            elapsed_seconds=time.perf_counter()-started, preservation_errors=errors,
            original_exception=None if not primary or primary[0] is None else
            dict(type=primary[0].__name__, message=str(primary[1]),
                 traceback="".join(traceback.format_exception(*primary))))
        save(output / "TEMP_RESULT.json", record)
        save(output / "WRAPPER_SOURCE.json", {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in Path(__file__).parent.glob("*.py")})
        source_copy = output / "WRAPPER_SOURCE"
        source_copy.mkdir()
        for path in Path(__file__).parent.glob("*.py"):
            (source_copy / path.name).write_bytes(path.read_bytes())
        if errors and (not primary or primary[0] is None):
            raise RuntimeError("diagnostic preservation failed: " + repr(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())

"""Default verify/plan; --run performs the one frozen finite qualification."""
import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import time
import traceback
from inputs import HERE, WORKSPACE, inventory, safe_file, sha, verify, write_json

STAGES = [("allocate", 71), ("lost-reply", 72), ("recover", 0), ("interrupt", 79),
          ("unknown", 0), ("concurrent-a", 0), ("concurrent-b", 0), ("final", 0), ("lost-history", 0)]


def cpu():
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    return dict(user_seconds=used.ru_utime, system_seconds=used.ru_stime)


def difference(after, before):
    return {k: after[k] - before[k] for k in before}


def launch(root, phase, expected):
    argv = [sys.executable, "-B", str(HERE / "qualification_phases.py"), phase, str(root)]
    stdout = (root / ("process-" + phase + ".stdout")).open("xb")
    stderr = (root / ("process-" + phase + ".stderr")).open("xb")
    started = time.time_ns()
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    process = subprocess.Popen(argv, cwd=str(HERE), env=environment, stdin=subprocess.DEVNULL,
                               stdout=stdout, stderr=stderr, shell=False)
    record = dict(phase=phase, argv=argv, pid=process.pid,
                  expected_returncode=expected, start_wall_ns=started)
    write_json(root / ("process-" + phase + ".STARTED.json"), record)
    return process, stdout, stderr, record, root


def collect(handle):
    process, stdout, stderr, record, root = handle
    timed_out = False
    try:
        code = process.wait(timeout=180)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        code = process.wait()
    stdout.close()
    stderr.close()
    record.update(returncode=code, timed_out=timed_out, end_wall_ns=time.time_ns())
    write_json(root / ("process-" + record["phase"] + ".RESULT.json"), record)
    return record


def preserve_inputs(root, frozen, expected_sha):
    copied = []
    for entry in frozen["files"]:
        source = safe_file(WORKSPACE, entry["path"])
        destination = root / "inputs/workspace" / entry["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        raw = source.read_bytes()
        assert len(raw) == entry["bytes"] and sha(raw) == entry["sha256"]
        with destination.open("xb") as f:
            f.write(raw)
        copied.append(entry)
    raw = (HERE / "SOURCE_FREEZE.json").read_bytes()
    assert sha(raw) == expected_sha
    with (root / "inputs/SOURCE_FREEZE.json").open("xb") as f:
        f.write(raw)
    return len(copied)


def artifacts(root, status):
    entries = inventory(root)
    manifest = dict(schema="hepta.adaptive-promotion.functional-evidence.v1", status=status, files=entries)
    write_json(root / "MANIFEST.json", manifest)
    archived = entries + [dict(path="MANIFEST.json", bytes=(root / "MANIFEST.json").stat().st_size,
                              sha256=sha((root / "MANIFEST.json").read_bytes()))]
    archive = root / "EVIDENCE.tar.xz"
    with archive.open("xb") as output:
        with tarfile.open(fileobj=output, mode="w:xz") as tar:
            for item in archived:
                tar.add(root / item["path"], arcname=item["path"], recursive=False)
    expected = {x["path"]: x for x in archived}
    checked = []
    with tarfile.open(archive, "r:xz") as tar:
        for member in tar:
            assert member.isfile() and member.name in expected and member.name not in checked
            raw = tar.extractfile(member).read()
            item = expected[member.name]
            assert len(raw) == item["bytes"] and sha(raw) == item["sha256"]
            checked.append(member.name)
    assert set(checked) == set(expected)
    archive_hash = sha(archive.read_bytes())
    verification = dict(status="PASS_BYTE_MANIFEST_ARCHIVE_READBACK", files=len(checked),
                        archive_bytes=archive.stat().st_size, archive_sha256=archive_hash,
                        scorer_calls=0, native_calls=0, extraction_performed=False)
    write_json(root / "ARCHIVE_VERIFICATION.json", verification)
    blobs = []
    if archive.stat().st_size <= 480 * 1024:
        blobs.append("EVIDENCE.tar.xz")
    else:
        with archive.open("rb") as source:
            part = 0
            while raw := source.read(384 * 1024):
                name = f"EVIDENCE.tar.xz.part-{part:03d}"
                with (root / name).open("xb") as f:
                    f.write(raw)
                blobs.append(name)
                part += 1
        joined = bytearray()
        for name in blobs:
            joined.extend((root / name).read_bytes())
        assert sha(joined) == archive_hash
    names = blobs + ["MANIFEST.json", "ARCHIVE_VERIFICATION.json", "RUN_PLAN.json",
                     "PROCESS_RESULTS.json", "inputs/SOURCE_FREEZE.json"]
    names += [name for name in ("RESULT.json", "FAILURE.json") if (root / name).exists()]
    publication = []
    for name in names:
        raw = (root / name).read_bytes()
        assert len(raw) <= 480 * 1024, "split oversized publication evidence explicitly"
        publication.append(dict(path=name, bytes=len(raw), sha256=sha(raw)))
    write_json(root / "PUBLICATION_MANIFEST.json", dict(status=status, files=publication,
               full_archive_sha256=archive_hash, full_archive_bytes=archive.stat().st_size,
               archive_parts=blobs, no_automatic_push=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    frozen = verify(args.source_freeze_sha)
    root = args.output.absolute()
    if (root.exists() or not root.parent.is_dir() or root.parent.resolve() != root.parent
            or root == WORKSPACE or WORKSPACE in root.parents or root in WORKSPACE.parents):
        raise ValueError("new independent output directory with an existing canonical parent required")
    plan = dict(schema="hepta.adaptive-promotion.functional-run-plan.v1",
        source_freeze_sha256=args.source_freeze_sha, output=str(root), source_files=len(frozen["files"]),
        stages=[dict(phase=p, expected_returncode=c) for p, c in STAGES],
        predeclared_attempts=8, predeclared_complete_batch_n=32,
        expected_scorer_entries=197, expected_scorer_returns=196, expected_unknown_returns=1,
        expected_known_unique_units=223, generated_random_samples=0, fitted_models=0, native_calls=0,
        crash_injection="os._exit after durable allocation; after original owner commit; during fifth arm",
        scope="finite functional research qualification; no production selection/activation",
        automatic_retries=False, cloud_priority_scope="small local owner filesystem fault qualification")
    if not args.run:
        print(json.dumps(dict(plan, mode="VERIFY_AND_PLAN_ONLY", ledger_operations=0), sort_keys=True))
        return 0
    root.mkdir(exist_ok=False)
    write_json(root / "RUN_PLAN.json", plan)
    records, groups = [], []
    status, result_code = "FAIL_OR_UNKNOWN_RETAINED", 1
    try:
        preserve_inputs(root, frozen, args.source_freeze_sha)
        for phase, expected in STAGES[:5]:
            before = cpu()
            row = collect(launch(root, phase, expected))
            row["child_cpu"] = difference(cpu(), before)
            records.append(row)
            assert row["returncode"] == expected and not row["timed_out"], "declared phase outcome mismatch"
        # Start both children before waiting; SQLite serializes the same-key allocation.
        before = cpu()
        handles = [launch(root, phase, expected) for phase, expected in STAGES[5:7]]
        barrier_deadline = time.monotonic() + 30
        while not all((root / ("CONCURRENT_READY_" + label + ".json")).exists() for label in ("a", "b")):
            if time.monotonic() >= barrier_deadline or any(handle[0].poll() is not None for handle in handles):
                break
            time.sleep(0.01)
        ready = all((root / ("CONCURRENT_READY_" + label + ".json")).exists() for label in ("a", "b"))
        if ready:
            write_json(root / "CONCURRENT_GO.json", dict(parent_pid=os.getpid(), wall_ns=time.time_ns()))
        pair = [collect(handle) for handle in handles]
        groups.append(dict(phases=["concurrent-a", "concurrent-b"], aggregate_child_cpu=difference(cpu(), before)))
        records.extend(pair)
        assert ready and all(r["returncode"] == 0 and not r["timed_out"] for r in pair)
        for phase, expected in STAGES[7:]:
            before = cpu()
            row = collect(launch(root, phase, expected))
            row["child_cpu"] = difference(cpu(), before)
            records.append(row)
            assert row["returncode"] == expected and not row["timed_out"]
        write_json(root / "PROCESS_RESULTS.json", dict(processes=records, concurrent_cost_groups=groups))
        verify(args.source_freeze_sha)
        argv = [sys.executable, "-B", str(HERE / "check_evidence.py"), str(root)]
        before = cpu()
        started = time.time_ns()
        with (root / "checker.stdout").open("xb") as stdout, (root / "checker.stderr").open("xb") as stderr:
            checked = subprocess.run(argv, cwd=str(HERE), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
                                     stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, timeout=180, check=False)
        write_json(root / "CHECKER_PROCESS.json", dict(argv=argv, returncode=checked.returncode,
            start_wall_ns=started, end_wall_ns=time.time_ns(), child_cpu=difference(cpu(), before)))
        assert checked.returncode == 0, "read-only evidence checker failed"
        result = json.loads((root / "checker.stdout").read_bytes())
        write_json(root / "RESULT.json", result)
        status, result_code = result["status"], 0
    except BaseException as error:
        write_json(root / "FAILURE.json", dict(status=status, exception=type(error).__name__,
            message=str(error), traceback=traceback.format_exc(), no_retry=True,
            completed_or_observed_phases=len(records), partial_costs_retained=True))
    finally:
        if not (root / "PROCESS_RESULTS.json").exists():
            write_json(root / "PROCESS_RESULTS.json", dict(processes=records, concurrent_cost_groups=groups))
        artifacts(root, status)
    print(json.dumps(dict(status=status, output=str(root), result_code=result_code,
                          publication_manifest_sha256=sha((root / "PUBLICATION_MANIFEST.json").read_bytes()))))
    return result_code


if __name__ == "__main__":
    raise SystemExit(main())

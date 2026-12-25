"""One finite source-provenance qualification; no child process or scientific imports."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

BASE = Path("/home/qian-qi/.cache/ndu-root-law-bias-usps-retest-source-282018167c22-v1/runtime_v1/frozen_v1")
BOOT_SHA = "150412b59506ceeeca42a91163df70faff2ff172a41e1775a4ecc33ada473c87"


def main():
    started, cpu = time.monotonic(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    a = parser.parse_args()
    report = dict(passed=False, first_error=None, provenance_reads=[], source_read_attempts=0, source_reads_complete=0,
                  source_read_reserved_bytes=0, source_read_bytes=0)
    source_before, manifest, made = None, None, False

    def need(ok, name):
        if not ok:
            raise ValueError(name)

    def checkpoint(final=False):
        need(time.monotonic() - started < (110 if final else 90), "qualification_deadline")
        disk = os.statvfs(a.output if made else a.output.parent)
        need(disk.f_bavail * disk.f_frsize >= 268435456, "qualification_free_reserve")

    def read(path, limit):
        checkpoint()
        need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_read_path")
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
             "single_link_bounded_read")
        report["source_read_attempts"] += 1
        need(report["source_read_attempts"] <= 128, "qualification_read_attempt_cap")
        report["source_read_reserved_bytes"] += before.st_size
        need(report["source_read_reserved_bytes"] <= 67108864, "qualification_read_byte_cap")
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
        report["source_read_bytes"] += len(raw)
        after = path.lstat()
        need(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")),
             "complete_stable_read")
        report["source_reads_complete"] += 1
        checkpoint()
        return raw, dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    def snapshot():
        rows = {}
        paths = sorted(a.root.rglob("*"))
        need(len(paths) <= 128, "bounded_source_tree")
        for path in paths:
            need(not path.is_symlink() and (path.is_file() or path.is_dir()), "ordinary_source_tree")
            if path.is_file():
                raw, identity = read(path, 1048576)
                rows[str(path.relative_to(a.root))] = identity
        need(sum(v["bytes"] for v in rows.values()) <= 4194304, "source_byte_cap")
        return rows

    def load(name, path, expected):
        raw, actual = read(path, 1048576)
        need(actual == expected and name not in sys.modules, "frozen_import_bytes:" + name)
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        exec(compile(raw, str(path), "exec"), module.__dict__)
        return module

    def save(path, value):
        data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        need(len(data) <= 1048576, "qualification_metadata_limit")
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1, "fixed_startup_flags")
        need(a.root.resolve(strict=True) == a.root and Path(__file__).resolve(strict=True)
             == a.root / "qualification/run_once.py", "qualification_source_entry")
        need(a.output.is_absolute() and not a.output.exists() and not a.output.is_symlink()
             and a.output.parent.resolve(strict=True) == a.output.parent
             and not a.output.is_relative_to(a.root), "new_owned_qualification_output")
        need(a.cache.is_absolute() and not a.cache.exists() and not a.cache.is_symlink()
             and a.cache.parent.resolve(strict=True) == a.cache.parent
             and sys.pycache_prefix == str(a.cache) and not a.cache.is_relative_to(a.root),
             "new_declared_qualification_cache")
        checkpoint()
        a.output.mkdir()
        made = True
        a.cache.mkdir()
        raw, mid = read(a.root / "SOURCE_MANIFEST.json", 1048576)
        need(mid["sha256"] == a.manifest_sha256, "source_manifest_sha")
        manifest = json.loads(raw)
        need(manifest["schema"] == "hepta.usps.strict-retest.source-manifest.v1", "source_manifest_schema")
        source_before = snapshot()
        need(source_before == manifest["files"] | {"SOURCE_MANIFEST.json": mid}, "complete_current_source")
        boot_raw, boot_id = read(BASE / "execution/bootstrap.py", 1048576)
        need(boot_id["sha256"] == BOOT_SHA, "original_stdlib_bootstrap")
        load("bootstrap", BASE / "execution/bootstrap.py", boot_id)
        api = load("usps_upstream", a.root / "execution/usps_upstream.py", manifest["files"]["execution/usps_upstream.py"])
        fixture = load("usps_provenance_cases", a.root / "qualification/provenance_cases.py",
                       manifest["files"]["qualification/provenance_cases.py"])
        raw, _ = read(a.root / "INPUT_BINDINGS.json", 1048576)
        bindings = json.loads(raw)
        original_reader = api.read_pin

        def observed_reader(pin, limit=1048576):
            checkpoint()
            event = dict(path=pin["path"], pin={k: pin[k] for k in ("bytes", "sha256")}, returned=False)
            report["provenance_reads"].append(event)
            need(len(report["provenance_reads"]) <= 16 and
                 sum(3 * e["pin"]["bytes"] for e in report["provenance_reads"]) <= 4194304,
                 "provenance_full_read_reservation")
            value = original_reader(pin, limit)
            event.update(returned=True, complete_full_reads=3, complete_read_bytes=3 * pin["bytes"])
            checkpoint()
            return value

        api.read_pin = observed_reader
        reports = api.load_reports(bindings)
        report["qualification"] = fixture.run(api, bindings, reports, checkpoint)
        need(report["qualification"]["passed"] is True, "all_provenance_cases_passed")
        need("numpy" not in sys.modules and "torch" not in sys.modules and not any(a.cache.iterdir()),
             "no_scientific_import_or_cache_bytes")
        need(snapshot() == source_before, "source_unchanged_after_qualification")
        report["passed"] = True
    except BaseException:
        report["first_error"] = traceback.format_exc()
    report.update(source_manifest_sha256=a.manifest_sha256, source_files=source_before,
                  raw_USPS_bytes_read=0, NPZ_decodes=0, model_calls=0, LP_solves=0, exp_log_calls=0,
                  wall_before_final_metadata_ns=int((time.monotonic() - started) * 1000000000),
                  cpu_before_final_metadata_ns=time.process_time_ns() - cpu,
                  cost_scope="Source byte reads measured; each successful provenance JSON read performs three full passes; incomplete reads are not represented as zero.")
    if made:
        result_id = save(a.output / "RESULT.json", report)
        save(a.output / "MANIFEST.json", {"RESULT.json": result_id})
        checkpoint(True)
        need(len(list(a.output.iterdir())) == 2 and sum(p.stat().st_size for p in a.output.iterdir()) <= 2097152,
             "complete_qualification_output_budget")
    print(json.dumps(dict(passed=report["passed"], cases=report.get("qualification", {}).get("actual_case_count"),
                          scientific_execution=False)), flush=True)
    if made:
        checkpoint(True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

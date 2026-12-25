"""SOURCE ONLY: 25 fixed native-version contract fixtures; no native imports."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
from types import SimpleNamespace


def require(value, label):
    if not value:
        raise ValueError(label)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "ordinary_frozen_file")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify(source, freeze_sha):
    require(identity(source / "SOURCE_FREEZE.json")["sha256"] == freeze_sha, "source_freeze_sha")
    frozen = json.loads((source / "SOURCE_FREEZE.json").read_bytes())
    require(len(frozen["sources"]) == 20 and
            {p.name for p in source.iterdir()} == set(frozen["sources"]) | {"SOURCE_FREEZE.json"},
            "exact_twenty_sources_and_freeze")
    observed = {name: identity(source / name) for name in frozen["sources"]}
    require(observed == frozen["sources"], "all_source_bytes")
    return observed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    started = time.monotonic()
    result = {"schema": "hepta.omni.r5.native-version-regression.v1", "passed": False,
              "planned_cases": 25, "actual_cases": 0, "actual_accepted": 0,
              "actual_rejected": 0, "torch_imported": False, "native_calls": 0,
              "model_calls": 0, "wheel_downloads": 0}
    original_distribution, module, records = None, None, []
    try:
        require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and
                sys.pycache_prefix and not any(Path(sys.pycache_prefix).iterdir()),
                "isolated_no_site_no_bytecode_fresh_cache")
        before = verify(args.source, args.freeze_sha256)
        require("loaded_closure" not in sys.modules and "torch" not in sys.modules, "fresh_modules")
        sys.path.insert(0, str(args.source.resolve(strict=True)))
        module = importlib.import_module("loaded_closure")
        original_distribution = module.importlib.metadata.distribution

        def record(name, expected, observed, details):
            row = {"name": name, "expected_accepted": expected, "observed_accepted": observed,
                   "details": details}
            with (args.output / "records.jsonl").open("a") as file:
                file.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
                file.flush()
                os.fsync(file.fileno())
            records.append(row)
            require(observed is expected, "fixture_acceptance:" + name)

        versions = [
            ("13.0.88", True), ("13.0.88.0", True), ("13.0.89", True),
            ("13.1", True), ("13.9.99", True),
            ("13", False), ("13.0.87", False), ("12.9.99", False),
            ("14", False), ("14.0.0", False), ("13.0.88rc1", False),
            ("13.0.88+local", False), ("13.0.8٨", False), ("13.00.88", False), ("garbage", False), ("", False)]
        for index, (version, expected) in enumerate(versions):
            observed = module.native_version_allowed("nvidia-nvjitlink", version)
            record("nvjitlink_" + str(index), expected, observed, {"version": version})
        for name, version, expected in [
                ("nvidia-cublas", "13.1.1.3", True), ("nvidia-cublas", "13.1.1.4", False),
                ("cuda-bindings", "13.0.3", True), ("cuda-bindings", "13.0.2", False),
                ("cuda-bindings", "14.0.3", False)]:
            record(name + "_" + version, expected, module.native_version_allowed(name, version),
                   {"version": version})

        class FakeDistribution:
            def __init__(self, name, version):
                self.metadata, self.version = {"Name": name}, version

            def locate_file(self, filename):
                require(filename == "", "metadata_root_only")
                return Path("/declared-fixture-provider")

        for mode in ("accepted", "wrong_range", "missing", "changed_since_snapshot"):
            versions = dict(module.CORE)
            versions.update({"nvidia-nvjitlink": "13.1.0", "cuda-bindings": "13.0.3"})
            if mode == "wrong_range":
                versions["nvidia-nvjitlink"] = "13.0.87"

            def lookup(name):
                if mode == "missing" and name == "nvidia-nvjitlink":
                    raise module.importlib.metadata.PackageNotFoundError(name)
                return FakeDistribution(name, versions[name])

            module.importlib.metadata.distribution = lookup
            fixture = args.output / mode
            fixture.mkdir()
            events, distribution_calls = [], []
            observed, error = False, None
            try:
                plan = module.snapshot_native_versions(fixture, time.monotonic() + 10, events.append)
                checker = module.LoadedClosure.__new__(module.LoadedClosure)
                checker.native_versions = plan
                checker.expected_base, checker.distributions, checker.known = {}, {}, {}
                checker.wheels = SimpleNamespace(cache={})
                checker.emit = events.append
                checker.distribution = lambda dist: distribution_calls.append(dist.version)
                if mode == "changed_since_snapshot":
                    versions["nvidia-nvjitlink"] = "13.1.1"
                checker.preimport_native()
                observed = True
            except ValueError as exc:
                error = str(exc)
            saved = json.loads((fixture / "NATIVE_VERSION_PLAN.json").read_bytes())
            require(saved["schema"] == "hepta.omni.native-version-observation.v1" and
                    saved["files_attested"] is False and len(saved["rows"]) == 18 and
                    set(saved["rows"]) == set(module.CORE) | {"cuda-bindings"},
                    "complete_saved_observation_even_on_rejection")
            require(events[0]["event"] == "native_versions_observed_before_large_downloads",
                    "observation_precedes_consumption")
            if mode == "accepted":
                require(len(distribution_calls) == 18, "each_declared_distribution_consumed_once")
            else:
                require(not distribution_calls, "rejection_precedes_native_wheel_consumption")
                expected_errors = {
                    "wrong_range": "fixed_native_version:nvidia-nvjitlink",
                    "missing": "native_metadata_available:nvidia-nvjitlink",
                    "changed_since_snapshot": "native_version_unchanged_since_observation:nvidia-nvjitlink"}
                require(error == expected_errors[mode], "specific_expected_rejection")
            record("metadata_" + mode, mode == "accepted", observed,
                   {"metadata_rows": len(saved["rows"]), "stub_distribution_calls": len(distribution_calls),
                    "error": error})
        require(len(records) == 25 and sum(x["observed_accepted"] for x in records) == 8,
                "fixed_25_cases_8_accept_17_reject")
        require(verify(args.source, args.freeze_sha256) == before, "source_unchanged")
        require(not any(n == "torch" or n.startswith("torch.") for n in sys.modules), "no_torch_import")
        require(not any(Path(sys.pycache_prefix).iterdir()), "cache_stays_empty")
        result["passed"] = True
    except BaseException as exc:
        result.update({"error_type": type(exc).__name__, "error": str(exc),
                       "traceback": traceback.format_exc()})
    finally:
        if original_distribution is not None:
            module.importlib.metadata.distribution = original_distribution
        result["actual_cases"] = len(records)
        result["actual_accepted"] = sum(x["observed_accepted"] for x in records)
        result["actual_rejected"] = len(records) - result["actual_accepted"]
        result["elapsed_seconds"] = time.monotonic() - started
        with (args.output / "RESULT.json").open("x") as file:
            json.dump(result, file, sort_keys=True, separators=(",", ":"))
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

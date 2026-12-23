"""SOURCE ONLY: 19 finite cases; external H terminal is required for overall pass."""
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

ADAPTER_SHA = "d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091"
SOURCE_FILES = {"qualify_adapter.py", "qualification_cases.py", "PROTOCOL_ZH.md", "RUNTIME_DRAFT.json"}
GROUPS = {"format": [13, 15], "geometry": [3, 5], "corruption": [3, 11]}
CALLS = {"read_pinned": 13, "area_targets": 3, "fixed_corruptions": 4}
FIELDS = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")


def require(condition, name):
    if not bool(condition):
        raise ValueError(name)


def identity(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "ordinary_identity_file:" + str(path))
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    after = path.lstat()
    require(all(getattr(before, k) == getattr(after, k) for k in FIELDS), "identity_file_changed")
    return dict(bytes=after.st_size, sha256=h.hexdigest())


def pinned_json(path, sha):
    raw = path.read_bytes()
    require(len(raw) <= 2 * 1024 * 1024 and hashlib.sha256(raw).hexdigest() == sha, "json_identity")
    require(identity(path) == dict(bytes=len(raw), sha256=sha), "json_after_identity")
    return json.loads(raw)


def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(raw) <= 8 * 1024 * 1024, "json_output_limit")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, "source_spec")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind(args):
    here = Path(__file__).resolve().parent
    manifest_path = here / "CANDIDATE_MANIFEST.json"
    manifest = pinned_json(manifest_path, args.source_manifest_sha256)
    require(manifest["schema"] == "hepta.mnist-adapter.qualification-source.v1"
            and set(manifest["files"]) == SOURCE_FILES, "source_manifest_scope")
    require({p.name for p in here.iterdir()} == SOURCE_FILES | {"CANDIDATE_MANIFEST.json"},
            "closed_source_directory")
    expected = {str(here / n): {k: manifest["files"][n][k] for k in ("bytes", "sha256")}
                for n in sorted(SOURCE_FILES)}
    expected[str(manifest_path)] = identity(manifest_path)
    require(args.adapter.is_absolute() and args.runtime.is_absolute(), "absolute_input_paths")
    expected[str(args.adapter)] = dict(bytes=7780, sha256=ADAPTER_SHA)
    runtime = pinned_json(args.runtime, args.runtime_sha256)
    expected[str(args.runtime)] = identity(args.runtime)
    require(runtime["version"] == [3, 14, 4] and runtime["files"], "measured_runtime_required")
    require(sys.version_info[:3] == (3, 14, 4) and sys.byteorder == "little"
            and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
            and not sys.flags.optimize, "runtime_flags_version")
    executable = str(Path(sys.executable).resolve())
    require(executable == runtime["executable"] and executable in runtime["files"],
            "runtime_executable")
    require(sys.pycache_prefix == str(args.pycache) and args.pycache.is_absolute()
            and not any(args.pycache.iterdir()), "fresh_empty_pycache")
    site = Path(runtime["numpy_site"])
    require(site.is_absolute() and site.is_dir(), "explicit_numpy_site")
    for name, pin in runtime["files"].items():
        require(Path(name).is_absolute() and set(pin) == {"bytes", "sha256"}, "runtime_file_pin")
        require(name not in expected or expected[name] == pin, "conflicting_identity_pin")
        expected[name] = pin
    observed = {p: identity(p) for p in sorted(expected)}
    require(observed == expected, "all_input_identities_before")
    return runtime, expected, observed


def loaded_numpy_files(runtime):
    allowed = set(runtime["files"])
    files = {}
    for name, module in list(sys.modules.items()):
        if name != "numpy" and not name.startswith("numpy."):
            continue
        raw = getattr(module, "__file__", None)
        if raw is None or str(raw).startswith("<"):
            continue
        path = str(Path(raw).resolve())
        require(path in allowed, "loaded_file_not_pinned:" + name + ":" + path)
        files[name] = path
    return files


class Context:
    def __init__(self, output, deadline):
        self.output, self.deadline = output, deadline
        self.calls, self.completed = dict.fromkeys(CALLS, 0), dict.fromkeys(CALLS, 0)
        self.groups = {k: [0, 0] for k in GROUPS}
        self.active, self.last_attempt = None, None
        self.io_failures, self.names = [], set()
        self.stream = (output / "records.jsonl").open("x", encoding="utf-8")

    def tick(self):
        require(time.monotonic() < self.deadline, "internal_110s_deadline")

    def call(self, name, *args):
        self.tick()
        require(name in self.calls, "declared_adapter_function")
        self.calls[name] += 1
        result = getattr(self.adapter, name)(*args)
        self.completed[name] += 1
        self.tick()
        return result

    def record(self, group, name, checks, detail):
        self.tick()
        require(group in self.groups and name not in self.names, "unique_case")
        self.names.add(name)
        checks = {k: bool(v) for k, v in checks.items()}
        self.groups[group][0] += 1
        self.groups[group][1] += len(checks)
        self.last_attempt = dict(group=group, case=name, checks=checks, detail=detail)
        try:
            self.stream.write(json.dumps(self.last_attempt, sort_keys=True,
                                         separators=(",", ":"), allow_nan=False) + "\n")
            self.stream.flush()
            os.fsync(self.stream.fileno())
        except BaseException as error:
            self.io_failures.append(dict(stage="record", type=type(error).__name__, message=str(error)))
            raise
        require(all(checks.values()), "case_check_failed:" + name)

    def close(self):
        try:
            self.stream.flush()
            os.fsync(self.stream.fileno())
            self.stream.close()
        except BaseException as error:
            self.io_failures.append(dict(stage="close", type=type(error).__name__, message=str(error)))
            try:
                self.stream.close()
            except BaseException:
                pass

    def write(self, name, value):
        write_new(self.output / name, value)

    @staticmethod
    def identity(path):
        return identity(path)


def main():
    started = time.monotonic()
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("adapter", "runtime", "output", "pycache"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--runtime-sha256", required=True)
    p.add_argument("--source-manifest-sha256", required=True)
    args = p.parse_args()
    require(args.output.is_absolute() and args.pycache.is_absolute(), "absolute_owned_outputs")
    args.output.mkdir(parents=True, exist_ok=False)
    ctx, adapter, original_pins, expected = None, None, None, None
    result = dict(schema="hepta.mnist-adapter.qualification.v1", passed=False,
                  planned_cases=19, planned_checks=31, planned_calls=CALLS, planned_groups=GROUPS,
                  model_forward_calls=0, training_updates=0, real_mnist_files_read=0,
                  numpy_internal_rng_activity="not measured or asserted absent",
                  source_manifest_sha256=args.source_manifest_sha256, runtime_sha256=args.runtime_sha256)
    try:
        args.pycache.mkdir(parents=True, exist_ok=False)
        runtime, expected, before = bind(args)
        write_new(args.output / "IDENTITIES_BEFORE.json", before)
        sys.path.append(runtime["numpy_site"])
        import numpy as np
        require(np.__version__ == "2.3.5", "numpy_version")
        result["loaded_numpy_before_adapter"] = loaded_numpy_files(runtime)
        adapter = load_source("fixed_mnist_adapter", args.adapter)
        original_pins = dict(adapter.PINS)
        require(adapter.COUNT == 10000 and adapter.SEED == 20261220 and adapter.ID_BASE == 2000000,
                "fixed_adapter_constants")
        cases = load_source("independent_mnist_cases", Path(__file__).with_name("qualification_cases.py"))
        ctx = Context(args.output, started + 110.0)
        ctx.np, ctx.adapter = np, adapter
        images, labels = cases.synthetic(np)
        cases.format_cases(ctx, images, labels)
        target = cases.geometry_cases(ctx, images)
        cases.corruption_cases(ctx, target)
        require(ctx.groups == GROUPS and ctx.calls == CALLS and len(ctx.names) == 19, "exact_plan")
        require(adapter.PINS == original_pins, "official_pins_restored")
        result["loaded_numpy_after_cases"] = loaded_numpy_files(runtime)
        ctx.tick()
        result["passed"] = True
    except BaseException as error:
        result["first_failure"] = dict(case=None if ctx is None else ctx.active,
            type=type(error).__name__, message=str(error), traceback=traceback.format_exc())
        result["passed"] = False
    finally:
        cleanup = []
        if adapter is not None and original_pins is not None:
            try:
                adapter.PINS.clear()
                adapter.PINS.update(original_pins)
                require(adapter.PINS == original_pins, "final_original_pins")
                result["official_pins_restored"] = True
            except BaseException as error:
                cleanup.append(dict(stage="restore_pins", type=type(error).__name__, message=str(error)))
        if ctx is not None:
            ctx.close()
            result.update(actual_groups=ctx.groups, actual_cases=len(ctx.names),
                          actual_checks=sum(x[1] for x in ctx.groups.values()),
                          actual_calls=ctx.calls, completed_calls=ctx.completed,
                          io_failures=ctx.io_failures)
            if not result["passed"]:
                result["last_case_attempt"] = ctx.last_attempt
            rows = 10000 * ctx.completed["fixed_corruptions"]
            result["completed_call_source_loop_counts"] = dict(
                rows=rows, SeedSequence=rows, PCG64=rows, Generator=rows,
                integers_outputs=rows, normal_outputs=64 * rows, uniform_outputs=64 * rows,
                raw_prng_word_count=None, failed_call_partial_rows=None)
            if ctx.io_failures:
                result["passed"] = False
        if expected is not None:
            try:
                after = {path: identity(path) for path in sorted(expected)}
                write_new(args.output / "IDENTITIES_AFTER.json", after)
                require(after == expected, "all_input_identities_after")
                require(not any(args.pycache.iterdir()), "pycache_still_empty")
                result["identities_before_after_equal"] = True
            except BaseException as error:
                cleanup.append(dict(stage="identity_after", type=type(error).__name__, message=str(error)))
        result["cleanup_failures"] = cleanup
        if cleanup:
            result["passed"] = False
        result["elapsed_seconds"] = time.monotonic() - started
    write_new(args.output / "RESULT.json", result)
    files = {str(path.relative_to(args.output)): identity(path)
             for path in sorted(args.output.rglob("*")) if path.is_file()}
    write_new(args.output / "MANIFEST.json", dict(files=files, passed=result["passed"],
              requires_external_actual_exit_zero=True, no_manifest_self_entry=True))
    print(json.dumps(dict(passed=result["passed"], actual_cases=result.get("actual_cases", 0),
                          actual_checks=result.get("actual_checks", 0)), sort_keys=True), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

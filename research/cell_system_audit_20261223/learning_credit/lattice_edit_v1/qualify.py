"""Frozen qualification of the fixed two-parameter Q24 fallback.

Preparation performs no module execution. The reviewed source is run once by
the authorized executor, against the unchanged original native library.
"""

import argparse
from collections import Counter
from dataclasses import asdict, replace
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
LEARNING = HERE.parent
SOURCE_NAMES = ("lattice_edit.py", "cases.py", "qualify.py", "PROTOCOL.json")
HELPER_SHA = "ddcd1fdb2608b8109951de16262d8b1b2f7851dc2dea36ab2ed3ae9e91859be3"
CONTROL_NAMES = ("entry_domains", "cache_constructor_domains", "stencil_budgets",
                 "cache_semantics", "cache_bounds", "binding_rejections",
                 "native_limit_before_descent", "native_limit_after_descent",
                 "identity_guard", "incomplete_prefixes")


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value, *, fresh=False):
    with Path(path).open("x" if fresh else "w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def manifest(base, names):
    return {name: dict(bytes=(base / name).stat().st_size, sha256=sha(base / name))
            for name in names}


def import_checked(name, expected):
    module = importlib.import_module(name)
    check(Path(module.__file__).resolve() == expected.resolve(), "import source mismatch: " + name)
    return module


class Records:
    def __init__(self, output, stream):
        self.output, self.stream = output, stream
        self.sequence = 0
        self.active = None
        self.last_returned = None

    def progress(self):
        write_json(self.output / "PROGRESS.json",
                   dict(records=self.sequence, active=self.active, last_returned=self.last_returned))

    def begin(self, **values):
        self.active, self.last_returned = values, None
        self.progress()

    def returned(self, value):
        self.last_returned = value
        self.progress()

    def add(self, kind, **values):
        self.sequence += 1
        self.stream.write(json.dumps(dict(sequence=self.sequence, kind=kind, **values),
                                     sort_keys=True) + "\n")
        self.stream.flush()
        self.progress()


class Ledger:
    """All phase caps are prepaid; unused allocations are never reallocated."""

    def __init__(self, allocations, records):
        self.caps = {row["name"]: row["native_cap"] for row in allocations}
        check(len(self.caps) == len(allocations) == 32, "unique prepaid phases")
        check(all(type(cap) is int and cap >= 0 for cap in self.caps.values()), "phase cap domain")
        check(sum(self.caps.values()) == 975 <= 1024, "frozen aggregate native allocation")
        self.records, self.kernels, self.done = records, [], {}
        self.phase, self.start_calls = None, 0

    def calls(self):
        return sum(sum(kernel.calls.values()) for kernel in self.kernels)

    def begin(self, name):
        check(self.phase is None and name in self.caps and name not in self.done, "phase lifecycle")
        self.phase, self.start_calls = name, self.calls()
        self.records.begin(phase=name, prepaid_native_cap=self.caps[name],
                           global_native_calls=self.start_calls)

    def before_native(self):
        check(self.phase is not None, "native call outside a prepaid phase")
        check(self.calls() < 975, "aggregate prepaid native budget exhausted")
        check(self.calls() - self.start_calls < self.caps[self.phase],
              "phase prepaid native budget exhausted")

    def finish(self):
        used = self.calls() - self.start_calls
        check(used <= self.caps[self.phase], "phase overspent its prepaid cap")
        self.done[self.phase] = dict(cap=self.caps[self.phase], actual_native_calls=used)
        self.records.add("phase_complete", phase=self.phase, **self.done[self.phase])
        self.phase = None


class NativeLog:
    def __init__(self, stream, kernel_name, ledger):
        self.stream, self.kernel_name, self.ledger = stream, kernel_name, ledger

    def write(self, text):
        row = json.loads(text)
        row.update(kernel=self.kernel_name, ledger_phase=self.ledger.phase)
        self.stream.write(json.dumps(row, sort_keys=True) + "\n")

    def flush(self):
        self.stream.flush()


class MeteredKernel:
    """Qualification-only aggregate accounting; raw Kernel still checks its own cap."""

    def __init__(self, raw, ledger):
        self.raw, self.ledger = raw, ledger

    @property
    def reference(self):
        return self.raw.reference

    @property
    def calls(self):
        return self.raw.calls

    @property
    def call_wall_ns(self):
        return self.raw.call_wall_ns

    def guard_identity(self):
        return self.raw.guard_identity()

    def step(self, phase, label, values):
        self.ledger.before_native()
        return self.raw.step(phase, label, values)


class ReturnedBindingFault:
    """Host failure fixture, never a successful HIA result producer."""

    def __init__(self, real_cache, field):
        self.real_cache, self.field = real_cache, field

    def evaluate(self, episode, theta, group, label):
        value = self.real_cache.evaluate(episode, theta, group, label)
        if "/stencil/" in label:
            value = dict(value)
            value[self.field] = (999, 999) if self.field == "theta" else "fixture-wrong-binding"
        return value


class PrefixFault(RuntimeError):
    pass


class IncompletePrefix:
    """Predeclared host exception before a slot; prior reads remain real cached reads."""

    def __init__(self, real_cache, ordinal):
        self.real_cache, self.ordinal = real_cache, ordinal

    def evaluate(self, episode, theta, group, label):
        if label.endswith("/stencil/" + str(self.ordinal)):
            raise PrefixFault("fixture incomplete prefix before slot " + str(self.ordinal))
        return self.real_cache.evaluate(episode, theta, group, label)


def verify_inputs(args, protocol, output):
    own = manifest(HERE, SOURCE_NAMES)
    write_json(output / "SOURCE_MANIFEST_AT_START.json", own, fresh=True)
    write_json(output / "SOURCE_AT_START.json",
               {name: (HERE / name).read_text() for name in SOURCE_NAMES}, fresh=True)
    check(own["lattice_edit.py"]["sha256"] == HELPER_SHA == protocol["helper_sha256"],
          "fixed helper source changed")
    references = {}
    for row in protocol["reference_files"]:
        path = LEARNING / row["path"]
        data = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        check(len(data) == row["bytes"] and hashlib.sha256(data).hexdigest() == row["sha256"]
              and blob == row["git_blob"], "reference source changed: " + row["path"])
        references[row["path"]] = dict(bytes=len(data), sha256=row["sha256"], git_blob=blob)
    check(len(references) == 10, "ten fixed references")
    actual_reference = json.loads((LEARNING / "finite_edit_v1/KERNEL_REFERENCE.json").read_bytes())
    check(actual_reference == protocol["native_reference"], "native reference equality")
    kernel = kernel_manifest(args, actual_reference)
    compiler = dict(mode="build_receipt_only", actual_executable_checked=False,
                    compiler_sha256=actual_reference["compiler_sha256"],
                    compiler_revision=actual_reference["compiler_revision"])
    if args.compiler is not None:
        compiler.update(mode="actual_executable_and_receipt", actual_executable_checked=True,
                        path=str(args.compiler), bytes=args.compiler.stat().st_size,
                        actual_sha256=sha(args.compiler))
        check(compiler["actual_sha256"] == actual_reference["compiler_sha256"],
              "actual compiler executable changed")
    write_json(output / "REFERENCE_MANIFEST_AT_START.json", references, fresh=True)
    write_json(output / "KERNEL_MANIFEST_AT_START.json", kernel, fresh=True)
    for row in protocol["reference_files"]:
        target = output / "reference_snapshot" / row["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(LEARNING / row["path"], target)
    shutil.copyfile(LEARNING / "finite_edit_v1/PROTOCOL.json",
                    output / "REFERENCE_PROTOCOL_AT_START.json")
    return own, references, kernel, compiler


def kernel_manifest(args, reference):
    source = manifest(args.kernel_source, tuple(reference["source_files"]))
    for name, expected in reference["source_files"].items():
        check(source[name]["sha256"] == expected, "kernel source changed: " + name)
    build = manifest(args.kernel_build, ("BUILD_RESULT.json", reference["library"]))
    check(build["BUILD_RESULT.json"]["sha256"] == reference["build_result_sha256"],
          "original build receipt changed")
    check(build[reference["library"]]["sha256"] == reference["library_sha256"]
          and build[reference["library"]]["bytes"] == 21288, "original library changed")
    receipt = json.loads((args.kernel_build / "BUILD_RESULT.json").read_bytes())
    check(receipt["status"] == "PASS" and receipt["source_files"] == reference["source_files"],
          "original kernel build source binding")
    check(receipt["compiler_sha256"] == reference["compiler_sha256"]
          and receipt["compiler_revision"] == reference["compiler_revision"],
          "original compiler receipt identity")
    return dict(source_files=source, build_files=build)


def load_modules():
    for directory in (HERE, LEARNING / "memoized_edit_v1", LEARNING / "finite_edit_v1"):
        sys.path.insert(0, str(directory))
    return dict(
        native=import_checked("native_client", LEARNING / "finite_edit_v1/native_client.py"),
        finite=import_checked("finite_edit", LEARNING / "finite_edit_v1/finite_edit.py"),
        fraction=import_checked("reference", LEARNING / "finite_edit_v1/reference.py"),
        memo=import_checked("memoized_edit", LEARNING / "memoized_edit_v1/memoized_edit.py"),
        lattice=import_checked("lattice_edit", HERE / "lattice_edit.py"),
        cases=import_checked("cases", HERE / "cases.py"),
    )

"""Bounded hybrid-run evidence, source binding and measured backend construction."""
from dataclasses import asdict, replace
from fractions import Fraction as F
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

from . import native_renewal
from . import state_router as router
from . import state_router_oracle as oracle
from .native_renewal import (NativeRenewal, NativeReturnPrefix, durable_json,
                             exception_record, require)
from .qualify_edit_admission import IntegerReference, plain
from .qualify_state_router import RouterJournal, finish_checked
from .scalable_evidence import MeasuredWorker, encoded, worker_costs
from .state_router_session import HybridSession

PROTOCOL_COMMIT = "062a93a145c9dc7fd1fd40042a7a7f68ecd238b8"
PROTOCOL_PATH = "research/cell_federation/hcsn_state_router/NATIVE_PROTOCOL.json"
PROTOCOL_SHA = "162f78cb842b03b67a8ab35dcebab94cae7e8b868d64443a838914160e8b26a8"
PREFIX_SHA = "43355c46a635dce0973c44000d853f2c19cd19ac0340e17600bb2866aade3963"


class TimedJournal(RouterJournal):
    def __init__(self, output):
        self.append_attempts = self.append_returned = self.append_wall_ns = self.append_cpu_ns = 0
        super().__init__(output)

    def append(self, kind, data):
        self.append_attempts += 1
        began, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            result = super().append(kind, data)
            self.append_returned += 1
            return result
        finally:
            self.append_wall_ns += time.perf_counter_ns()-began
            self.append_cpu_ns += time.process_time_ns()-cpu

    def costs(self):
        return dict(append_attempts=self.append_attempts, append_returned=self.append_returned,
            append_wall_ns=self.append_wall_ns, append_process_cpu_ns=self.append_cpu_ns,
            scope="serialization/write/fsync inside append; overlaps enclosing phase wall times")


def caches():
    return dict(taylor=router.exp_bounds.cache_info()._asdict(),
                alternating=oracle.negative_exponential.cache_info()._asdict())


def source_package(root, commit):
    path = root/"FROZEN_SOURCE.json"
    with path.open("rb") as handle:
        raw = handle.read(128*1024+1)
    require(len(raw) <= 128*1024, "bounded frozen source manifest")
    manifest = json.loads(raw)
    require(manifest["schema"] == "hepta.hcsn.state-router.hybrid-source-package.v1"
            and manifest["source_commit"] == commit and manifest["protocol_commit"] == PROTOCOL_COMMIT,
            "explicit source and preregistration identity")
    require(type(manifest["files"]) is dict and 1 <= len(manifest["files"]) <= 128,
            "bounded source file inventory")
    for name, item in manifest["files"].items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "source path")
        file = root/relative
        status = file.stat(follow_symlinks=False)
        require(stat.S_ISREG(status.st_mode) and status.st_nlink == 1
                and status.st_size == item["bytes"] <= 1024*1024, "source file size or identity")
        require(file.resolve().is_relative_to(root), "source resolved path")
        with file.open("rb") as handle:
            data = handle.read(item["bytes"]+1)
        require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                "frozen source differs: "+name)
    for module in tuple(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if file and str(file).endswith(".py") and Path(file).resolve().is_relative_to(root):
            require(str(Path(file).resolve().relative_to(root)) in manifest["files"],
                    "imported repository source missing from manifest")
    directory = Path(native_renewal.__file__).resolve().parent
    require(hashlib.sha256(Path(native_renewal.__file__).read_bytes()).hexdigest() == PREFIX_SHA,
            "repaired native return prefix source")
    require(hashlib.sha256((root/PROTOCOL_PATH).read_bytes()).hexdigest() == PROTOCOL_SHA,
            "unchanged native preregistration")
    require(hashlib.sha256((directory/"profile.json").read_bytes()).hexdigest() == native_renewal.PROFILE_SHA
            and hashlib.sha256(base64.b64decode((directory/"renewal.so.base64").read_bytes().strip(),
                                                validate=True)).hexdigest() == native_renewal.NATIVE_SHA,
            "pinned existing native artifact")
    require(hashlib.sha256((directory.parent/"upstream/model.py").read_bytes()).hexdigest() ==
            native_renewal.MODEL_SHA, "pinned physical model")
    return dict(manifest=manifest, manifest_sha256=hashlib.sha256(raw).hexdigest())


class SemanticTrace:
    """Full typed semantic entries; raw timing/owner metadata stays in EVENTS/native journals."""
    def __init__(self):
        self.entries = []

    def append(self, kind, data):
        require(len(self.entries) < 2048, "semantic trace entry budget")
        self.entries.append(dict(kind=kind, data=plain(data)))

    def finish(self, output):
        payload = dict(schema="hepta.hcsn.state-router.semantic-trace.v1", entries=self.entries,
            excluded_metadata=("fresh owner label", "host/process/path", "all measured timing intervals"),
            raw_metadata_retained=True)
        path = output/"SEMANTIC.json"
        durable_json(path, payload)
        return dict(path=path.name, entries=len(self.entries), bytes=path.stat().st_size,
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest())


class VersionBook:
    def __init__(self, journal, trace):
        self.journal, self.trace, self.identities = journal, trace, set()

    def version(self, version):
        identity = version.identity
        if identity not in self.identities:
            require(len(self.identities) < 128, "hybrid version evidence bound")
            record = dict(identity=identity, fields=version)
            self.journal.append("version", record)
            self.trace.append("version", record)
            self.identities.add(identity)
        return identity

    def snapshot(self, snapshot, *, raw=True):
        result = dict(transition=snapshot.transition, active=self.version(snapshot.active),
            staged=None if snapshot.staged is None else self.version(snapshot.staged),
            state=snapshot.state, poisoned=snapshot.poisoned)
        if raw:
            result["owner_label"] = snapshot.owner_label
        return result

    def transition(self, transition):
        full = asdict(transition)
        full.update(logical=self.version(transition.logical), executed=self.version(transition.executed))
        self.journal.append("transition_returned", full)
        semantic = dict(full)
        semantic["blocks"] = [dict(cell=b.cell, worker=b.worker, probability_word=b.probability.word,
            mixed_state=b.mixed_state, result=b.result) for b in transition.blocks]
        self.trace.append("transition", semantic)


class UnavailableBeforeFFI:
    def __init__(self, backend):
        self.backend = backend

    @property
    def calls(self):
        return self.backend.calls

    def step(self, *args, **kwargs):
        raise RuntimeError("registered_worker_unavailable_before_FFI")


def open_workers(output, mode, batch, journal, prefixes, workers, *, failure_probe=False):
    require(mode in ("integer_reference", "native"), "explicit hybrid backend mode")
    (output/"workers").mkdir()
    for slot in range(batch):
        if mode == "native":
            directory = output/"workers"/str(slot)
            directory.mkdir()
            prefix = NativeReturnPrefix(directory)
            prefixes.append(prefix)
            backend = NativeRenewal(Path(native_renewal.__file__).resolve().parent, prefix)
        else:
            backend = IntegerReference()
        if failure_probe and slot == 1:
            backend = UnavailableBeforeFFI(backend)
        workers.append(MeasuredWorker(backend, slot, journal,
                                      "failure_probe" if failure_probe else "main"))


def finish_prefixes(prefixes, outcome, expected_per_slot):
    retained = []
    for slot, prefix in enumerate(prefixes):
        result = prefix.finish(outcome)
        require(result["requests"] == result["invocations_observed"] == result["returns_observed"] ==
                expected_per_slot[slot] and result["exceptions_observed"] == 0
                and result["pending_request"] is None and not result["poisoned"],
                "actual per-worker scalar denominator")
        retained.append(dict(slot=slot, directory="workers/"+str(slot), retention=result))
    return retained


def retain_failure(error, output, owner, workers, prefixes, journal, extra):
    failure = dict(schema="hepta.hcsn.state-router.hybrid-failure.v1", passed=False,
        exception=exception_record(error), actual_owner=None if owner is None else owner.snapshot(),
        actual_histories=None if owner is None else owner.histories(),
        workers=[worker.summary() for worker in workers], native_returns=[], retention_errors=[], **extra)
    for slot, prefix in enumerate(prefixes):
        try:
            if not prefix.closed and not prefix.poisoned:
                prefix.finish("failed")
            prefix.release()
        except BaseException as retention_error:
            failure["retention_errors"].append(exception_record(retention_error))
            try:
                prefix.release()
            except BaseException as closing_error:
                failure["retention_errors"].append(exception_record(closing_error))
        failure["native_returns"].append(dict(slot=slot, retention=prefix.snapshot()))
    if journal is not None:
        try:
            if not journal.closed and not journal.failed:
                journal.append("failed", failure)
                finish_checked(journal, "failed")
            else:
                journal.close()
        except BaseException as retention_error:
            failure["retention_errors"].append(exception_record(retention_error))
        failure["events"] = journal.snapshot()
        failure["journal_costs"] = journal.costs()
    durable_json(output/"FAILURE.json", plain(failure))
    return failure


def bias(parameters, amount):
    row = parameters.rows[0]
    return replace(parameters, rows=(replace(row, biases=(amount, F(0))),)+parameters.rows[1:])


def admission_probe(scheduler, journal, trace):
    class NoBackend:
        calls = 0
        def step(self, *args, **kwargs):
            raise AssertionError("admission-only probe must not invoke backend")
    count, unit = (1, F(1, 1024)) if scheduler == "serial" else (2, F(3, 2048))
    owner = HybridSession(tuple(NoBackend() for _ in range(count)), scheduler)
    initial, history = owner.snapshot(), owner.histories()
    first = owner.stage(bias(initial.active.parameters, unit), expected=initial)
    pending = owner.snapshot()
    second = owner.stage(bias(initial.active.parameters, 2*unit), expected=pending)
    record = dict(scheduler=scheduler, unit=unit, initial=initial, history=history,
        first=first, pending=pending, second=second, after=owner.snapshot(),
        same_pending_object=owner.snapshot() is pending, backend_invocations=0)
    journal.append("aggregate_probe", record)
    require(first.accepted and first.nu_pair == F(3, 16)*unit
            and not second.accepted and second.nu_pair == F(3, 8)*unit
            and second.reason == "aggregate_functional_drift"
            and owner.snapshot() is pending and owner.histories() == history,
            "registered active-anchored aggregate probe")
    semantic = dict(scheduler=scheduler, unit=unit, first=first, second=second,
                    pending_parameters=pending.staged.parameters, preserved=True, backend_invocations=0)
    trace.append("aggregate_probe", semantic)
    return semantic

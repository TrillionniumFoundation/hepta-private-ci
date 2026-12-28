"""Bounded factorized evidence for the separately registered scale experiment."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import time

from .native_renewal import exception_record, require, sync_directory
from .qualify_edit_admission import plain
from .scalable_fixed_point import ring_fixed_point


def encoded(value):
    return (json.dumps(plain(value), sort_keys=True, separators=(",", ":"),
                       allow_nan=False)+"\n").encode()


class ScaleJournal:
    MAX_RECORD_BYTES = 512*1024
    MAX_BYTES = 512*1024*1024
    MAX_RECORDS = 32768

    def __init__(self, output):
        self.path = Path(output)/"EVENTS.jsonl"
        self.failed = self.closed = self.complete = False
        self.records = self.bytes = 0
        self.previous = "0"*64
        self.digest = hashlib.sha256()
        self.fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            sync_directory(self.path.parent)
        except BaseException:
            self.failed = True
            self.close()
            raise

    def append(self, kind, data):
        require(not self.failed and not self.closed, "scale journal is failed or closed")
        try:
            line = encoded(dict(sequence=self.records, previous_sha256=self.previous,
                                kind=kind, data=data))
            require(len(line) <= self.MAX_RECORD_BYTES and self.records < self.MAX_RECORDS
                    and self.bytes+len(line) <= self.MAX_BYTES, "scale evidence capacity")
            remaining = memoryview(line)
            while remaining:
                n = os.write(self.fd, remaining)
                require(n > 0, "scale evidence write made no progress")
                remaining = remaining[n:]
            os.fsync(self.fd)
        except BaseException:
            self.failed = True
            raise
        self.records += 1
        self.bytes += len(line)
        self.previous = hashlib.sha256(line).hexdigest()
        self.digest.update(line)

    def snapshot(self):
        return dict(path=self.path.name, durable_records=self.records, durable_bytes=self.bytes,
                    durable_prefix_sha256=self.digest.hexdigest(), last_sha256=self.previous,
                    failed=self.failed, closed=self.closed, complete=self.complete)

    def close(self):
        if self.fd is not None:
            fd, self.fd = self.fd, None
            self.closed = True
            os.close(fd)

    def finish(self, outcome):
        require(outcome in ("scientific_checks_completed", "failed"), "scale outcome")
        try:
            self.append("terminal", dict(outcome=outcome, prefix=self.snapshot()))
            frozen_records, frozen_bytes = self.records, self.bytes
            require(frozen_records <= self.MAX_RECORDS and frozen_bytes <= self.MAX_BYTES,
                    "scale evidence frozen capacity")
            expected_identity = os.fstat(self.fd)
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
            with os.fdopen(fd, "rb") as handle:
                before = os.fstat(handle.fileno())
                require((before.st_dev, before.st_ino, before.st_nlink, before.st_size) ==
                        (expected_identity.st_dev, expected_identity.st_ino, 1, frozen_bytes),
                        "scale evidence readback identity")
                digest, previous, count, size = hashlib.sha256(), "0"*64, 0, 0
                while True:
                    line = handle.readline(self.MAX_RECORD_BYTES+1)
                    if not line:
                        break
                    require(count+1 <= frozen_records and count+1 <= self.MAX_RECORDS
                            and size+len(line) <= frozen_bytes and size+len(line) <= self.MAX_BYTES,
                            "scale evidence readback exceeded frozen bounds")
                    require(len(line) <= self.MAX_RECORD_BYTES and line.endswith(b"\n"),
                            "scale evidence incomplete record")
                    record = json.loads(line)
                    require(record["sequence"] == count and record["previous_sha256"] == previous
                            and encoded(record) == line, "scale evidence chain or canonical bytes")
                    digest.update(line)
                    previous = hashlib.sha256(line).hexdigest()
                    count += 1
                    size += len(line)
                after = os.fstat(handle.fileno())
                require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
                        (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
                        "scale evidence changed during readback")
            require((count, size, digest.hexdigest(), previous) ==
                    (frozen_records, frozen_bytes, self.digest.hexdigest(), self.previous),
                    "scale evidence full readback")
            self.close()
            self.complete = True
            return self.snapshot()
        except BaseException:
            self.failed = True
            self.close()
            raise


class MeasuredWorker:
    """Actual backend-pair intervals; wrapper evidence writes lie outside the interval."""
    def __init__(self, backend, slot, journal, scope="main"):
        self.backend, self.slot, self.journal, self.scope = backend, slot, journal, scope
        self.attempts = self.returned = self.raised = 0
        self.request_bytes = self.outcome_bytes = self.cpu_ns = self.wall_ns = 0
        self.intervals = []
        self.last_observed = None

    def step(self, state, coefficients, *, location):
        require(self.attempts < 4096, "bounded per-worker invocation count")
        request = dict(scope=self.scope, slot=self.slot, attempt=self.attempts+1, state=state,
                       coefficients=coefficients, location=location)
        self.journal.append("worker_request", request)
        self.request_bytes += len(encoded(request))
        self.attempts += 1
        started, cpu = time.perf_counter_ns(), time.thread_time_ns()
        try:
            result = self.backend.step(state, coefficients, location=location)
        except BaseException as error:
            ended, cpu_end = time.perf_counter_ns(), time.thread_time_ns()
            self.raised += 1
            outcome = dict(scope=self.scope, slot=self.slot, attempt=self.attempts, exception=exception_record(error),
                           started_ns=started, ended_ns=ended, thread_cpu_ns=cpu_end-cpu)
            self._retain("worker_raised", outcome, started, ended, cpu_end-cpu)
            raise
        ended, cpu_end = time.perf_counter_ns(), time.thread_time_ns()
        self.returned += 1
        outcome = dict(scope=self.scope, slot=self.slot, attempt=self.attempts, returned=result,
                       started_ns=started, ended_ns=ended, thread_cpu_ns=cpu_end-cpu)
        self._retain("worker_returned", outcome, started, ended, cpu_end-cpu)
        return result

    def _retain(self, kind, outcome, started, ended, cpu):
        self.last_observed = dict(kind=kind, data=outcome)
        self.wall_ns += ended-started
        self.cpu_ns += cpu
        self.intervals.append((started, ended))
        self.outcome_bytes += len(encoded(outcome))
        self.journal.append(kind, outcome)

    def summary(self):
        return dict(scope=self.scope, slot=self.slot, backend_type=type(self.backend).__qualname__,
                    attempts=self.attempts, returned=self.returned, raised=self.raised,
                    completed_pair_scalar_calls=self.backend.calls,
                    summed_backend_wall_ns=self.wall_ns, summed_current_thread_cpu_ns=self.cpu_ns,
                    serialized_request_bytes=self.request_bytes,
                    serialized_outcome_bytes=self.outcome_bytes,
                    measured_interval_count=len(self.intervals), last_observed=self.last_observed)


class FactorEvidence:
    def __init__(self, journal, contract, scope="main"):
        self.journal, self.contract, self.scope = journal, contract, scope
        self.versions, self.points = set(), set()
        self.last_point = None
        journal.append("contract", dict(scope=scope, identity=contract.identity, fields=contract))

    def version(self, version):
        identity = version.identity
        if identity not in self.versions:
            require(len(self.versions) < 4096, "bounded routing-version registry")
            self.journal.append("routing_version", dict(scope=self.scope, identity=identity, fields=version))
            self.versions.add(identity)
        return identity

    def snapshot(self, snapshot):
        return dict(scope=self.scope, transition=snapshot.transition, state=snapshot.state, poisoned=snapshot.poisoned,
                    active=self.version(snapshot.active),
                    staged=None if snapshot.staged is None else self.version(snapshot.staged))

    def transition(self, step):
        value = asdict(step)
        value["scope"] = self.scope
        value["logical"] = self.version(step.logical)
        value["executed"] = self.version(step.executed)
        self.journal.append("transition", value)

    def fixed_point(self, version):
        identity = self.version(version)
        if self.last_point is not None and self.last_point[0] == identity:
            return self.last_point[1]
        point = ring_fixed_point(self.contract, version)
        if identity not in self.points:
            self.journal.append("exact_fixed_point", dict(scope=self.scope, version=identity, point=point,
                exact_original_operator_residual="0",
                canonical_point_sha256=hashlib.sha256(encoded(point)).hexdigest(),
                maximum_component_bits=max(max(x.numerator.bit_length(), x.denominator.bit_length())
                                           for x in point)))
            self.points.add(identity)
        self.last_point = identity, point
        return point


def worker_costs(workers):
    intervals = sorted(pair for worker in workers for pair in worker.intervals)
    overlaps = sum(intervals[i][0] < intervals[i-1][1] for i in range(1, len(intervals)))
    require(overlaps == 0, "registered sequential worker intervals overlap")
    return dict(workers=[worker.summary() for worker in workers], overlap_pairs=overlaps,
                physical_parallel_execution=False, measured_network_bytes=None,
                measured_network_execution=False,
                serialized_bytes_are="canonical in-process request/outcome evidence, not network traffic")

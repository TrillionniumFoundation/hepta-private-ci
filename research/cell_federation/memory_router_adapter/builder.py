"""Actual Rust-backed origin factory for the finite independently owned router.

No object reconstructed from public JSON acquires issuance authority. The local
registry guard spans actual child use, confirmed completion and publication.
"""
from pathlib import Path
from threading import Lock
import time

from .authority import AuthorityRegistry
from .compiled_build import load_compiled_build
from .io_bound import MAX_CONTROL, publish_json, read_bounded, sync_directory, write_new
from .process_runner import run_child
from .readback import failed_prefix, inspect
from .records import (BoundContract, BoundSnapshot, Endpoint, MemoryOrigin, MODES, Proposal,
    decoded, digest, encoded, identity, project, require)
from .verify_binding import equal, verify_calls, verify_compare, verify_initial

MAX_BUILD_ATTEMPTS = 64
BUILD_DEADLINE_NS = 30_000_000_000


class BuildRefused(ValueError):
    def __init__(self, reason, directory):
        super().__init__(reason)
        self.directory = str(directory)


class MemoryBuilder:
    def __init__(self, registry, compiled_receipt, directory):
        require(type(registry) is AuthorityRegistry, "local_authority_registry_required")
        root = Path(directory)
        require(root.is_absolute() and len(str(root).encode()) <= 3800, "builder_directory")
        compiled = load_compiled_build(compiled_receipt)
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
        compiled.retain(root)
        self._registry, self._compiled, self._root = registry, compiled, root
        self._identity = identity(dict(schema="hepta.memory-router.builder-owner.v1",
            directory=str(root), build=compiled.identity, registry=registry.identity))
        self._lock, self._issuer = Lock(), object()
        self._labels, self._origins, self._proposals, self._initial = set(), {}, {}, set()
        self._attempts = []
        publish_json(root/"BUILDER.json", dict(identity=self._identity,
            build=compiled.identity, registry=registry.identity,
            max_attempts=MAX_BUILD_ATTEMPTS, deadline_ns=BUILD_DEADLINE_NS,
            publication_scope="controlled in-process issuance; not crash recovery or a remote lease"))

    @property
    def registry(self):
        return self._registry

    @property
    def build_identity(self):
        return self._compiled.identity

    def owns_origin(self, origin):
        with self._lock:
            return type(origin) is MemoryOrigin and self._origins.get(origin.identity) is origin

    def is_initial_origin(self, origin):
        with self._lock:
            return (type(origin) is MemoryOrigin and self._origins.get(origin.identity) is origin
                    and origin.identity in self._initial)

    def owns_proposal(self, proposal):
        with self._lock:
            return type(proposal) is Proposal and self._proposals.get(proposal.identity) is proposal

    def attempts(self):
        with self._lock:
            return tuple(self._attempts)

    def initial(self, endpoint, *, scheduler, label):
        require(type(endpoint) is Endpoint, "owned_endpoint_bytes")
        return self._invoke({"initial": endpoint}, scheduler, label, None, None)

    def propose(self, expected, endpoint, *, scheduler, mode, label):
        require(type(expected) is BoundSnapshot and not expected.poisoned, "active_bound_snapshot")
        require(type(endpoint) is Endpoint and mode in MODES, "candidate_endpoint_or_mode")
        return self._invoke({"active": expected.active.origin.endpoint, "candidate": endpoint},
                            scheduler, label, mode, expected)

    def _active(self, snapshot, contract):
        active = snapshot.active
        require(active.contract == contract.identity
                and type(snapshot.transition) is int and 0 <= snapshot.transition <= 16,
                "active_contract_or_clock")
        origin = active.origin
        require(type(origin) is MemoryOrigin and self._origins.get(origin.identity) is origin
                and origin.build_identity == self.build_identity, "active_origin_not_owned")
        equal(active.parameters, project(contract.math.base, origin.drive_q24),
              "active_parameters_not_original_drive")
        return active

    def _prepare(self, directory, execution_id, endpoints, scheduler, mode, active):
        wires = {}
        for role, endpoint in endpoints.items():
            artifact_path, manifest_path = directory/(role+".artifact.bin"), directory/(role+".manifest.json")
            write_new(artifact_path, endpoint.artifact, len(endpoint.artifact))
            write_new(manifest_path, endpoint.manifest, 32768)
            write_new(directory/(role+".selected.raw"), endpoint.selected_json, 16384)
            write_new(directory/(role+".query.bin"), endpoint.query, 1024)
            wires[role] = endpoint.wire(artifact_path, manifest_path)
        if active is None:
            arguments, operation = dict(endpoint=wires["initial"], scheduler=scheduler), "initial"
        else:
            arguments, operation = dict(source=wires["active"], candidate=wires["candidate"],
                active_origin_identity=active.origin.identity, active_version_identity=active.identity,
                active_drive_q24=active.origin.drive_q24, mode=mode, scheduler=scheduler), "compare"
        raw = encoded(dict(schema="hepta.memory-router.builder.request.v1",
            execution_id=execution_id, payload=dict(operation=operation, arguments=arguments)))+b"\n"
        write_new(directory/"REQUEST.json", raw, 65536)
        return raw

    def _origin(self, raw_origin, endpoint, rb, execution_id):
        result_digest, journal_digest = digest(rb.result_bytes), digest(rb.journal_bytes)
        key = identity(dict(schema="hepta.memory-router.owned-origin.v1",
            factory=self._identity, execution_id=execution_id, endpoint=endpoint.identity,
            rust_origin=raw_origin.rust_identity, build=self.build_identity,
            result=result_digest, journal=journal_digest))
        require(key not in self._origins, "duplicate_actual_origin")
        return MemoryOrigin(key, endpoint, raw_origin.drive, raw_origin.logits,
            raw_origin.rust_identity, raw_origin.body, self.build_identity,
            result_digest, journal_digest, execution_id, raw_origin.call_id, self._issuer)

    @staticmethod
    def _stdout(directory, rust_directory, rb, execution_id, child):
        stdout = read_bounded(directory/"child.stdout", 65536)
        stderr = read_bounded(directory/"child.stderr", 65536)
        for name, raw in (("stdout", stdout), ("stderr", stderr)):
            observation = child[name]
            require(observation["eof"] is True
                    and observation["seen"] == observation["stored"] == len(raw)
                    and observation["sha256"] == digest(raw), "actual_child_pipe_binding")
        require(stdout.endswith(b"\n") and stdout.count(b"\n") == 1 and not stderr,
                "successful_child_output_shape")
        equal(decoded(stdout, 65536), dict(execution_id=execution_id,
            status=rb.result["outcome"]["status"], result_path=str(rust_directory/"RESULT.json"),
            counters=rb.result["counters"]), "actual_child_stdout_result_binding")

    def _invoke(self, endpoints, scheduler, label, mode, snapshot):
        with self._lock:
            contract = BoundContract(scheduler, self.build_identity)
            active = None if snapshot is None else self._active(snapshot, contract)
            require(type(label) is str and 0 < len(label) <= 96
                    and all(c.isascii() and (c.isalnum() or c in "._-") for c in label)
                    and label not in (".", ".."), "bounded_execution_label")
            require(label not in self._labels, "build_label_already_consumed_no_retry")
            require(len(self._labels) < MAX_BUILD_ATTEMPTS, "build_attempt_capacity")
            self._labels.add(label)
            execution_id = self._identity[:16]+"."+label
            directory = self._root/label
            directory.mkdir(mode=0o700)
            sync_directory(self._root)
            rust_directory = directory/"rust"
            start, cpu = time.monotonic_ns(), time.process_time_ns()
            deadline = start+BUILD_DEADLINE_NS
            child, rb, dispatch_started = None, None, False
            origin, candidate = None, None
            keys = tuple(sorted({endpoint.authority_key(self.build_identity)
                                 for endpoint in endpoints.values()}))
            try:
                request = self._prepare(directory, execution_id, endpoints, scheduler, mode, active)
                publish_json(directory/"ATTEMPT_START.json", dict(execution_id=execution_id,
                    factory=self._identity, build=self.build_identity, start_ns=start,
                    deadline_ns=deadline, scheduler=scheduler, mode=mode,
                    endpoints={role: endpoint.identity for role, endpoint in endpoints.items()},
                    active_version=None if active is None else active.identity,
                    active_origin=None if active is None else active.origin.identity))
                with self.registry.guard(keys, phase="memory_build", attempt=execution_id) as guard:
                    self._compiled.check()
                    require(time.monotonic_ns() < deadline, "build_deadline_before_actual_child")
                    dispatch_started = True
                    child = run_child(self._compiled.binary_path, directory/"REQUEST.json",
                                      rust_directory, directory, guard, execution_id, deadline)
                    self._compiled.check()
                    rb = inspect(rust_directory, request, execution_id)
                    verify_calls(rb, endpoints)
                    require(child["schema"] == "hepta.memory-router.rust-child.v2"
                            and child["returncode"] == 0 and child["reason"] is None
                            and child["confirmed_quiescent"] is True
                            and child["authority_completion_recorded"] is True
                            and child["wait4_rusage"] is not None
                            and child["wait4_rusage"]["pid"] == child["pid"],
                            "rust_child_not_successfully_completed")
                    self._stdout(directory, rust_directory, rb, execution_id, child)
                    if rb.result["outcome"]["status"] == "refused":
                        reason = rb.result["outcome"].get("reason")
                        require(type(reason) is str, "rust_refusal_reason")
                        raise BuildRefused(reason, directory)
                    if active is None:
                        raw_origin = verify_initial(rb, endpoints["initial"], execution_id, scheduler)
                        endpoint = endpoints["initial"]
                    else:
                        raw_origin, mode_bound, head_bytes = verify_compare(
                            rb, active, endpoints["candidate"], execution_id, scheduler, mode)
                        endpoint = endpoints["candidate"]
                    origin = self._origin(raw_origin, endpoint, rb, execution_id)
                    candidate = origin if active is None else Proposal(active.identity,
                        active.origin.identity, origin, mode, mode_bound, head_bytes,
                        digest(rb.result_bytes), self._issuer)
                    if active is not None:
                        require(candidate.identity not in self._proposals, "duplicate_owned_proposal")
                    require(time.monotonic_ns() < deadline, "build_deadline_after_full_verification")
                    guard.publication()
                    receipt = dict(schema="hepta.memory-router.verified-build.v1",
                        execution_id=execution_id, status="verified_pending_local_issuance",
                        authority=guard.observation(), directory=str(directory),
                        origin=origin.identity, rust_origin=origin.rust_identity,
                        result_digest=origin.result_digest, journal_digest=origin.journal_digest,
                        endpoint=origin.endpoint.identity, build=self.build_identity,
                        proposal=None if active is None else candidate.identity,
                        counters=rb.result["counters"], child=child,
                        validation_wall_ns=time.monotonic_ns()-start,
                        validation_parent_cpu_ns=time.process_time_ns()-cpu,
                        cost_scope="start through validation; outer harness must time final publication and return",
                        new_cell_or_hia_calls=0, ordinary_execute_receipts=0)
                    publish_json(directory/"VERIFIED.json", receipt)
                    require(time.monotonic_ns() < deadline, "build_deadline_before_local_publication")
                    guard.publication()
                    self._origins[origin.identity] = origin
                    if active is None:
                        self._initial.add(origin.identity)
                    else:
                        self._proposals[candidate.identity] = candidate
                    self._attempts.append(encoded(dict(receipt, status="locally_issued",
                        returned_wall_ns=time.monotonic_ns()-start,
                        returned_parent_cpu_ns=time.process_time_ns()-cpu)))
                    return candidate
            except BaseException as error:
                # The factory lock prevents another caller from observing these
                # entries before successful guard exit and method return.
                rolled_back = origin is not None and self._origins.get(origin.identity) is origin
                if rolled_back:
                    del self._origins[origin.identity]
                    self._initial.discard(origin.identity)
                    if type(candidate) is Proposal:
                        self._proposals.pop(candidate.identity, None)
                if not dispatch_started:
                    observed = dict(actual_public_computational_calls=0,
                                    scope="no child dispatch was entered")
                elif rb is not None:
                    observed = dict(verified_journal_counters=rb.result["counters"],
                        unobserved_or_unmatched_actual_calls=0)
                else:
                    observed = failed_prefix(rust_directory, execution_id)
                failure = dict(schema="hepta.memory-router.failed-build.v1",
                    execution_id=execution_id, directory=str(directory),
                    error_type=type(error).__name__, error=str(error)[:1024],
                    dispatch_started=dispatch_started, child=child, observed_calls=observed,
                    wall_ns=time.monotonic_ns()-start,
                    parent_cpu_ns=time.process_time_ns()-cpu,
                    cost_scope="start through failure observation; outer harness includes failure publication",
                    local_issuance=False, local_issuance_rolled_back_on_error=rolled_back,
                    retry_authorized=False, new_cell_or_hia_calls=0)
                self._attempts.append(encoded(failure))
                publish_json(directory/"FAILURE.json", failure)
                raise

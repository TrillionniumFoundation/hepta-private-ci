"""Claimed synchronous host worker for the first cold-query owner.

The only Cell backend here is the frozen HCSN exact_integer_step function.
Every governed operation finishes in this calling thread; no native service,
child process or asynchronous callback is used by this worker.
"""
from pathlib import Path
from threading import Lock
import time
import uuid

from tools.hcsn.direct_stem_20261227.hia_renewal import state_router as router
from tools.hcsn.direct_stem_20261227.hia_renewal.native_renewal import Q, exact_integer_step
from .epoch_records import PairRequest, PairResponse
from .io_bound import publish_json, sync_directory, write_new
from .records import encoded, identity, require

MAX_PAIR_ATTEMPTS = 512


class EpochHostWorker:
    def __init__(self, directory, slot):
        require(type(slot) is int and slot in (0, 1), "epoch_worker_slot")
        root = Path(directory)
        require(root.is_absolute(), "epoch_worker_absolute_directory")
        root.mkdir(mode=0o700)
        sync_directory(root.parent)
        self.identity = identity(dict(schema="hepta.memory-router.epoch-host-worker.v1",
            directory=str(root), slot=slot, nonce=uuid.uuid4().hex))
        self._root, self._slot, self._lock = root, slot, Lock()
        self._issuer, self._owner, self._token = object(), None, None
        self._busy, self._failed = False, False
        self._attempts, self._responses = [], {}
        self._requested, self._returned = 0, 0
        publish_json(root/"WORKER.json", dict(identity=self.identity, slot=slot,
            backend="frozen-host-HCSN-exact-integer-pair", max_attempts=MAX_PAIR_ATTEMPTS,
            asynchronous_resources=False, native_calls=0, memory_predictions=0))

    def claim(self, owner_label):
        with self._lock:
            require(self._owner is None and not self._failed, "epoch_worker_already_claimed")
            require(type(owner_label) is str and 0 < len(owner_label) <= 64,
                    "epoch_worker_owner")
            self._owner, self._token = owner_label, object()
            return self._token

    def quiescent(self):
        if not self._lock.acquire(blocking=False):
            return False
        try:
            return not self._busy
        finally:
            self._lock.release()

    def owns_response(self, token, request, response):
        with self._lock:
            return (token is self._token and token is not None
                    and type(response) is PairResponse and response.issuer is self._issuer
                    and response.request is request
                    and self._responses.get(request.identity) is response)

    def status(self):
        with self._lock:
            return dict(identity=self.identity, slot=self._slot, owner=self._owner,
                busy=self._busy, failed=self._failed, attempts=tuple(self._attempts),
                actual_pair_requests=self._requested, actual_pair_returns=self._returned,
                issued_responses=len(self._responses), native_calls=0, memory_predictions=0)

    def execute(self, request, *, token):
        with self._lock:
            require(token is self._token and token is not None and not self._failed,
                    "epoch_worker_owner_or_failure")
            require(type(request) is PairRequest and request.owner_label == self._owner
                    and request.slot == self._slot, "epoch_worker_complete_request_owner")
            require(request.identity not in self._responses, "epoch_worker_request_replay")
            require(len(self._attempts) < MAX_PAIR_ATTEMPTS, "epoch_worker_attempt_capacity")
            require(type(request.mixed_state) is tuple and len(request.mixed_state) == 2
                    and all(type(x) is int and 0 <= x <= Q for x in request.mixed_state),
                    "epoch_worker_mixed_state")
            router._coefficients(request.coefficients)
            number = len(self._attempts)
            directory = self._root/str(number).zfill(4)
            started, cpu = time.monotonic_ns(), time.thread_time_ns()
            self._busy = True
            began, returned, result = False, False, None
            try:
                directory.mkdir(mode=0o700)
                sync_directory(self._root)
                publish_json(directory/"REQUEST.json", dict(
                    schema="hepta.memory-router.epoch-host-request.v1",
                    worker=self.identity, ordinal=number, request_identity=request.identity,
                    request=request, declared_pair_limit=1))
                began = True
                self._requested += 1
                result = exact_integer_step(request.mixed_state, request.coefficients)
                self._returned += 1
                returned = True
                execution = self.identity+":"+str(number)
                receipt = encoded(dict(schema="hepta.memory-router.epoch-host-return.v1",
                    worker=self.identity, ordinal=number, execution=execution,
                    request_identity=request.identity, result=result,
                    actual_pair_requests=1, actual_pair_returns=1,
                    wall_ns=time.monotonic_ns()-started,
                    thread_cpu_ns=time.thread_time_ns()-cpu,
                    scope="through return construction; caller measures publication and complete method",
                    native_calls=0, memory_predictions=0))+b"\n"
                write_new(directory/"RETURN.json", receipt, 65536)
                response = PairResponse(request, result, execution, receipt, self._issuer)
                self._responses[request.identity] = response
                self._attempts.append(encoded(dict(ordinal=number, request=request.identity,
                    status="response_issued", directory=str(directory), result=result,
                    pair_requested=True, pair_returned=True, response=response.identity,
                    wall_ns=time.monotonic_ns()-started,
                    thread_cpu_ns=time.thread_time_ns()-cpu)))
                return response
            except BaseException as error:
                self._failed = True
                self._responses.pop(request.identity, None)
                failure = dict(ordinal=number, request=request.identity, status="failed",
                    directory=str(directory), error_type=type(error).__name__,
                    error=str(error)[:1024], pair_requested=began, pair_returned=returned,
                    result=result, confirmed_synchronous_host_use_ended=True,
                    wall_ns=time.monotonic_ns()-started,
                    thread_cpu_ns=time.thread_time_ns()-cpu)
                try:
                    publish_json(directory/"FAILURE.json", failure)
                except BaseException as publication_error:
                    failure["failure_publication_error"] = dict(
                        type=type(publication_error).__name__, message=str(publication_error)[:1024])
                self._attempts.append(encoded(failure))
                raise
            finally:
                self._busy = False

"""Fixed host/API refusals; unknown dispatch keeps the original lease."""
from dataclasses import replace
import json
import os
import threading
import time

from scripts.hepta_cells.hia_moment_h0_consumer import ConsumerRejected
from scripts.hepta_cells.hia_moment_horizon_consumer import (
    HiaMomentHorizonConsumer, HorizonExpired, check_backend,
)
from service_workflow import require, save


def boundary_checks(service, consumer, original, source, default_profile, output):
    from hepta.hia_agent_store import AgentRejected

    records = []

    def reject(label, fn, *, code=None, message=None, expired=False):
        try:
            fn()
        except (ConsumerRejected, AgentRejected) as error:
            if code is not None:
                require(type(error) is AgentRejected and error.code == code
                        and error.phase == "admission", label + " wrong API refusal")
            elif expired:
                require(type(error) is HorizonExpired and error.phase == "before_acquire",
                        label + " did not reject before acquire")
            else:
                require(type(error) is ConsumerRejected, label + " indeterminate or wrong refusal")
            require(message is None or message in str(error), label + " wrong host refusal")
            records.append({"label": label, "exception": type(error).__name__,
                            "code": getattr(error, "code", None), "message": str(error)})
        else:
            raise ValueError(label + " unexpectedly succeeded")

    before = service.sequence
    deadline = time.monotonic_ns() + 120_000_000_000
    reject("observed_default_scalar_profile", lambda: check_backend(default_profile, default_profile["implementation"]),
           message="fixed direct borrowed backend required")
    reject("host_nonbytes", lambda: consumer.invoke(bytearray(source), deadline_ns=deadline), message="432 owned")
    reject("host_length_431", lambda: consumer.invoke(source[:-1], deadline_ns=deadline), message="432 owned")
    reject("host_length_433", lambda: consumer.invoke(source + b"\0", deadline_ns=deadline), message="432 owned")
    reject("before_acquire_expired", lambda: consumer.invoke(source, deadline_ns=0), expired=True)
    thread_errors = []

    def foreign_thread():
        try:
            reject("foreign_thread", lambda: consumer.invoke(source, deadline_ns=deadline),
                   message="creating process and thread")
        except BaseException as error:
            thread_errors.append(error)

    thread = threading.Thread(target=foreign_thread)
    thread.start()
    thread.join()  # No other service operation is issued until this thread has ended.
    if thread_errors:
        raise thread_errors[0]
    require(service.sequence == before, "host refusals touched the service")
    require(threading.active_count() == 1, "fork guard requires a single live Python thread")
    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(read_fd)
        record = {"label": "foreign_pid", "status": "FAIL"}
        try:
            consumer.invoke(source, deadline_ns=deadline)
        except BaseException as error:
            record.update(exception=type(error).__name__, message=str(error))
            if type(error) is ConsumerRejected and "creating process and thread" in str(error):
                record["status"] = "PASS"
        os.write(write_fd, json.dumps(record, sort_keys=True).encode())
        os.close(write_fd)
        os._exit(0 if record["status"] == "PASS" else 1)
    os.close(write_fd)
    child = json.loads(os.read(read_fd, 4096))
    os.close(read_fd)
    _, wait_status = os.waitpid(pid, 0)
    require(wait_status == 0 and child["status"] == "PASS", "foreign PID guard failed")
    records.append(child)
    require(service.sequence == before, "process refusal touched parent service")

    wrong = HiaMomentHorizonConsumer(service, replace(consumer.binding, generation="999"))
    reject("configured_generation_changed", lambda: wrong.invoke(source, deadline_ns=time.monotonic_ns()+120_000_000_000),
           message="configured generation")
    wrong_state = json.loads(wrong.last_call_json)
    require(wrong_state["invoke_attempted"] is False and wrong_state["release_confirmed"] is True,
            "wrong generation did not retain/release an undispatched lease")
    save(output / "WRONG_GENERATION_STATE.json", wrong_state)
    arguments = [{"bytes_hex": source.hex()}, {"byte_length": 96, "fill_byte": 0xA5},
                 {"byte_length": 0, "fill_byte": 0}]
    reject("released_lease", lambda: service.invoke_lease(original["lease"], "f0", arguments), code="E_HIA_LEASE")
    lease = service.acquire_slot(consumer.binding.slot)
    may_release = True

    def checked_invoke(supplied_lease, function, values, expected_code):
        nonlocal may_release
        may_release = False
        try:
            returned = service.invoke_lease(supplied_lease, function, values)
        except AgentRejected as error:
            may_release = error.code == expected_code and error.phase == "admission"
            raise
        may_release = type(returned) is dict and returned.get("termination_confirmed") is True
        return returned

    try:
        changed = {**lease, "generation": "999"}
        reject("modified_lease_generation", lambda: checked_invoke(changed, "f0", arguments, "E_HIA_LEASE"), code="E_HIA_LEASE")
        large = [{"byte_length": 513, "fill_byte": 0}, *arguments[1:]]
        reject("wrapper_extent_513", lambda: checked_invoke(lease, "f0", large, "E_HIA_BUFFER_EXTENT"), code="E_HIA_BUFFER_EXTENT")
        pointer = [{"bytes_hex": source.hex(), "pointer": 1}, *arguments[1:]]
        reject("snapshot_unknown_pointer", lambda: checked_invoke(lease, "f0", pointer, "E_HIA_ARGUMENTS"), code="E_HIA_ARGUMENTS")
        reject("unexported_f4", lambda: checked_invoke(lease, "f4", arguments, "E_HIA_ARGUMENTS"), code="E_HIA_ARGUMENTS")
    finally:
        if may_release:
            release = service.release_slot(lease)
            require(release["released"] is True and release["generation"] == lease["generation"],
                    "boundary lease release failed")
        else:
            save(output / "BOUNDARY_PENDING_LEASE.json", {"lease": lease, "automatic_retry": False,
                 "action": "observe original invocation; no release without confirmed termination"})
    require(len(records) == 13, "host/API refusal roster changed")
    save(output / "BOUNDARIES.json", records)
    return records

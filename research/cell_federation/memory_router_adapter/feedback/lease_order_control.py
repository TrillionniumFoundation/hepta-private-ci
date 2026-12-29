"""A separately registered zero-model crossed-role registry control."""
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread
import time
import traceback
from unittest import mock

from .owner_port import FeedbackReadoutPort
from ..authority import AuthorityRegistry
from ..compiled_build import BINARY_SHA256, load_compiled_build
from ..io_bound import publish_json
from ..records import AuthorityKey, decoded, digest, require


def crossed_roles(compiled_receipt, directory):
    root = Path(directory)
    root.mkdir(mode=0o700)
    began, cpu = time.monotonic_ns(), time.process_time_ns()
    compiled = load_compiled_build(compiled_receipt)
    key = AuthorityKey(digest(b"controlled-lease-order-source"),
        BINARY_SHA256, digest(b"controlled-lease-order-device"), compiled.identity)
    registries = tuple(AuthorityRegistry(digest((str(root)+":"+str(i)).encode()), (key,))
                       for i in range(2))
    low, high = sorted(registries, key=id)
    ports = (FeedbackReadoutPort(high, compiled_receipt, root/"A"),
             FeedbackReadoutPort(low, compiled_receipt, root/"B"))
    tokens = tuple(port.claim("crossed-role-"+name) for port, name in zip(ports, ("A", "B")))
    first_held, second_attempt, release = Event(), Event(), Event()
    results, errors, started, joins, lifecycle = {}, {}, [], [], []
    original_append, original_guard = low._append, low.guard
    def append(event, data):
        original_append(event, data)
        if event == "checked" and data.get("check") == "guard_entry" and data["attempt"] == "A":
            first_held.set()
            require(release.wait(10), "lease_order_registered_pause_expired")
    @contextmanager
    def guard(keys, *, phase, attempt, event_budget):
        if attempt == "B":
            second_attempt.set()
        with original_guard(keys, phase=phase, attempt=attempt, event_budget=event_budget) as held:
            yield held
    def worker(index, name, input_registry, model_registry):
        try:
            with ports[index].governed(tokens[index], input_registry, (key,), (key,),
                                      attempt=name) as lease:
                require(lease.input_guard._registry is input_registry
                        and lease.model_guard._registry is model_registry,
                        "lease_order_logical_roles_changed")
                lease.check("crossed_role_scope")
                lease.publication()
            results[name] = dict(input_registry=input_registry.identity,
                model_registry=model_registry.identity, complete=True,
                returned_monotonic_ns=time.monotonic_ns())
        except BaseException as error:
            errors[name] = dict(type=type(error).__name__, error=str(error),
                traceback="".join(traceback.format_exception(error))[:16384])
    threads = (Thread(target=worker, args=(0, "A", low, high), name="lease-order-A", daemon=True),
               Thread(target=worker, args=(1, "B", high, low), name="lease-order-B", daemon=True))
    patches = (mock.patch.object(low, "_append", append), mock.patch.object(low, "guard", guard))
    active_patches = []
    primary, higher_unlocked = None, False
    try:
        for patch in patches:
            patch.start()
            active_patches.append(patch)
        started.append(threads[0])
        threads[0].start()
        require(first_held.wait(5), "lease_order_first_actual_guard_not_observed")
        started.append(threads[1])
        threads[1].start()
        require(second_attempt.wait(5), "lease_order_second_low_attempt_not_observed")
        higher_unlocked = not high._lock.locked()
        require(low._lock.locked() and higher_unlocked,
                "lease_order_opposite_port_acquired_higher_first")
    except BaseException as error:
        primary = error
    finally:
        try:
            release.set()
        except BaseException as error:
            lifecycle.append(dict(phase="release", type=type(error).__name__, error=str(error)))
        for thread in started:
            try:
                thread.join(15)
                joins.append(dict(name=thread.name, join_returned=True))
            except BaseException as error:
                joins.append(dict(name=thread.name, join_returned=False,
                                  type=type(error).__name__, error=str(error)))
    unknown = []
    for thread, row in zip(started, joins, strict=True):
        try:
            row["alive"] = thread.is_alive()
        except BaseException as error:
            row["alive"] = None
            lifecycle.append(dict(phase="liveness", name=thread.name,
                                  type=type(error).__name__, error=str(error)))
        if row["alive"] is not False:
            unknown.append(thread.name)
    if unknown:
        result = dict(schema="hepta.memory-feedback.lease-order-result.v1",
            status="failed", case="G01", completion_unknown=True,
            unknown_threads=unknown, joins=joins, lifecycle_errors=lifecycle,
            shared_results_not_read=True, patches_retained=True,
            primary=None if primary is None else dict(type=type(primary).__name__, error=str(primary)),
            actual_rust_children=0, actual_model_calls=0, actual_host_pair_calls=0,
            zero_call_justification="no readout or Cell dispatch exists in this control",
            owner_reuse_authorized=False)
        publish_json(root/"THREAD_COMPLETION_UNKNOWN.json", result)
        return result
    for patch in reversed(active_patches):
        try:
            patch.stop()
        except BaseException as error:
            lifecycle.append(dict(phase="patch_restore", type=type(error).__name__, error=str(error)))
    observed_registries, observed_ports = [], []
    for registry in registries:
        observed_registries.append(dict(identity=registry.identity, object_id=id(registry),
            status=registry.status(), events=tuple(decoded(raw) for raw in registry.events())))
    for port in ports:
        status = port.status()
        require(not status["attempts"] and not status["consumed_labels"]
                and not status["issued_origins"], "lease_order_unregistered_readout")
        observed_ports.append(status)
    success = (primary is None and not errors and not lifecycle and higher_unlocked
               and set(results) == {"A", "B"} and all(row["join_returned"] for row in joins)
               and all(row["status"][0] == 0 and len(row["status"][1]) == 1
                       and not row["status"][2] and not row["status"][3]
                       for row in observed_registries)
               and all(not row["failed"] and not row["governed_lease_active"] for row in observed_ports))
    result = dict(schema="hepta.memory-feedback.lease-order-result.v1",
        status="passed" if success else "failed", case="G01", completion_unknown=False,
        lower_object_id=id(low), higher_object_id=id(high), logical_role_results=results,
        higher_unlocked_during_reversed_attempt=higher_unlocked, errors=errors,
        primary=None if primary is None else dict(type=type(primary).__name__, error=str(primary)),
        lifecycle_errors=lifecycle, joins=joins, registries=observed_registries, ports=observed_ports,
        actual_rust_children=0, actual_model_calls=0, actual_host_pair_calls=0,
        hia_calls=0, risk_snapshots=0, ledger_writes=0, compilations=0,
        source_scope="only registry-order cycles among participating ports; not whole-system deadlock freedom",
        wall_ns=time.monotonic_ns()-began, own_cpu_ns=time.process_time_ns()-cpu)
    publish_json(root/"RESULT.json", result)
    return result

def main():
    import argparse
    import sys
    from .live_binding import frozen, load_manifest
    from ..io_bound import MAX_CONTROL, read_bounded
    parser = argparse.ArgumentParser()
    for name in ("out", "sources", "sources-sha256", "compiled-build", "risk-source"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repository, out = Path(__file__).resolve().parents[4], Path(args.out)
    require(out.is_absolute(), "lease_order_absolute_output")
    out.mkdir(mode=0o700)
    started, cpu = time.monotonic_ns(), time.process_time_ns()
    manifest = before = after = control = None
    failures = []
    try:
        manifest = load_manifest(args.sources, args.sources_sha256)
        before = frozen(repository, manifest, args.compiled_build, args.risk_source)
        raw = read_bounded(Path(__file__).with_name("OWNER_LEASE_ORDER_PROTOCOL_V1.json"), MAX_CONTROL)
        protocol = decoded(raw)
        require(protocol["schema"] == "hepta.memory-feedback.lease-order-control.v1"
                and protocol["id"] == "G01" and protocol["maximum"]["model_predictions"] == 0,
                "lease_order_registered_control")
        publish_json(out/"START.json", dict(source_manifest_sha256=args.sources_sha256,
            source_before=before, protocol_sha256=digest(raw), protocol=protocol))
        control = crossed_roles(args.compiled_build, out/"control")
    except BaseException as error:
        failures.append(dict(phase="control", type=type(error).__name__, error=str(error),
            traceback="".join(traceback.format_exception(error))[:16384]))
    if manifest is not None:
        try:
            after = frozen(repository, manifest, args.compiled_build, args.risk_source)
            require(before is not None and before == after, "lease_order_source_after_changed")
        except BaseException as error:
            failures.append(dict(phase="source_after", type=type(error).__name__, error=str(error)))
    passed = control is not None and control["status"] == "passed" and not failures
    result = dict(schema="hepta.memory-feedback.lease-order-qualification.v1",
        status="passed" if passed else "failed", source_before=before, source_after=after,
        source_manifest_sha256=args.sources_sha256,
        control=control, errors=failures, actual_model_or_Cell_calls=0,
        zero_call_scope="no backend dispatch exists in this registered structural control",
        automatic_retry=False, wall_ns=time.monotonic_ns()-started,
        own_cpu_ns=time.process_time_ns()-cpu,
        cost_scope="after interpreter/module import; outer runner supplies full owned-PID cost")
    publish_json(out/"RESULT.json", result)
    print(str(out/"RESULT.json"), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

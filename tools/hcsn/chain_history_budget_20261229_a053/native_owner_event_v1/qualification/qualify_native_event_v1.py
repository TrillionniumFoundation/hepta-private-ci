"""Finite software qualification of original Owner versus native-event extension."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import sqlite3
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual-v1" / "qualify"
FIXTURE = ROOT / "actual-v1" / "fixture"
TABLES = ("models", "cells", "lineage", "sessions", "events", "native_events_v1")
ORDERS = dict(models="id", cells="id", lineage="cell,epoch", sessions="id",
              events="session,seq", native_events_v1="session,seq")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def write(name, value, raw=False):
    content = value if raw else (json.dumps(value, indent=2, allow_nan=False)+"\n").encode()
    with (OUT / name).open("xb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())


def normalized(value):
    if type(value) is bytes:
        return dict(blob_bytes=len(value), blob_sha256=digest(value))
    return value


def database_snapshot(owner):
    if owner.db.in_transaction:
        raise AssertionError("snapshot requires a completed outer Owner transaction")
    result = {}
    names = {r[0] for r in owner.db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    for table in TABLES:
        if table in names:
            rows = owner.db.execute(
                "SELECT * FROM "+table+" ORDER BY "+ORDERS[table]).fetchall()
            normalized_rows = [[normalized(v) for v in row] for row in rows]
            result[table] = dict(count=len(rows), rows=normalized_rows,
                                 sha256=digest(canonical(normalized_rows)))
    result["sqlite_master"] = [list(r) for r in owner.db.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name")]
    return result


def main():
    import numpy as np
    sys.path.insert(0, str(ROOT / "runtime-source"))
    from tools.hcsn.leased_stem_20261230.model import Stem
    from tools.hcsn.leased_stem_20261230.owner import Owner, encode_state
    from tools.hcsn.chain_history_budget_20261229_a053.native_owner_event_v1.native_event import (
        NativeEventOwner, Numeric32Event, NativeEventReceipt,
        FEATURE_SCHEMA, feature_order,
    )
    declaration = json.loads((ROOT/"SOFTWARE_EVENTS_V1.json").read_bytes())
    assert declaration["schema"] == "a053.owner-native-event.software-inputs.v1"
    assert declaration["generalization_evidence"] is False
    assert declaration["new_random_seeds"] == 0
    rows = declaration["events"]
    assert [r["sequence"] for r in rows] == [0, 1, 2, 3]
    events = [Numeric32Event.from_values(r["values"], elapsed=r["elapsed"])
              for r in rows]
    session, cell = declaration["session"], declaration["cell"]
    fixture_result = json.loads((FIXTURE/"RESULTS.json").read_bytes())
    fixture_raw = (FIXTURE/"CURRENT_NUMPY_FIXTURE.npz").read_bytes()
    assert dict(bytes=len(fixture_raw), sha256=digest(fixture_raw)) == fixture_result["fixture_payload"]
    fixture = Stem.loads(fixture_raw)
    assert fixture.backend == "numpy" and fixture.exact_receipt
    assert (fixture.config.width, fixture.config.layers) == (64, 2)
    assert len(events) == 4 and all(e.values.shape == (32,) for e in events)

    checks, cases, calls, traces = [], [], [], []
    current_label = [None]
    profile_totals = dict(original_Owner_step=0, native_step_event=0,
                          Stem_step_entries=0, Stem_step_completed=0,
                          Stem_step_raised=0)
    active_frames = {}
    live = []

    def require(label, value):
        checks.append(dict(label=label, passed=bool(value)))
        if not value:
            raise AssertionError(label)

    def state_bytes(state):
        return encode_state(state).hex()

    def profile(frame, event, arg):
        code = frame.f_code
        if event == "call":
            if code is Owner.step.__code__:
                profile_totals["original_Owner_step"] += 1
            elif code is NativeEventOwner.step_event.__code__:
                profile_totals["native_step_event"] += 1
            elif code is Stem.step.__code__:
                profile_totals["Stem_step_entries"] += 1
                item = dict(label=current_label[0], index=len(traces),
                            model=frame.f_locals["self"].identity,
                            core=frame.f_locals["self"].core_id,
                            before_state_npz_hex=state_bytes(frame.f_locals["state"]),
                            input_f64le_hex=np.asarray(frame.f_locals["inputs"], dtype="<f8").tobytes().hex(),
                            elapsed=float(frame.f_locals["elapsed"]),
                            completed=False)
                traces.append(item)
                active_frames[id(frame)] = item
        elif event == "return" and code is Stem.step.__code__:
            item = active_frames.pop(id(frame))
            if arg is None:
                profile_totals["Stem_step_raised"] += 1
                item["raised"] = True
            else:
                values, state, features = arg
                profile_totals["Stem_step_completed"] += 1
                item.update(completed=True, raised=False,
                            values_f64le_hex=values.astype("<f8", copy=False).tobytes().hex(),
                            features_f64le_hex=features.astype("<f8", copy=False).tobytes().hex(),
                            features_shape=list(features.shape),
                            after_state_npz_hex=state_bytes(state))
            with (OUT/"MODEL_TRACE.jsonl").open("ab") as stream:
                stream.write(canonical(item)+b"\n")
                stream.flush()
                os.fsync(stream.fileno())

    def call(label, function):
        require(label+"/outside_another_call", current_label[0] is None)
        current_label[0] = label
        start = dict(profile_totals)
        try:
            result = function()
        except BaseException as error:
            calls.append(dict(label=label, success=False, exception_type=type(error).__name__,
                              exception=str(error), before=start, after=dict(profile_totals)))
            raise
        else:
            calls.append(dict(label=label, success=True, before=start, after=dict(profile_totals)))
            return result
        finally:
            current_label[0] = None

    def case(name, details):
        record = dict(name=name, passed=True, details=details)
        cases.append(record)
        write("CASE_"+name+".json", record)

    def open_copy(name, source, cls=NativeEventOwner):
        path = OUT/(name+".sqlite")
        require(name+"/new_path", not path.exists())
        shutil.copyfile(source, path)
        owner = cls(path)
        live.append(owner)
        return owner, path

    def close(owner):
        owner.close()
        live.remove(owner)

    def reject(name, owner, function, message=None, exceptions=(ValueError, TypeError, sqlite3.IntegrityError)):
        before = database_snapshot(owner)
        before_profile = dict(profile_totals)
        try:
            call(name, function)
        except exceptions as error:
            if message is not None:
                require(name+"/specific_refusal", message in str(error))
            details = dict(exception_type=type(error).__name__, exception=str(error),
                           before=before, after=database_snapshot(owner),
                           profile_before=before_profile, profile_after=dict(profile_totals))
        else:
            raise AssertionError(name+": expected refusal")
        require(name+"/database_unchanged", details["before"] == details["after"])
        case(name, details)

    def clone_completed(name):
        return open_copy(name, OUT/"NATIVE_CHAIN.sqlite")

    reference = native = None
    try:
        reference, reference_path = open_copy("REFERENCE_CHAIN", FIXTURE/"BASE_OWNER.sqlite", Owner)
        native, native_path = open_copy("NATIVE_CHAIN", FIXTURE/"BASE_OWNER.sqlite")
        require("inherited_original_step_identity", NativeEventOwner.step is Owner.step)
        require("profile_previously_absent", sys.getprofile() is None)
        require("immutable_event_buffers", all(not event.values.flags.writeable for event in events))
        producer_identity = native.producer_identity
        sys.setprofile(profile)
        receipts, original_results = [], []
        for i, event in enumerate(events):
            result = call("reference_"+str(i), lambda i=i, event=event: reference.step(
                session, i, event.values, elapsed=event.elapsed))
            receipt = call("native_"+str(i), lambda i=i, event=event: native.step_event(
                session, i, event))
            require("receipt_type_"+str(i), type(receipt) is NativeEventReceipt)
            item = receipt.as_dict()
            require("result_equal_"+str(i), item["result"] == result)
            rmeta, rstate = reference.snapshot(session)
            nmeta, nstate = native.snapshot(session)
            require("state_equal_"+str(i), encode_state(rstate) == encode_state(nstate))
            require("lease_equal_"+str(i), rmeta == nmeta)
            ref_trace = [t for t in traces if t["label"] == "reference_"+str(i)]
            new_trace = [t for t in traces if t["label"] == "native_"+str(i)]
            require("one_original_forward_"+str(i), len(ref_trace) == len(new_trace) == 1)
            for field in ("input_f64le_hex", "before_state_npz_hex", "elapsed",
                          "values_f64le_hex", "features_f64le_hex", "after_state_npz_hex"):
                require("forward_equal_"+str(i)+"/"+field, ref_trace[0][field] == new_trace[0][field])
            require("native_features_from_return_"+str(i),
                    item["features"]["f64le_hex"] == new_trace[0]["features_f64le_hex"])
            require("native_feature_contract_"+str(i),
                    item["features"]["schema"] == FEATURE_SCHEMA
                    and item["features"]["shape"] == [71]
                    and item["features"]["order"] == feature_order(64))
            require("immutable_feature_buffer_"+str(i), not receipt.feature_vector().flags.writeable)
            require("native_before_from_real_call_"+str(i),
                    item["before"]["state_npz_hex"] == new_trace[0]["before_state_npz_hex"])
            require("native_after_from_real_call_"+str(i),
                    item["after"]["state_npz_hex"] == new_trace[0]["after_state_npz_hex"])
            write("NATIVE_RECEIPT_"+str(i)+".json", receipt.canonical_json, raw=True)
            original_results.append(result)
            receipts.append(receipt)
            if i == 1:
                close(reference)
                close(native)
                reference = Owner(reference_path)
                native = NativeEventOwner(native_path)
                live.extend([reference, native])
                require("cold_producer_identity_stable", native.producer_identity == producer_identity)
        case("equivalence_sequence", dict(
            ordinary_original_results=original_results,
            receipt_sha256=[r.sha256 for r in receipts],
            original_Owner_forward_calls=4, native_forward_calls=4,
            cold_reopen_after_sequence=1, width=64, features=71, outputs=28,
            no_historical_28_field=True,
            reference_final=database_snapshot(reference), native_final=database_snapshot(native)))

        require("reference_rollback_epoch", reference.rollback(cell, 0, fixture.identity) == 1)
        require("native_rollback_epoch", native.rollback(cell, 0, fixture.identity) == 1)
        rbefore, nbefore = database_snapshot(reference), database_snapshot(native)
        counts_before = dict(profile_totals)
        retry_ref = call("reference_retry", lambda: reference.step(
            session, 3, events[3].values, elapsed=events[3].elapsed))
        retry_native = call("native_retry", lambda: native.step_event(session, 3, events[3]))
        require("retry_original_result", retry_ref == original_results[3])
        require("retry_native_bytes", retry_native.canonical_json == receipts[3].canonical_json)
        require("retry_reference_readonly", rbefore == database_snapshot(reference))
        require("retry_native_readonly", nbefore == database_snapshot(native))
        require("retry_zero_forward", profile_totals["Stem_step_entries"] == counts_before["Stem_step_entries"])
        require("old_lease_stays_epoch_zero", retry_native.as_dict()["lease"]["epoch"] == 0)
        case("dedupe_after_active_epoch_advance", dict(
            reference_before=rbefore, reference_after=database_snapshot(reference),
            native_before=nbefore, native_after=database_snapshot(native),
            profile_before=counts_before, profile_after=dict(profile_totals),
            returned_native_sha256=retry_native.sha256, active_epoch=1, lease_epoch=0))

        wrong_values = events[3].values.copy()
        wrong_values[1] = .125
        wrong = Numeric32Event.from_values(wrong_values, elapsed=events[3].elapsed)
        reject("different_input", native, lambda: native.step_event(session, 3, wrong), "different input")
        wrong_elapsed = Numeric32Event.from_values(events[3].values, elapsed=1.25)
        reject("different_elapsed", native, lambda: native.step_event(session, 3, wrong_elapsed), "different input")
        reject("out_of_order", native, lambda: native.step_event(session, 6, events[3]), "out-of-order")
        reject("typed_field_refusal", native, lambda: native.step_event(session, 4, np.zeros(28)), "Numeric32Event")
        reject("typed_numeric_array_refusal", native, lambda: native.step_event(session, 4, np.zeros(32)), "Numeric32Event")
        reject("receipt_output_type_refusal", reference, lambda: reference.step(
            session, 4, receipts[3], elapsed=1.), exceptions=(TypeError, ValueError))
        close(reference)
        reference = None
        close(native)
        native = None

        obj, path = clone_completed("CLOSED")
        obj.finish(session)
        reject("closed_retry", obj, lambda: obj.step_event(session, 3, events[3]), "closed")
        close(obj)
        obj, path = clone_completed("REVOKED")
        obj.revoke(fixture.identity)
        reject("revoked_retry", obj, lambda: obj.step_event(session, 3, events[3]), "revoked")
        close(obj)
        obj, path = open_copy("MISSING_NATIVE", reference_path)
        reject("missing_native_provenance", obj, lambda: obj.step_event(session, 3, events[3]), "no native receipt provenance")
        close(obj)

        obj, path = open_copy("SQL_ABORT", FIXTURE/"BASE_OWNER.sqlite")
        obj.db.execute("CREATE TRIGGER controlled_receipt_insert_abort BEFORE INSERT ON native_events_v1 BEGIN SELECT RAISE(ABORT, 'controlled_receipt_insert_refusal'); END")
        reject("sql_abort_after_model_return", obj, lambda: obj.step_event(session, 0, events[0]), "controlled_receipt_insert_refusal")
        require("sql_abort_events_zero", obj.db.execute("SELECT count(*) FROM events").fetchone()[0] == 0)
        require("sql_abort_native_zero", obj.db.execute("SELECT count(*) FROM native_events_v1").fetchone()[0] == 0)
        require("sql_abort_cursor_zero", obj.db.execute("SELECT cursor FROM sessions").fetchone()[0] == 0)
        close(obj)

        obj, path = open_copy("RECEIPT_DOMAIN", FIXTURE/"BASE_OWNER.sqlite")
        bad_receipt = events[0].values.copy()
        bad_receipt[0] = .5
        invalid_domain = Numeric32Event.from_values(bad_receipt, elapsed=.5)
        reject("receipt_coordinate_rejected", obj, lambda: obj.step_event(session, 0, invalid_domain), "receipt coordinate")
        close(obj)

        for name in ("native_record_sha_refusal", "native_feature_order_refusal",
                     "native_producer_version_refusal", "record_session_refusal"):
            obj, path = clone_completed(name.upper())
            raw, old_sha = obj.db.execute(
                "SELECT payload,payload_sha FROM native_events_v1 WHERE session=? AND seq=3",
                (session,)).fetchone()
            if name == "native_record_sha_refusal":
                changed, new_sha, message = raw+b" ", old_sha, "receipt bytes changed"
            else:
                item = json.loads(raw)
                if name == "native_feature_order_refusal":
                    order = item["features"]["order"]
                    order[0], order[1] = order[1], order[0]
                    message = "feature contract mismatch"
                elif name == "native_producer_version_refusal":
                    item["producer_identity"] = "0"*64
                    message = "producer identity mismatch"
                else:
                    item["event"]["session"] = "other-session"
                    item["result"]["session"] = "other-session"
                    obj.db.execute(
                        "UPDATE events SET result=? WHERE session=? AND seq=3",
                        (json.dumps(item["result"], sort_keys=True, allow_nan=False), session))
                    message = "result event/lease identity mismatch"
                changed = canonical(item)
                new_sha = digest(changed)
            obj.db.execute(
                "UPDATE native_events_v1 SET payload=?,payload_sha=? WHERE session=? AND seq=3",
                (changed, new_sha, session))
            reject(name, obj, lambda: obj.step_event(session, 3, events[3]), message)
            close(obj)

        ingress = []
        specifications = [
            ("shape28", np.zeros(28), 1.),
            ("shape2x28", np.zeros((2, 28)), 1.),
            ("nonfinite", np.full(32, np.nan), 1.),
            ("complex", np.zeros(32, dtype=np.complex128), 1.),
            ("out_of_box", np.full(32, 1.5), 1.),
            ("elapsed_nan", np.zeros(32), float("nan")),
            ("elapsed_negative", np.zeros(32), -.5),
            ("elapsed_too_large", np.zeros(32), 1000001.),
        ]
        before_ingress = dict(profile_totals)
        for name, values, elapsed in specifications:
            try:
                Numeric32Event.from_values(values, elapsed=elapsed)
            except (TypeError, ValueError) as error:
                ingress.append(dict(name=name, rejected=True,
                                    exception_type=type(error).__name__, exception=str(error)))
            else:
                raise AssertionError("invalid ingress accepted: "+name)
        require("ingress_eight_rejected", len(ingress) == 8 and all(x["rejected"] for x in ingress))
        require("ingress_zero_model", before_ingress == profile_totals)
        case("ingress_controls", dict(controls=ingress, profile_before=before_ingress,
                                      profile_after=dict(profile_totals)))

        expected_profile = dict(original_Owner_step=6, native_step_event=19,
                                Stem_step_entries=10, Stem_step_completed=9,
                                Stem_step_raised=1)
        require("exact_profile_counts", profile_totals == expected_profile)
        require("all_forward_frames_returned", not active_frames)
        require("exact_case_count", len(cases) == 18)
        require("all_checks", all(c["passed"] for c in checks))
        sys.setprofile(None)
        require("no_open_owner", not live)
        database_pins = []
        for path in sorted(OUT.glob("*.sqlite")):
            require(path.name+"/wal_absent", not path.with_name(path.name+"-wal").exists())
            require(path.name+"/shm_absent", not path.with_name(path.name+"-shm").exists())
            database_pins.append(dict(path=path.name, bytes=path.stat().st_size,
                                      sha256=digest(path.read_bytes())))
        write("CHECKS.json", checks)
        write("CALLS.json", calls)
        write("MODEL_TRACE.json", traces)
        write("DATABASES.json", database_pins)
        write("RESULTS.json", dict(
            schema="a053.owner-native-event.qualification.v1", success=True,
            case_count=len(cases), predicate_count=len(checks),
            profile_totals=profile_totals, database_count=len(database_pins),
            producer_identity=producer_identity,
            fixture_model=fixture.identity, fixture_core=fixture.core_id,
            runtime=fixture.runtime, backend=fixture.backend,
            four_authored_software_events=True, sampled_task_trajectories=0,
            fresh_weight_generation=0, training_calls=0, solver_calls=0,
            historical_observer_calls=0, historical_readout_calls=0,
            adoption_calls=0, device_actions=0, online_task_generalization=False,
            HIA_native_execution_qualified=False,
            process_crash_durability_qualified=False,
            original_Owner_source_modified=False, original_Stem_source_modified=False,
            explicit_extension_only=True,
        ))
        print(json.dumps(dict(success=True, cases=len(cases), profile_totals=profile_totals)))
    finally:
        sys.setprofile(None)
        for owner in list(live):
            try:
                close(owner)
            except BaseException:
                pass


if __name__ == "__main__":
    main()

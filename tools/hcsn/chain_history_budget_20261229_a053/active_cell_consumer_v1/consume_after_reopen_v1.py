"""Second approved phase: a fresh process consumes the committed active lease."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from qualification_support_v1 import (
    Evidence, Trace, canonical, libraries, pin, pinned, save, snapshot, write,
)
OUT = ROOT / "actual-v1/consume_after_reopen"
PREVIOUS = ROOT / "actual-v1/edit_adopt_lease"


def matching(path, record):
    return pinned(path, (record["bytes"], record["sha256"]))


def main():
    np, model_module, owner_module, memory, native, active_module = libraries()
    evidence = Evidence(OUT)
    prior = json.loads((PREVIOUS / "RESULTS.json").read_bytes())
    evidence.need("successful preceding phase", prior["success"] is True)
    old_database = matching(PREVIOUS / "AFTER_ACTIVATION.sqlite", prior["database"])
    lease_raw = matching(PREVIOUS / "ACTIVE_LEASE.json", prior["lease"])
    model1_raw = matching(PREVIOUS / "MODEL1.npz", prior["candidate_payload"])
    database = OUT / "CONSUMPTION.sqlite"
    write(database, old_database)
    owner = active_module.ActiveCellOwner(database)
    trace = Trace(OUT, model_module, memory, owner_module)
    trace.start()
    try:
        evidence.need("fresh process empty Owner cache", owner.cache == {})
        before = snapshot(owner)
        lease = owner.restore_lease("active-follow")
        evidence.need("restored same immutable lease", lease.canonical_json == lease_raw)
        evidence.need("active head from committed model1", owner.active("fixture-cell") == dict(
            epoch=1, model=prior["candidate_model"], role="native-event-software-fixture"))
        evidence.need("read-only restoration", snapshot(owner) == before)
        write(OUT / "RESTORED_ACTIVE_LEASE.json", lease.canonical_json)
        evidence.case("cold_reopen", dict(
            source_database=pin(old_database), copied_database_before_open=pin(old_database),
            lease=pin(lease_raw), before=before, after=snapshot(owner),
            constructor_cache_was_empty=True, prior_model1_payload=pin(model1_raw),
            counts=trace.counts(), fresh_child_process=True, crash_recovery=False))
        values = np.zeros(32, dtype="<f8")
        values[3] = .125
        event = native.Numeric32Event.from_values(values, elapsed=0.)
        forged_item = lease.as_dict()
        forged_item["model"] = prior["parent_model"]
        forged = active_module.ActiveCellLease(canonical(forged_item))
        write(OUT / "FORGED_LEASE_CONTROL.json", forged.canonical_json)
        evidence.reject(
            "forged_lease", owner, lambda: owner.consume_first(forged, event),
            ValueError, "lease differs from the committed active snapshot", trace)
        new_result = owner.consume_first(lease, event)
        new_receipt = new_result.native_receipt
        old_receipt = owner.step_event("fixture-lease", 1, event)
        write(OUT / "NEW_LEASE_NEXT_RECEIPT.json", new_receipt.canonical_json)
        write(OUT / "OLD_LEASE_NEXT_RECEIPT.json", old_receipt.canonical_json)
        new, old = new_receipt.as_dict(), old_receipt.as_dict()
        evidence.need("new event actually model1 epoch1", (
            new["result"]["model"], new["result"]["epoch"], new["event"]["sequence"])
            == (prior["candidate_model"], 1, 1))
        evidence.need("old event actually model0 epoch0", (
            old["result"]["model"], old["result"]["epoch"], old["event"]["sequence"])
            == (prior["parent_model"], 0, 1))
        evidence.need("same full state and native features",
                      new["after"] == old["after"] and new["before"] == old["before"]
                      and new["features"] == old["features"])
        a = np.asarray(old["result"]["values"], dtype="<f8")
        b = np.asarray(new["result"]["values"], dtype="<f8")
        kept = [i for i in range(28) if i != 8]
        evidence.need("all 27 retained outputs exact", a[kept].tobytes() == b[kept].tobytes())
        evidence.need("nonempty edit visible in new event", float(b[8]) > float(a[8]))
        evidence.need("only two completed Stem calls", trace.counts() == dict(
            Stem_step_entries=2, Stem_step_completed=2, solver_entries=0, solver_completed=0))
        evidence.case("next_event_new_and_old", dict(
            old_receipt=pin(old_receipt.canonical_json), new_receipt=pin(new_receipt.canonical_json),
            old_model=old["result"]["model"], new_model=new["result"]["model"],
            old_PRED=float(a[8]), new_PRED=float(b[8]), difference=float(b[8]-a[8]),
            exact_difference_claim_deferred_to_independent_finite_dot_bounds=True,
            after=snapshot(owner), counts=trace.counts()))

        before_counts = trace.counts()
        rollback_epoch = owner.rollback("fixture-cell", 1, prior["parent_model"])
        repeated = owner.consume_first(lease, event)
        evidence.need("rollback only changes future leases", rollback_epoch == 2
                      and owner.active("fixture-cell")["model"] == prior["parent_model"])
        evidence.need("duplicate keeps model1 exact bytes",
                      repeated.native_receipt.canonical_json == new_receipt.canonical_json)
        evidence.need("duplicate has no new Stem", trace.counts() == before_counts)
        evidence.case("rollback_dedupe", dict(
            active=owner.active("fixture-cell"), repeated_receipt=pin(repeated.native_receipt.canonical_json),
            original_receipt=pin(new_receipt.canonical_json),
            after=snapshot(owner), counts_before=before_counts, counts_after=trace.counts()))
        owner.revoke(prior["candidate_model"])
        evidence.reject(
            "revoked_new_lease", owner, lambda: owner.consume_first(lease, event),
            ValueError, "unknown or revoked model", trace)
        owner.finish("fixture-lease")
        evidence.reject(
            "finished_old_lease", owner, lambda: owner.step_event("fixture-lease", 1, event),
            ValueError, "unknown or closed episode", trace)
        evidence.need("phase2 exact profile budget", trace.counts() == dict(
            Stem_step_entries=2, Stem_step_completed=2, solver_entries=0, solver_completed=0))
        evidence.need("phase2 exact cases", len(evidence.cases) == 6)
        final_snapshot = snapshot(owner)
    finally:
        try:
            trace.stop()
        finally:
            owner.close()
    evidence.need("closed DB has no WAL/SHM", all(
        not database.with_name(database.name+suffix).exists() for suffix in ("-wal", "-shm")))
    evidence.need("previous database preserved",
                  matching(PREVIOUS / "AFTER_ACTIVATION.sqlite", prior["database"]) == old_database)
    save(OUT / "FINAL_DATABASE_SNAPSHOT.json", final_snapshot)
    save(OUT / "CHECKS.json", evidence.checks)
    save(OUT / "RESULTS.json", dict(
        schema="a053.active-cell.cold-consumption.v1", success=True,
        cases=evidence.cases, predicate_count=len(evidence.checks), counts=trace.counts(),
        source_database=pin(old_database), database=pin(database.read_bytes()),
        restored_lease=pin(lease_raw), old_next=pin(old_receipt.canonical_json),
        new_next=pin(new_receipt.canonical_json),
        old_model=prior["parent_model"], new_model=prior["candidate_model"],
        first_new_event_epoch=1, final_active_epoch=2, final_active_model=prior["parent_model"],
        new_model_revoked=True, old_session_closed=True, fresh_process_reopen=True,
        crash_recovery=False, natural_task_quality=False, HIA_execution_qualified=False,
        external_actions=0, new_random_trajectories=0,
    ))
    print(json.dumps(dict(success=True, cases=len(evidence.cases), counts=trace.counts())))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        save(OUT / "FAILURE.json", dict(type=type(error).__name__, message=str(error)))
        raise

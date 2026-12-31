"""First approved phase: fixed edit, actual software evaluation, adopt and lease."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from qualification_support_v1 import (
    BASE_PIN, CURRENT_PIN, ORIGINAL_PIN, Evidence, FIXTURE, RETAINED, Trace,
    array_record, digest, libraries, pin, pinned, save, snapshot, state_record, write,
)
OUT = ROOT / "actual-v1/edit_adopt_lease"


def main():
    np, model_module, owner_module, memory, native, active_module = libraries()
    evidence = Evidence(OUT)
    current_raw = pinned(FIXTURE / "CURRENT_NUMPY_FIXTURE.npz", CURRENT_PIN)
    base_raw = pinned(FIXTURE / "BASE_OWNER.sqlite", BASE_PIN)
    original_raw = pinned(RETAINED / "preparation/source-baseline/hepta_hcsn_leased_stem_v1.npz",
                          ORIGINAL_PIN)
    parent = model_module.Stem.loads(current_raw)
    try:
        model_module.Stem.loads(original_raw)
    except ValueError as error:
        evidence.need("original HIA runtime refusal", str(error) == "model schema/runtime changed")
        original_refusal = str(error)
    else:
        raise AssertionError("original HIA runtime unexpectedly accepted")
    evidence.need("original fixture shape", parent.readout.shape == (28, 71))
    evidence.need("original PRED biases exactly zero", parent.readout[8:12, 70].tobytes() == b"\0"*16)
    database = OUT / "AFTER_ACTIVATION.sqlite"
    write(database, base_raw)
    owner = active_module.ActiveCellOwner(database)
    trace = Trace(OUT, model_module, memory, owner_module)
    evaluator_calls = []
    trace.start()
    try:
        start = snapshot(owner)
        x0 = np.zeros(32, dtype="<f8")
        x0[:3] = [1., .25, -.5]
        prefix = native.Numeric32Event.from_values(x0, elapsed=.5)
        first = owner.step_event("fixture-lease", 0, prefix)
        write(OUT / "OLD_PREFIX_RECEIPT.json", first.canonical_json)
        evidence.need("prefix is model0 epoch0", first.as_dict()["result"]["model"] == parent.identity
                      and first.as_dict()["result"]["epoch"] == 0)
        evidence.case("retained_fixture_and_prefix", dict(
            original_payload=pin(original_raw), fixture_payload=pin(current_raw),
            base_database=pin(base_raw), original_HIA_refusal=original_refusal,
            original_HIA_execution_qualified=False, before=start, after=snapshot(owner),
            prefix_receipt=pin(first.canonical_json), counts=trace.counts(),
        ))
        design = np.zeros((1, 71), dtype="<f8")
        design[0, 70] = 1.
        protected = np.eye(71, dtype="<f8")[:70]
        targets = np.array([[1/16, 0., 0., 0.]], dtype="<f8")
        candidate, metrics = parent.edit("PRED", design, targets, protected, max_norm=1/8)
        changed = np.argwhere(candidate.readout != parent.readout).tolist()
        evidence.need("one genuine readout update", changed == [[8, 70]])
        evidence.need("exact nonzero F32 bias", float(candidate.readout[8, 70]) == 1/16)
        evidence.need("new identity and same core", candidate.identity != parent.identity
                      and candidate.core_id == parent.core_id and candidate.parent == parent.identity)
        evidence.need("same original runtime/backend/contract", (
            candidate.runtime, candidate.backend, candidate.contract, candidate.encoder,
            candidate.exact_receipt) == (parent.runtime, parent.backend, parent.contract,
                                         parent.encoder, parent.exact_receipt))
        evidence.need("actual stored norm", metrics["stored_update_norm"] == 1/16)
        evidence.need("all core parameters retained", all(
            candidate.core[k].tobytes() == parent.core[k].tobytes() for k in parent.core))
        candidate_raw = candidate.dumps()
        write(OUT / "MODEL1.npz", candidate_raw)
        evidence.case("nonempty_edit", dict(
            family="PRED", design=array_record(design), targets=array_record(targets),
            protected=array_record(protected), max_norm=1/8, changed_indices=changed,
            parent_model=parent.identity, candidate_model=candidate.identity,
            candidate_parent=candidate.parent, core=candidate.core_id,
            candidate_payload=pin(candidate_raw), metrics=metrics, counts=trace.counts(),
        ))
        for name, target, budget, message in [
            ("F32_nonfinite", 2.**129, 2.**130, "nonfinite stored F32 candidate"),
            ("F32_actual_norm", 1+3*2.**-25, 1+7*2.**-26,
             "stored F32 candidate exceeds the declared update norm budget"),
        ]:
            before_db, before_counts = snapshot(owner), trace.counts()
            before_model = parent.dumps()
            control_targets = np.array([[target, 0., 0., 0.]], dtype="<f8")
            try:
                parent.edit("PRED", design, control_targets, np.zeros((0, 71), dtype="<f8"),
                            max_norm=budget)
            except ValueError as error:
                evidence.need(name + ":exact rejection", str(error) == message)
                actual_error = str(error)
            else:
                raise AssertionError("F32 refusal control unexpectedly accepted")
            after_counts = trace.counts()
            evidence.need(name + ":actual solver returned",
                          after_counts["solver_entries"] == before_counts["solver_entries"]+1
                          and after_counts["solver_completed"] == before_counts["solver_completed"]+1)
            evidence.need(name + ":no Stem", after_counts["Stem_step_entries"] == before_counts["Stem_step_entries"])
            evidence.need(name + ":original model unchanged", parent.dumps() == before_model)
            evidence.need(name + ":database unchanged", snapshot(owner) == before_db)
            evidence.case(name, dict(target=target, max_norm=budget, error=actual_error,
                                      before=before_db, after=snapshot(owner),
                                      counts_before=before_counts, counts_after=after_counts,
                                      solver_return=trace.events["solver"][-1],
                                      original_model_unchanged=True))

        probes = []
        for index, elapsed in enumerate((0., .25)):
            values = np.zeros(32, dtype="<f8")
            if index == 1:
                values[0], values[5] = -1., .25
            first_index = trace.counts()["Stem_step_entries"]
            a, sa, fa = parent.step(values, parent.initial(), elapsed=elapsed)
            b, sb, fb = candidate.step(values, candidate.initial(), elapsed=elapsed)
            retained_rows = [i for i in range(28) if i != 8]
            evidence.need("probe core/state equality " + str(index),
                          owner_module.encode_state(sa) == owner_module.encode_state(sb)
                          and fa.tobytes() == fb.tobytes())
            evidence.need("probe retained outputs " + str(index),
                          a[retained_rows].tobytes() == b[retained_rows].tobytes())
            probes.append(dict(
                index=index, input=array_record(values), elapsed=elapsed,
                old_output=array_record(a), new_output=array_record(b),
                old_features=array_record(fa), new_features=array_record(fb),
                old_after=state_record(sa, owner_module), new_after=state_record(sb, owner_module),
                old_first_PRED=float(a[8]), new_first_PRED=float(b[8]),
                retained_error=float(np.max(abs(a[retained_rows]-b[retained_rows]))),
                old_trace_index=first_index, new_trace_index=first_index+1,
            ))
        save(OUT / "EVALUATION_OBSERVATIONS.json", probes)
        observations_pin = pin((OUT / "EVALUATION_OBSERVATIONS.json").read_bytes())
        evidence.case("software_evaluator", dict(
            probes=2, observations=observations_pin,
            oracle="first PRED = actual parent score + 1/16; all other outputs retained",
            natural_task_evidence=False, heldout_evidence=False, counts=trace.counts(),
        ))

        def evaluator(mode):
            if mode not in ("no_improvement", "bias_shift"):
                raise ValueError("unknown frozen software oracle")

            def evaluate(old, new):
                evidence.need("evaluator model binding " + mode,
                              old.dumps() == current_raw and new.dumps() == candidate_raw)
                delta = 0. if mode == "no_improvement" else 1/16
                targets_for_case = [item["old_first_PRED"]+delta for item in probes]
                old_errors = [item["old_first_PRED"]-target
                              for item, target in zip(probes, targets_for_case, strict=True)]
                new_errors = [item["new_first_PRED"]-target
                              for item, target in zip(probes, targets_for_case, strict=True)]
                old_loss = sum(error*error for error in old_errors)/2
                new_loss = sum(error*error for error in new_errors)/2
                retained_error = max(item["retained_error"] for item in probes)
                protocol = "authored-native-readout-" + mode + "-software-control-v1"
                gate = owner_module.Evaluation(old_loss, new_loss, retained_error, 2, protocol)
                evaluator_calls.append(dict(
                    mode=mode, parent=old.identity, candidate=new.identity,
                    observations=observations_pin, targets=targets_for_case,
                    old_loss=old_loss, new_loss=new_loss, retained_error=retained_error,
                    independent_cases=2, protocol=protocol,
                    scope="two authored software probes, not natural-task or heldout quality",
                ))
                save(OUT / ("EVALUATOR_CALL_" + str(len(evaluator_calls)-1) + ".json"),
                     evaluator_calls[-1])
                return gate
            return evaluate


        def forbidden(*_):
            raise AssertionError("evaluator called before failed CAS admission")

        evidence.reject(
            "stale_epoch_adopt", owner,
            lambda: owner.adopt("fixture-cell", candidate, 1, forbidden),
            ValueError, "stale candidate base/epoch", trace)
        evidence.need("stale epoch has zero evaluator", len(evaluator_calls) == 0)
        evidence.reject(
            "no_improvement_adopt", owner,
            lambda: owner.adopt("fixture-cell", candidate, 0, evaluator("no_improvement")),
            ValueError, "independent task/retention acceptance failed", trace)
        evidence.need("one rejected evaluator call", len(evaluator_calls) == 1)
        before_adopt = snapshot(owner)
        epoch = owner.adopt("fixture-cell", candidate, 0, evaluator("bias_shift"))
        evidence.need("actual adoption new epoch", epoch == 1 and len(evaluator_calls) == 2)
        evidence.need("new active model", owner.active("fixture-cell")["model"] == candidate.identity)
        evidence.need("old session remains model0", owner.db.execute(
            "SELECT epoch,model,cursor FROM sessions WHERE id='fixture-lease'").fetchone()
            == (0, parent.identity, 1))
        evidence.case("successful_adopt", dict(
            before=before_adopt, after=snapshot(owner), active=owner.active("fixture-cell"),
            evaluator=evaluator_calls[-1], counts=trace.counts()))
        evidence.reject(
            "stale_parent_adopt", owner,
            lambda: owner.adopt("fixture-cell", candidate, 1, forbidden),
            ValueError, "stale candidate base/epoch", trace)
        evidence.need("failed parent has no evaluator", len(evaluator_calls) == 2)
        evidence.reject(
            "stale_epoch_open", owner,
            lambda: owner.open_active("fixture-cell", "stale-epoch-lease", expected_epoch=0,
                                      expected_model=candidate.identity, source_session="fixture-lease"),
            ValueError, "stale expected active head", trace)
        evidence.reject(
            "stale_model_open", owner,
            lambda: owner.open_active("fixture-cell", "stale-model-lease", expected_epoch=1,
                                      expected_model=parent.identity, source_session="fixture-lease"),
            ValueError, "stale expected active head", trace)
        before_lease = snapshot(owner)
        lease = owner.open_active("fixture-cell", "active-follow", expected_epoch=1,
                                  expected_model=candidate.identity, source_session="fixture-lease")
        write(OUT / "ACTIVE_LEASE.json", lease.canonical_json)
        item = lease.as_dict()
        evidence.need("continued active lease identity", item["model"] == candidate.identity
                      and item["epoch"] == 1 and item["core"] == parent.core_id
                      and item["parent_session"] == "fixture-lease" and item["start_cursor"] == 1)
        old_state = owner.db.execute("SELECT state FROM sessions WHERE id='fixture-lease'").fetchone()[0]
        new_state = owner.db.execute("SELECT state FROM sessions WHERE id='active-follow'").fetchone()[0]
        evidence.need("complete State retained", new_state == old_state)
        evidence.case("new_active_lease", dict(
            before=before_lease, after=snapshot(owner), lease=pin(lease.canonical_json),
            old_state=pin(old_state), new_state=pin(new_state), counts=trace.counts()))
        evidence.need("exact phase1 profile budget", trace.counts() == dict(
            Stem_step_entries=5, Stem_step_completed=5, solver_entries=3, solver_completed=3))
        evidence.need("phase1 case count", len(evidence.cases) == 12)
        final_snapshot = snapshot(owner)
    finally:
        try:
            trace.stop()
        finally:
            owner.close()
    evidence.need("closed DB has no WAL/SHM", all(
        not database.with_name(database.name+suffix).exists() for suffix in ("-wal", "-shm")))
    evidence.need("retained input bytes preserved",
                  pinned(FIXTURE / "CURRENT_NUMPY_FIXTURE.npz", CURRENT_PIN) == current_raw
                  and pinned(FIXTURE / "BASE_OWNER.sqlite", BASE_PIN) == base_raw)
    save(OUT / "FINAL_DATABASE_SNAPSHOT.json", final_snapshot)
    save(OUT / "CHECKS.json", evidence.checks)
    save(OUT / "RESULTS.json", dict(
        schema="a053.active-cell.edit-adopt-lease.v1", success=True,
        upstream_profile_ref="b4f42878a20de6822085c27014262e7e42d4ca0b",
        cases=evidence.cases, predicate_count=len(evidence.checks), counts=trace.counts(),
        parent_model=parent.identity, candidate_model=candidate.identity, core=parent.core_id,
        old_lease_model=parent.identity, new_lease_model=candidate.identity, active_epoch=1,
        candidate_payload=pin(candidate_raw), lease=pin(lease.canonical_json),
        database=pin(database.read_bytes()), evaluator_calls=2, adopt_entries=4,
        natural_task_quality=False, heldout_quality=False, original_HIA_qualified=False,
        source_plan_has_not_been_replayed=True,
    ))
    print(json.dumps(dict(success=True, cases=len(evidence.cases), counts=trace.counts())))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        save(OUT / "FAILURE.json", dict(type=type(error).__name__, message=str(error)))
        raise

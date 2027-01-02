//! Behavioral tests over synthetic resource facts, not measured Cell/HIA costs.
use crate::local_attempt::*;
use crate::local_attempt_codec::{decode, encode};

fn digest(value: u8) -> Digest { [value; 32] }

fn intent(phase: Phase) -> LocalAttemptIntentV1 {
    let subject = match phase {
        Phase::Decision => Subject::Decision { operation: digest(4), snapshot: digest(5) },
        Phase::CommitValidation => Subject::CommitValidation { proposed_record: digest(4), snapshot: digest(5) },
        Phase::ColdRecovery => Subject::ColdRecovery { episode: digest(4), source_record: digest(5) },
        Phase::Candidate => Subject::Candidate { original_action: digest(4), complete_prefix: digest(5), candidate: digest(6) },
    };
    LocalAttemptIntentV1 { scope: digest(1), owner_epoch: digest(2), intent_id: digest(3), subject,
        request: digest(7), artifact: digest(8), numeric_profile: digest(9),
        accounting_manifest: digest(10), reservation: digest(11), clock_domain: digest(12) }
}

fn ledger() -> LocalAttemptLedgerV1 {
    LocalAttemptLedgerV1::new(digest(1), digest(2), digest(10)).unwrap()
}

fn observation(intent: LocalAttemptIntentV1, wall: Measurement) -> LocalAttemptObservationV1 {
    LocalAttemptObservationV1 { intent, outcome: Outcome::Returned, evidence: digest(13),
        usage: [wall, Measurement::Unknown, Measurement::Unknown,
            Measurement::Unknown, Measurement::Unknown, Measurement::Unknown] }
}

fn append(ledger: &mut LocalAttemptLedgerV1, observation: LocalAttemptObservationV1) {
    assert_eq!(ledger.record(Record::Intent(observation.intent.clone())), Ok(Recorded::Added));
    assert_eq!(ledger.record(Record::Observation(observation)), Ok(Recorded::Added));
}

#[test]
fn four_phases_and_rejection_retain_distinct_costs() {
    let mut journal = ledger();
    let phases = [Phase::Decision, Phase::CommitValidation, Phase::ColdRecovery, Phase::Candidate];
    for (index, phase) in phases.into_iter().enumerate() {
        let mut observed = observation(intent(phase), Measurement::Measured([11, 17, 23, 31][index]));
        observed.outcome = [Outcome::Returned, Outcome::Rejected, Outcome::Unresolved, Outcome::Returned][index];
        observed.usage[Metric::AttemptPeakBytes as usize] = Measurement::Measured([5, 9, 7, 6][index]);
        append(&mut journal, observed);
    }
    assert_eq!(journal.summary(Metric::WallNanos), Ok(Summary {
        aggregation: Aggregation::SumOfAttemptMeasurements, known: 82, missing: 0, attempts: 4 }));
    assert_eq!(journal.summary(Metric::CpuNanos), Ok(Summary {
        aggregation: Aggregation::SumOfAttemptMeasurements, known: 0, missing: 4, attempts: 4 }));
    assert_eq!(journal.summary(Metric::AttemptPeakBytes), Ok(Summary {
        aggregation: Aggregation::LargestAttemptPeak, known: 9, missing: 0, attempts: 4 }));
    assert_eq!(journal.summary(Metric::NativeCalls).unwrap().complete(), Measurement::Unknown);
}

#[test]
fn incomplete_intent_replay_never_becomes_a_free_retry_or_zero() {
    let original = intent(Phase::Decision);
    let bytes = encode(&Record::Intent(original.clone())).unwrap();
    let mut recovered = ledger();
    assert_eq!(recovered.record(decode(&bytes).unwrap()), Ok(Recorded::Added));
    assert_eq!(recovered.record(decode(&bytes).unwrap()), Ok(Recorded::Identical));
    assert_eq!(recovered.entries().next().unwrap(), &Entry { intent: original, observation: None });
    append(&mut recovered, observation(intent(Phase::CommitValidation), Measurement::Measured(12)));
    assert_eq!(recovered.summary(Metric::WallNanos), Ok(Summary {
        aggregation: Aggregation::SumOfAttemptMeasurements, known: 12, missing: 1, attempts: 2 }));
    assert_eq!(recovered.summary(Metric::WallNanos).unwrap().complete(), Measurement::Unknown);
}

#[test]
fn observation_binds_every_intent_field() {
    let original = intent(Phase::Decision);
    let mut journal = ledger();
    journal.record(Record::Intent(original.clone())).unwrap();
    let before = journal.clone();
    for field in 0..12 {
        let mut changed = original.clone();
        match field {
            0 => changed.scope = digest(99),
            1 => changed.owner_epoch = digest(99),
            2 => changed.intent_id = digest(99),
            3 => changed.subject = Subject::Decision { operation: digest(99), snapshot: digest(5) },
            4 => changed.subject = Subject::Decision { operation: digest(4), snapshot: digest(99) },
            5 => changed.request = digest(99),
            6 => changed.artifact = digest(99),
            7 => changed.numeric_profile = digest(99),
            8 => changed.accounting_manifest = digest(99),
            9 => changed.reservation = digest(99),
            10 => changed.clock_domain = digest(99),
            11 => changed.subject = intent(Phase::CommitValidation).subject,
            _ => unreachable!(),
        }
        assert!(journal.record(Record::Observation(observation(changed, Measurement::Measured(4)))).is_err());
        assert_eq!(journal, before);
    }
    let mut changed = original;
    changed.artifact = digest(99);
    assert_eq!(journal.record(Record::Intent(changed)), Err(Error::IntentConflict));
    assert_eq!(journal, before);
}

#[test]
fn unknown_observation_is_sealed_and_different_from_measured_zero() {
    let mut unknown = observation(intent(Phase::Decision), Measurement::Unknown);
    unknown.outcome = Outcome::Unresolved;
    let mut journal = ledger();
    append(&mut journal, unknown.clone());
    let sealed = journal.clone();
    assert_eq!(journal.record(Record::Observation(unknown.clone())), Ok(Recorded::Identical));
    let mut overwrite = unknown;
    overwrite.usage = [Measurement::Measured(0); 6];
    assert_eq!(journal.record(Record::Observation(overwrite)), Err(Error::ObservationConflict));
    assert_eq!(journal, sealed);
    assert_eq!(journal.summary(Metric::WallNanos).unwrap().complete(), Measurement::Unknown);
    let mut measured = ledger();
    append(&mut measured, observation(intent(Phase::Decision), Measurement::Measured(0)));
    assert_eq!(measured.summary(Metric::WallNanos).unwrap().complete(), Measurement::Measured(0));
    assert_ne!(encode(&Record::Observation(journal.entries().next().unwrap().observation.clone().unwrap())).unwrap(),
        encode(&Record::Observation(measured.entries().next().unwrap().observation.clone().unwrap())).unwrap());
}

#[test]
fn completed_observations_cannot_be_repriced_retimed_or_relabelled() {
    let original = observation(intent(Phase::Decision), Measurement::Measured(21));
    let mut journal = ledger();
    append(&mut journal, original.clone());
    let before = journal.clone();
    for alteration in 0..3 {
        let mut changed = original.clone();
        match alteration {
            0 => changed.outcome = Outcome::Rejected,
            1 => changed.evidence = digest(99),
            2 => changed.usage[0] = Measurement::Measured(0),
            _ => unreachable!(),
        }
        assert_eq!(journal.record(Record::Observation(changed)), Err(Error::ObservationConflict));
        assert_eq!(journal, before);
    }
    assert_eq!(journal.record(Record::Intent(original.intent)), Ok(Recorded::Identical));
    assert_eq!(journal, before);
}

#[test]
fn absent_intents_and_missing_evidence_do_not_create_records() {
    let original = observation(intent(Phase::Decision), Measurement::Measured(1));
    let mut journal = ledger();
    assert_eq!(journal.record(Record::Observation(original.clone())), Err(Error::UnknownIntent));
    assert_eq!(journal, ledger());
    let mut invalid = original;
    invalid.evidence = [0; 32];
    assert_eq!(journal.record(Record::Observation(invalid)), Err(Error::MissingIdentity));
    assert_eq!(journal, ledger());
}

#[test]
fn capacity_and_arithmetic_failures_preserve_all_original_evidence() {
    let mut full = ledger();
    for i in 1..=128 {
        let mut next = intent(Phase::Candidate);
        next.intent_id = digest(i);
        full.record(Record::Intent(next)).unwrap();
    }
    let before = full.clone();
    let mut extra = intent(Phase::Candidate);
    extra.intent_id = digest(129);
    assert_eq!(full.record(Record::Intent(extra)), Err(Error::AttemptLimit));
    assert_eq!(full, before);
    let existing = full.entries().next().unwrap().intent.clone();
    assert_eq!(full.record(Record::Intent(existing.clone())), Ok(Recorded::Identical));
    assert_eq!(full.record(Record::Observation(observation(existing, Measurement::Measured(7)))), Ok(Recorded::Added));
    assert_eq!(full.summary(Metric::WallNanos).unwrap().missing, 127);
    let mut large = ledger();
    for (phase, value) in [(Phase::Decision, u128::MAX), (Phase::CommitValidation, 1)] {
        let mut observed = observation(intent(phase), Measurement::Measured(value));
        observed.usage[Metric::AttemptPeakBytes as usize] = Measurement::Measured(value);
        append(&mut large, observed);
    }
    let preserved = large.clone();
    assert_eq!(large.summary(Metric::WallNanos), Err(Error::Arithmetic));
    assert_eq!(large.summary(Metric::AttemptPeakBytes).unwrap().complete(), Measurement::Measured(u128::MAX));
    assert_eq!(large, preserved);
}

#[test]
fn exact_record_replay_preserves_each_incomplete_prefix() {
    let mut records = Vec::new();
    for phase in [Phase::Decision, Phase::CommitValidation, Phase::ColdRecovery, Phase::Candidate] {
        let observed = observation(intent(phase), Measurement::Measured(phase as u128));
        records.push(Record::Intent(observed.intent.clone()));
        records.push(Record::Observation(observed));
    }
    let mut complete = ledger();
    for record in &records { complete.record(record.clone()).unwrap(); }
    for cut in 0..=records.len() {
        let mut recovered = ledger();
        for record in &records[..cut] {
            recovered.record(decode(&encode(record).unwrap()).unwrap()).unwrap();
        }
        let partial = recovered.clone();
        for record in &records[..cut] {
            assert_eq!(recovered.record(decode(&encode(record).unwrap()).unwrap()), Ok(Recorded::Identical));
        }
        assert_eq!(recovered, partial);
        for record in &records[cut..] {
            recovered.record(decode(&encode(record).unwrap()).unwrap()).unwrap();
        }
        assert_eq!(recovered, complete);
    }
}

#[test]
fn strict_wire_rejects_partial_trailing_and_noncanonical_records() {
    let plain = Record::Intent(intent(Phase::Decision));
    let observed = Record::Observation(observation(intent(Phase::Decision), Measurement::Unknown));
    for record in [plain, observed.clone()] {
        let valid = encode(&record).unwrap();
        assert_eq!(decode(&valid), Ok(record));
        for end in 0..valid.len() { assert!(decode(&valid[..end]).is_err()); }
        let mut trailing = valid;
        trailing.push(0);
        assert!(decode(&trailing).is_err());
    }
    let original = encode(&observed).unwrap();
    for (offset, value) in [(0, 0), (4, 2), (5, 0), (102, 4), (167, 1),
        (391, 3), (424, 2), (425, 1)] {
        let mut altered = original.clone();
        altered[offset] = value;
        assert!(decode(&altered).is_err());
    }
    for offset in [6, 38, 70, 103, 135, 199, 231, 263, 295, 327, 359, 392] {
        let mut altered = original.clone();
        altered[offset..offset + 32].fill(0);
        assert_eq!(decode(&altered), Err(Error::MissingIdentity));
    }
    let mut invalid = intent(Phase::Candidate);
    invalid.subject = Subject::Candidate { original_action: digest(4), complete_prefix: digest(5), candidate: [0; 32] };
    assert_eq!(encode(&Record::Intent(invalid)), Err(Error::MissingIdentity));
}

#[test]
fn full_u128_measurements_round_trip_without_float_or_json_conversion() {
    let mut observed = observation(intent(Phase::Candidate), Measurement::Measured(u128::MAX));
    observed.usage = [Measurement::Measured(u128::MAX), Measurement::Measured(1 << 100),
        Measurement::Measured(1 << 64), Measurement::Measured(1 << 53),
        Measurement::Measured(0), Measurement::Unknown];
    let record = Record::Observation(observed);
    assert_eq!(decode(&encode(&record).unwrap()), Ok(record));
    let mut journal = ledger();
    append(&mut journal, observation(intent(Phase::Decision), Measurement::Measured(1 << 100)));
    assert_eq!(journal.summary(Metric::WallNanos).unwrap().complete(), Measurement::Measured(1 << 100));
    assert_eq!(METRICS.map(|metric| journal.summary(metric).unwrap().attempts), [1; 6]);
}

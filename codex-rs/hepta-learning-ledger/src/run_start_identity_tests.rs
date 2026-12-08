use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

#[test]
fn complete_identity_matches_the_durable_receipt_after_cold_recovery() {
    let fixture = Fixture::new();
    let first = record("run.identity", b"complete-objective");
    let expected = must(first.identity_digest());
    let mut journal = fixture.create();
    let receipt = must(journal.append(Digest32::ZERO, first.clone()));
    assert_eq!(receipt.record_digest, expected);
    let anchor = RunStartAnchor {
        sequence: receipt.sequence,
        chain_digest: receipt.chain_digest,
    };
    drop(journal);
    let reopened = must(fixture.recover(RunStartRecovery::Acknowledged(anchor)));
    let retained = must(reopened.get(&first.snapshot.run_id)).expect("retained run");
    assert_eq!(retained, &first);
    assert_eq!(must(retained.identity_digest()), expected);
}

#[test]
fn complete_identity_binds_every_durable_field() {
    type Mutation = fn(&mut RunStartRecordV1);
    let baseline = record("run.identity", b"complete-objective");
    let expected = must(baseline.identity_digest());
    let mutations: &[(&str, Mutation)] = &[
        ("issuer", |r| {
            r.authentication.issuer_id = id("issuer.other")
        }),
        ("key epoch", |r| r.authentication.key_epoch += 1),
        ("message", |r| {
            r.authentication.message_id = id("message.other")
        }),
        ("sequence", |r| r.authentication.sequence += 1),
        ("expiry", |r| r.authentication.expires_at_ms += 1),
        ("scope", |r| {
            r.authentication.scope_digest = digest("scope.other")
        }),
        ("signed body", |r| {
            r.authentication.signed_body_digest = digest("signed.other")
        }),
        ("signature", |r| r.authentication.signature[0] ^= 1),
        ("profile", |r| r.admission.profile_id = id("profile.other")),
        ("profile revision", |r| r.admission.profile_revision += 1),
        ("profile digest", |r| {
            r.admission.profile_digest = digest("profile.other")
        }),
        ("supplied source", |r| {
            r.admission.supplied_source_digest = digest("supplied.other")
        }),
        ("intent", |r| {
            r.admission.intent_digest = digest("intent.other")
        }),
        ("admitted source", |r| {
            r.admission.admitted_source_digest = digest("admitted.other")
        }),
        ("observed time", |r| {
            r.admission.observed_at_unix_micros += 1
        }),
        ("deadline", |r| r.admission.deadline_unix_micros += 1),
        ("disposition", |r| {
            r.disposition = RunStartObjectiveDispositionV1::ExplicitAbstain
        }),
        ("run", |r| r.snapshot.run_id = id("run.other")),
        ("objective encoding", |r| {
            r.objective_semantic_bytes.push(/*value*/ b'!');
            r.snapshot.objective_digest = Digest32::of_bytes(&r.objective_semantic_bytes);
        }),
        ("hard constraints", |r| {
            r.snapshot.hard_constraint_digest = digest("hard.other")
        }),
        ("preferences", |r| {
            r.snapshot.preference_state_digest = digest("preference.other")
        }),
        ("model tuple", |r| {
            r.snapshot.model_tuple_digest = digest("model.other")
        }),
        ("prompt registry", |r| {
            r.snapshot.prompt_registry_digest = digest("prompt.other")
        }),
        ("artifact set", |r| {
            r.snapshot.artifact_set_digest = digest("artifact.other")
        }),
        ("authority epoch", |r| r.snapshot.authority_epoch += 1),
        ("generation", |r| r.snapshot.generation += 1),
        ("fence", |r| r.snapshot.fence_digest = digest("fence.other")),
        ("runtime body", |r| {
            r.runtime_body_digest = digest("runtime.other")
        }),
        ("protocol encoding", |r| {
            r.objective_function_v1_bytes = br#"{"objectiveId":"other"}"#.to_vec();
            r.objective_function_v1_digest = Digest32::of_bytes(&r.objective_function_v1_bytes);
        }),
    ];
    for (name, mutate) in mutations {
        let mut changed = baseline.clone();
        mutate(&mut changed);
        assert_ne!(must(changed.identity_digest()), expected, "{name}");
    }
}

#[test]
fn complete_identity_preserves_current_record_validation() {
    type Mutation = fn(&mut RunStartRecordV1);
    let cases: &[(&str, Mutation, RunStartStoreError)] = &[
        (
            "semantic mismatch",
            |r| r.snapshot.objective_digest = digest("wrong"),
            RunStartStoreError::ObjectiveDigestMismatch,
        ),
        (
            "protocol mismatch",
            |r| r.objective_function_v1_digest = digest("wrong"),
            RunStartStoreError::ObjectiveProtocolDigestMismatch,
        ),
        (
            "empty authentication",
            |r| r.authentication.signature.fill(/*value*/ 0),
            RunStartStoreError::InvalidSnapshot("authentication"),
        ),
        (
            "elapsed admission",
            |r| r.admission.deadline_unix_micros = r.admission.observed_at_unix_micros,
            RunStartStoreError::InvalidSnapshot("admission"),
        ),
        (
            "legacy protocol omission",
            |r| {
                r.objective_function_v1_digest = Digest32::ZERO;
                r.objective_function_v1_bytes.clear();
            },
            RunStartStoreError::InvalidSnapshot("objectiveFunctionV1"),
        ),
    ];
    for (name, mutate, expected) in cases {
        let mut changed = record("run.identity", b"complete-objective");
        mutate(&mut changed);
        assert_eq!(
            changed.identity_digest().as_ref().err(),
            Some(expected),
            "{name}"
        );
    }
}

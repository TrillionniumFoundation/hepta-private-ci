use codex_hepta_learning_ledger::*;
use codex_hepta_memory::{CognitiveAccess, FederationConsumerAccess, SharedExperienceGrantV1};
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_types::FixedQ32;
use crate::{DecisionReplayBindingErrorV1, DecisionReplayBindingV1,
    decision_replay_binding_payload_v1, verify_decision_replay_bindings_v1};
use super::*;

#[path = "shared_terminal_runtime_test_support.rs"]
mod runtime;
#[path = "cell_decision_source_test_support.rs"]
mod source_support;
#[path = "cell_decision_cohort_test_support.rs"]
mod support;
use source_support::{d, id};
use support::{Case, Layout, Sources, open_cell};

#[tokio::test]
async fn complete_two_decision_dataset_cold_reads_distinct_sources_in_ledger_order() {
    let mut case = Case::new(/*count*/ 2, Sources::Distinct, Layout::Small).await;
    let (dataset, mut bindings) = case.freeze("cohort.dataset");
    assert_eq!(dataset.snapshot.source_record_digests.len(), 4);
    bindings.reverse();
    let expected = case.cell.witnessed_admission_history(&case.queries).expect("actual batch history");
    let ledger = case.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot");
    drop(case.cell);
    let paths = [case.fixture.root.path().join("cell-journal"), case.fixture.root.path().join("cell-witness")];
    let before = paths.iter().map(std::fs::read).collect::<Result<Vec<_>, _>>().expect("cold bytes");
    case.cell = open_cell(case.fixture.root.path(), &case.definition);
    let cohort = case.observe(&dataset, &bindings).await.expect("complete original owner dataset");
    assert_eq!(cohort.dataset(), &dataset);
    assert_eq!(cohort.bindings(), bindings);
    assert_eq!(cohort.records(), ledger.records());
    assert_eq!(cohort.entries().map(|row| (*row.cell).clone()).collect::<Vec<_>>(), expected.admissions);
    assert_eq!(cohort.entries().map(|row| (*row.source).clone()).collect::<Vec<_>>(), case.sources);
    assert_eq!(cohort.entries().map(|row| row.decision.event.record_id().clone()).collect::<Vec<_>>(),
        vec![id("cohort-0.decision"), id("cohort-1.decision")]);
    assert_eq!(cohort.sources.len(), 2);
    assert_eq!(cohort.history.admissions.len(), 2);
    let other = tempfile::tempdir().expect("different owner");
    let mut other_cell = open_cell(other.path(), &case.definition);
    assert!(case.host.observe_cell_decision_cohort_v1(&mut other_cell, &case.definition,
        &case.fixture.learning, &dataset, &bindings).await.is_err());
    let mut wrong = case.definition.clone(); wrong.bundle_digest = d("another definition");
    assert!(case.host.observe_cell_decision_cohort_v1(&mut case.cell, &wrong,
        &case.fixture.learning, &dataset, &bindings).await.is_err());
    drop(case.cell);
    assert_eq!(paths.iter().map(std::fs::read).collect::<Result<Vec<_>, _>>().expect("unchanged files"), before);
    assert_eq!(case.calls, 2);
    assert_eq!(case.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot"), ledger);
}

#[tokio::test]
async fn shared_source_and_query_preserve_the_original_single_source_digest() {
    let mut case = Case::new(/*count*/ 2, Sources::Shared, Layout::Small).await;
    let (dataset, bindings) = case.freeze("shared.dataset");
    let cohort = case.observe(&dataset, &bindings).await.expect("legitimate shared source");
    assert_eq!((cohort.sources.len(), cohort.history.admissions.len(), cohort.entries().len()), (1, 1, 2));
    case.fixture.learning.with_writer(|writer| {
        let now = crate::authbus_ingress::now_ms().expect("clock");
        let records = writer.read_dataset_records(&dataset, now).expect("whole dataset");
        let source = &case.sources[0];
        let mut keyed: BTreeMap<_, _> = bindings.iter().map(|b| (b.binding.decision_record_id.clone(), source)).collect();
        // Independent original aggregate construction: do not call the refactored verifier kernel.
        let mut ordered = BTreeMap::new();
        for signed in &bindings {
            let mut bytes = decision_replay_binding_payload_v1(&signed.binding).expect("original payload");
            bytes.extend_from_slice(Digest32::of_bytes(&signed.evidence.signing_bytes()).as_array());
            bytes.extend_from_slice(&signed.evidence.signature);
            ordered.insert(&signed.binding.decision_record_id, Digest32::of_bytes(&bytes));
        }
        let mut bytes = b"hepta.agentd.decision-replay-bindings.v1\0".to_vec();
        bytes.extend_from_slice(writer.verifier().trust_digest().as_array());
        bytes.extend_from_slice(&(ordered.len() as u64).to_be_bytes());
        for digest in ordered.values() { bytes.extend_from_slice(digest.as_array()); }
        let expected = Digest32::of_bytes(&bytes);
        assert_eq!(verify_decision_replay_bindings_v1(source, source.consumer(), &dataset, &records,
            writer.verifier(), &bindings, now).expect("legacy API"), expected);
        assert_eq!(verify_keyed_decision_replay_bindings_v1(&keyed, source.consumer(), &dataset, &records,
            writer.verifier(), &bindings, now).expect("keyed API"), expected);
        assert_eq!(cohort.signed_replay_relations_digest(), expected);
        keyed.remove(&id("cohort-1.decision"));
        assert!(verify_keyed_decision_replay_bindings_v1(&keyed, source.consumer(), &dataset, &records,
            writer.verifier(), &bindings, now).is_err());
        keyed.insert(id("extra.decision"), source);
        assert!(verify_keyed_decision_replay_bindings_v1(&keyed, source.consumer(), &dataset, &records,
            writer.verifier(), &bindings, now).is_err());
        keyed.remove(&id("extra.decision"));
        keyed.insert(id("cohort-1.decision"), source);
        let consumer = FederationConsumerAccess::new(source.consumer().agent_id().clone(),
            Sha256Digest::parse(d("other-workspace").to_string()).expect("digest"));
        assert!(verify_keyed_decision_replay_bindings_v1(&keyed, &consumer, &dataset, &records,
            writer.verifier(), &bindings, now).is_err());
    }).expect("sole writer");
    assert_eq!(case.calls, 1);
}

#[tokio::test]
async fn complete_keyset_and_original_cell_support_reject_replacements_and_signature_reuse() {
    let mut case = Case::new(/*count*/ 2, Sources::Distinct, Layout::Small).await;
    let (dataset, bindings) = case.freeze("coverage.dataset");
    for changed in [vec![bindings[0].clone()], vec![bindings[0].clone(), bindings[0].clone()],
        vec![bindings[0].clone(), bindings[1].clone(), bindings[1].clone()]] {
        assert!(matches!(case.observe(&dataset, &changed).await,
            Err(Error::Source(SharedTerminalCellError::SourceRelation(DecisionReplayBindingErrorV1::Binding(_))))));
    }
    let mut changed = bindings.clone(); changed[1].binding.decision_record_id = id("unrelated");
    assert!(case.observe(&dataset, &changed).await.is_err());
    let record = case.fixture.learning.with_writer(|w| w.snapshot()).expect("lock").expect("snapshot").records()[0].clone();
    let mut changed = bindings.clone();
    changed[0].binding = DecisionReplayBindingV1::for_decision(&case.sources[1], dataset.snapshot.dataset_digest, &record).expect("new claim");
    changed[0].evidence = case.fixture.signing.sign(LearningEvidenceRoleV1::Generator,
        &decision_replay_binding_payload_v1(&changed[0].binding).expect("legitimate new signature"));
    assert!(matches!(case.observe(&dataset, &changed).await, Err(Error::Binding("original signed Cell support"))));
    let mut changed = bindings.clone(); changed[0].evidence = bindings[1].evidence.clone();
    assert!(matches!(case.observe(&dataset, &changed).await,
        Err(Error::Source(SharedTerminalCellError::SourceRelation(DecisionReplayBindingErrorV1::Evidence(_))))));
}

#[tokio::test]
async fn real_correction_requires_a_new_whole_dataset_and_current_memory_revocation_rejects_it() {
    let mut case = Case::new(/*count*/ 2, Sources::Distinct, Layout::Small).await;
    let (dataset, bindings) = case.freeze("before-correction");
    case.observe(&dataset, &bindings).await.expect("initial current cohort");
    let mut correction = case.outcomes[0].clone();
    correction.record_id = id("correction.record"); correction.outcome_id = id("correction.outcome");
    correction.value = Some(FixedQ32::from_raw(2 << 32));
    correction.watermark.correction_predecessor = Some(case.outcomes[0].outcome_id.clone());
    let evidence = case.fixture.signing.sign(LearningEvidenceRoleV1::Observer, &outcome_signing_payload_v2(&correction));
    case.fixture.learning.with_writer(|w| {
        let head = w.snapshot().expect("snapshot").head_digest;
        w.append_outcome(head, correction, &evidence, crate::authbus_ingress::now_ms().expect("clock"))
    }).expect("lock").expect("real correction");
    assert!(matches!(case.observe(&dataset, &bindings).await, Err(Error::Ledger(_))));
    let (current, current_bindings) = case.freeze("after-correction");
    let cohort = case.observe(&current, &current_bindings).await.expect("original corrected complete snapshot");
    assert_eq!(cohort.entries().len(), 2);
    assert_eq!(cohort.records().len(), 4);
    assert!(case.observe(&current, &bindings).await.is_err());
    let access = CognitiveAccess::agent_private(case.fixture.source.owner_agent_id().clone());
    let source = &case.sources[0];
    case.sources[0] = case.fixture.source.grant_shared_experience(&access, &SharedExperienceGrantV1 {
        memory_id: source.memory().id.memory_id.clone(), memory_revision: source.memory().id.revision,
        consumer: source.consumer().clone(), purpose: source.purpose().clone(),
        expires_at_unix_seconds: source.expires_at_unix_seconds() - 1,
    }, source.policy_revision()).await.expect("actual owner policy revision");
    assert!(matches!(case.observe(&current, &current_bindings).await,
        Err(Error::Source(SharedTerminalCellError::SourceRelation(DecisionReplayBindingErrorV1::Binding("Decision/source relation"))))));
    let (current, current_bindings) = case.freeze("after-policy-revision");
    case.observe(&current, &current_bindings).await.expect("new original Generator bindings to current grant");
    case.fixture.source.revoke_shared_experience(&access, &case.sources[1]).await.expect("owner revocation");
    assert!(matches!(case.observe(&current, &current_bindings).await, Err(Error::Source(_))));
    // Missing coverage fails before even attempting this now-revoked Memory source.
    assert!(matches!(case.observe(&current, &current_bindings[..1]).await,
        Err(Error::Source(SharedTerminalCellError::SourceRelation(DecisionReplayBindingErrorV1::Binding(_))))));
}

#[tokio::test]
async fn final_clock_rechecks_original_source_generator_and_dataset_windows_without_sleep_or_resigning() {
    let mut case = Case::new(/*count*/ 2, Sources::Distinct, Layout::Small).await;
    let (dataset, bindings) = case.freeze("original-windows");
    let expiry = bindings[0].evidence.expires_at;
    case.observe(&dataset, &bindings).await.expect("actual current original windows");
    case.fixture.learning.with_writer(|writer| {
        let records = writer.read_dataset_records(&dataset, crate::authbus_ingress::now_ms().expect("clock")).expect("actual records");
        let sources = bindings.iter().map(|signed| (signed.binding.decision_record_id.clone(),
            &case.sources[case.source_indices[&signed.binding.decision_record_id]])).collect();
        assert!(validate_final_sources(&sources, &dataset, &records, writer.verifier(), &bindings, expiry).is_ok());
        assert!(matches!(validate_final_sources(&sources, &dataset, &records, writer.verifier(), &bindings, expiry + 1),
            Err(Error::Source(SharedTerminalCellError::SourceRelation(DecisionReplayBindingErrorV1::Evidence(SignedEvidenceError::ValidityWindow))))));
        assert!(matches!(validate_final_sources(&sources, &dataset, &records, writer.verifier(), &bindings, dataset.producer.expires_at + 1),
            Err(Error::Source(SharedTerminalCellError::SourceRelation(DecisionReplayBindingErrorV1::Dataset(_))))));
        for source in &case.sources {
            let end = source.expires_at_unix_seconds() as u64 * 1000;
            assert!(matches!(validate_final_sources(&sources, &dataset, &records, writer.verifier(), &bindings, end),
                Err(Error::Source(SharedTerminalCellError::Source(_)))));
        }
    }).expect("same original writer and credentials");
}

#[tokio::test]
async fn cohort_caps_decisions_records_and_complete_memory_material() {
    let mut case = Case::new(/*count*/ 24, Sources::Distinct, Layout::LargeMemory).await;
    let (dataset, bindings) = case.freeze("memory-capacity");
    assert!(matches!(case.observe(&dataset, &bindings).await, Err(Error::Binding("cohort Memory material bound"))));
    let too_many = vec![bindings[0].clone(); 65];
    assert!(matches!(case.observe(&dataset, &too_many).await, Err(Error::Binding("Cell cohort bounds"))));
    let mut too_large = dataset.clone(); too_large.snapshot.source_record_digests = vec![d("bound-only"); 4097];
    assert!(matches!(case.observe(&too_large, &bindings).await, Err(Error::Binding("Cell cohort bounds"))));
}

#[tokio::test]
async fn one_batch_history_limit_cannot_be_bypassed_with_individually_valid_sources() {
    // Raw state/features plus 128 original policy IDs/probabilities already exceed
    // 1 MiB: 32 * (2 * 10488 + 4096 + 4096 + 127 * 48 + 23) - 10488 = 1118696.
    // Keep 32 Decisions + 32 Outcomes within the original Ledger's 64 records.
    let mut case = Case::new(/*count*/ 32, Sources::Distinct, Layout::WideHistory).await;
    let (dataset, bindings) = case.freeze("history-capacity");
    assert!(case.cell.witnessed_admission_history(&case.queries[..2]).is_ok());
    assert!(matches!(case.observe(&dataset, &bindings).await, Err(Error::Cell(CellExecutionError::CapacityExceeded))));
    assert!(case.cell.witnessed_admission_history(&case.queries[..2]).is_ok());
    assert_eq!(case.calls, 32);
}

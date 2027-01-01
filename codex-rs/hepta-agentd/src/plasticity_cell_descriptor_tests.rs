use super::*;
use codex_hepta_neuron::*;

#[allow(dead_code, unused_imports)]
mod cell_fixture {
    use codex_hepta_neuron::*;
    use codex_hepta_types::Digest32;
    include!("../../hepta-neuron/src/cell_test_support.rs");
}
use cell_fixture::d;
use cell_fixture::id;

const CELL_AGENT: &str = "00000000-0000-4000-8000-000000000001";

fn retained_source() -> (
    tempfile::TempDir,
    CellSparseHistoryDescriptorV1,
    CellPlasticityActionV1,
) {
    let directory = tempfile::tempdir().expect("source directory");
    let journal_path = directory.path().join("cell.journal");
    let witness_path = directory.path().join("cell.witness");
    let create = |path: &Path| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(path)
            .expect("new fixture file")
    };
    let scope = JournalScope {
        scope_digest: d("cell-owner"),
        objective_digest: d("journal-owner"),
    };
    let generation = Generation::new(1).expect("generation");
    let witness = FileAnchorWitnessStore::open(create(&witness_path), scope, generation, 64)
        .expect("witness");
    let mut cell_scope = cell_fixture::scope("run1");
    cell_scope.agent_id = id(CELL_AGENT);
    let spec = CellJournalPartitionV1 {
        scope: cell_scope.clone(),
        definition: cell_fixture::definition(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    };
    let mut owner =
        CellOwnerJournalV1::open(create(&journal_path), witness, vec![spec.clone()], 64)
            .expect("owner");
    let mut first_input = cell_fixture::input("run1");
    first_input.scope = cell_scope.clone();
    let proposal = cell_fixture::proposal(&mut owner, first_input);
    let receipt = commit_cell_step(&mut owner, proposal, 13).expect("first action");
    let first = owner
        .witnessed_checkpoint(
            &receipt.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest,
        )
        .expect("first commit");
    let action = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: first.shared_frame_anchor,
        scope: receipt.scope,
        operation_id: receipt.operation_id,
        semantic_request_digest: receipt.semantic_request_digest,
    };
    let mut later = cell_fixture::input("run1");
    later.scope = cell_scope;
    later.operation_id = id("later-action");
    later.monotonic_micros = 20;
    let proposal = cell_fixture::proposal(&mut owner, later);
    commit_cell_step(&mut owner, proposal, 23).expect("later action");
    let expected = owner
        .witnessed_plasticity_action(&action)
        .expect("old action under latest head");
    drop(owner);
    let descriptor = CellSparseHistoryDescriptorV1 {
        schema: SourceSchema::SparseV1,
        owner_id: id("cell:owner"),
        journal_path,
        max_records: 64,
        witness: WitnessDescriptor {
            path: witness_path,
            scope,
            generation,
            max_records: 64,
            expected_head: expected.observed_current_head(),
        },
        partitions: vec![codec::Partition(spec)],
        action,
    };
    (directory, descriptor, expected)
}

fn source_bytes(source: &CellSparseHistoryDescriptorV1) -> (Vec<u8>, Vec<u8>) {
    (
        std::fs::read(&source.journal_path).expect("journal bytes"),
        std::fs::read(&source.witness.path).expect("witness bytes"),
    )
}

#[test]
fn json_roundtrip_reopens_original_owner_and_exact_old_action_without_inference() {
    let (_directory, descriptor, expected) = retained_source();
    let before = source_bytes(&descriptor);
    let bytes = serde_json::to_vec(&descriptor).expect("descriptor JSON");
    let decoded: CellSparseHistoryDescriptorV1 =
        serde_json::from_slice(&bytes).expect("typed source");
    let recovered = decoded
        .recover(&id(CELL_AGENT))
        .expect("recover original owner");
    assert_eq!(recovered.observation, expected);
    assert_eq!(recovered.query, descriptor.action);
    assert_eq!(
        recovered
            .owner
            .lock()
            .expect("owner")
            .witnessed_plasticity_action(&recovered.query)
            .expect("re-read original owner"),
        expected
    );
    // The original owner has finished; release its OS locks before path reads.
    drop(recovered);
    assert_eq!(source_bytes(&descriptor), before);
}

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_learning_artifacts::ArtifactKind;
use codex_hepta_learning_artifacts::ArtifactManifest;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_ndu::NduProjectionJournalV1;
use codex_hepta_ndu::NduProjectionKindV1;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_types::FixedQ32;
use std::sync::RwLock;

use super::super::cell_bootstrap::CellDynamicOwnerInputsV1;
use super::super::cell_bootstrap::open_cell_history;
use crate::PlasticityOwnerEvidenceKindV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::plasticity_owner_evidence::PlasticityDynamicSignalBindingV1;
use crate::plasticity_owner_evidence::plasticity_modulator_broadcast_digest_v1;
use crate::plasticity_owner_evidence::plasticity_modulator_digest_v1;
use crate::plasticity_owner_evidence::plasticity_parameter_signal_digest_v1;

fn dynamic_inputs<'a>(
    agent_id: &'a AgentId,
    action: &CellPlasticityActionV1,
) -> (CellDynamicOwnerInputsV1<'a>, PlasticityOwnerEvidenceQueryV1) {
    let values = vec![FixedQ32::ONE];
    let objective = action.objective_digest();
    let subject = action.action_subject_digest();
    let modulator =
        plasticity_modulator_digest_v1(objective, subject, &values).expect("independent modulator");
    let mut ndu = NduProjectionJournalV1::new();
    ndu.append_projection(
        NduProjectionKindV1::Utility,
        d("projection"),
        objective,
        subject,
        modulator,
    )
    .expect("NDU observation fixture");
    ndu.select_projection(d("selection"), objective, subject, modulator)
        .expect("NDU selects original action");
    let binding = PlasticityDynamicSignalBindingV1 {
        layer_id: id("layer:cell"),
        parameter_id: id("parameter:cell"),
        eligibility_index: 0,
        modulator_weights: values.clone(),
    };
    let broadcast = plasticity_modulator_broadcast_digest_v1(std::iter::once(&binding))
        .expect("broadcast policy");
    let mut artifacts = ArtifactRegistry::new();
    artifacts
        .append(ArtifactEvent::Register {
            event_id: id("broadcast:event"),
            manifest: ArtifactManifest {
                artifact_id: id("broadcast:artifact"),
                kind: ArtifactKind::Policy,
                generation: action.generation(),
                predecessor_id: None,
                content_digest: broadcast,
                objective_digest: objective,
                support_digest: d("support"),
                producer_id: id("broadcast:owner"),
                compatibility_digest: d("compatibility"),
                encoded_size_bytes: 32,
            },
        })
        .expect("independent artifact owner");
    let eligibility = FixedQ32::from_raw(
        action.eligibility().eligibility_q24()[0]
            .checked_mul(1_i64 << 8)
            .expect("exact Q24 to Q32"),
    );
    let rate = FixedQ32::from_raw(1_i64 << 20);
    let lower = FixedQ32::from_raw(-FixedQ32::ONE.raw());
    let upper = FixedQ32::ONE;
    let signal = plasticity_parameter_signal_digest_v1(
        &binding.layer_id,
        &binding.parameter_id,
        eligibility,
        FixedQ32::ONE,
        rate,
        lower,
        upper,
        action.eligibility_digest(),
        modulator,
        broadcast,
    )
    .expect("original action signal");
    let query = PlasticityOwnerEvidenceQueryV1 {
        kind: PlasticityOwnerEvidenceKindV1::ParameterSignal,
        evidence_digest: signal,
        objective_digest: objective,
        selected_artifact_digest: action.weights_digest(),
        artifact_registry_head_digest: artifacts.snapshot().head_digest,
        qualification_evidence_head_digest: d("ledger-head"),
        window: ProposalWindowV2 {
            window_id: id("window:cell"),
            window_digest: d("window"),
        },
        dataset_digest: d("dataset"),
        baseline_generation: action.generation(),
        layer_id: Some(binding.layer_id.clone()),
        parameter_id: Some(binding.parameter_id.clone()),
        signal_eligibility: Some(eligibility),
        signal_modulator: Some(FixedQ32::ONE),
        signal_learning_rate: Some(rate),
        signal_lower_bound: Some(lower),
        signal_upper_bound: Some(upper),
        now: 50,
    };
    (
        CellDynamicOwnerInputsV1 {
            agent_id,
            objective,
            subject,
            ndu_owner: id("ndu:owner"),
            ndu: Arc::new(RwLock::new(ndu)),
            modulators: values,
            artifacts,
            broadcast: id("broadcast:artifact"),
            bindings: vec![binding],
            observed_at: 40,
            expires_at: 60,
        },
        query,
    )
}

#[test]
fn json_bootstrap_cell_branch_resolves_original_parameter_signal_after_later_action() {
    let (_directory, descriptor, original) = retained_source();
    let bytes = source_bytes(&descriptor);
    let encoded = serde_json::to_vec(&descriptor).expect("source JSON");
    let decoded: CellSparseHistoryDescriptorV1 = serde_json::from_slice(&encoded).expect("decode");
    let agent = AgentId::parse(CELL_AGENT).expect("Agentd agent");
    let (inputs, query) = dynamic_inputs(&agent, &original);
    let resolver = open_cell_history(&decoded, inputs).expect("actual production Cell branch");
    let receipt = resolver
        .resolve(&query)
        .expect("original action parameter signal");
    assert_eq!(receipt.owner_id, *descriptor.owner_id());
    assert_eq!(
        receipt.owner_store_head_digest,
        original.observed_current_head().checkpoint_digest
    );
    let mut substituted = query.clone();
    substituted.signal_eligibility = Some(FixedQ32::from_raw(
        query
            .signal_eligibility
            .expect("original eligibility")
            .raw()
            + 1,
    ));
    assert!(resolver.resolve(&substituted).is_err());
    assert_eq!(decoded.paths().len(), 2);
    drop(resolver);
    assert_eq!(source_bytes(&descriptor), bytes);
}

#[test]
fn production_cell_bootstrap_rejects_agent_objective_subject_and_ndu_substitution() {
    for change in 0..4 {
        let (_directory, descriptor, original) = retained_source();
        let before = source_bytes(&descriptor);
        let agent = AgentId::parse(if change == 0 {
            "00000000-0000-4000-8000-000000000002"
        } else {
            CELL_AGENT
        })
        .expect("Agentd agent");
        let (mut inputs, _) = dynamic_inputs(&agent, &original);
        match change {
            0 => {}
            1 => inputs.objective = d("substituted-objective"),
            2 => inputs.subject = original.observed_current_head().checkpoint_digest,
            3 => inputs.ndu = Arc::new(RwLock::new(NduProjectionJournalV1::new())),
            _ => unreachable!(),
        }
        assert!(
            open_cell_history(&descriptor, inputs).is_err(),
            "case {change}"
        );
        assert_eq!(source_bytes(&descriptor), before, "case {change}");
    }
}

#[test]
fn descriptor_rejects_wrong_definition_witness_action_and_agent_without_rewriting_evidence() {
    for change in 0..4 {
        let (_directory, mut descriptor, expected) = retained_source();
        let before = source_bytes(&descriptor);
        let mut agent = id(CELL_AGENT);
        match change {
            0 => {
                descriptor.partitions[0].0.definition.runtime.weights_digest = d("changed-weights")
            }
            1 => descriptor.witness.expected_head.sequence += 1,
            2 => {
                descriptor.action.commit_frame_anchor.checkpoint_digest =
                    expected.eligibility().checkpoint_digest()
            }
            3 => agent = id("00000000-0000-4000-8000-000000000002"),
            _ => unreachable!(),
        }
        assert!(descriptor.recover(&agent).is_err(), "case {change}");
        assert_eq!(source_bytes(&descriptor), before, "case {change}");
    }
}

#[test]
fn descriptor_refuses_unknown_kernels_supplied_checkpoints_and_fresh_files() {
    let (_directory, descriptor, _) = retained_source();
    let original = serde_json::to_value(&descriptor).expect("source JSON");
    let mut changed = original.clone();
    changed["schema"] = serde_json::json!("hepta.agentd.cell-temporal-history.v2");
    assert!(serde_json::from_value::<CellSparseHistoryDescriptorV1>(changed).is_err());
    let mut changed = original.clone();
    changed["partitions"][0]["checkpoint"] = serde_json::json!([1, 2, 3]);
    assert!(serde_json::from_value::<CellSparseHistoryDescriptorV1>(changed).is_err());
    let mut changed = original;
    changed["partitions"][0]["definition"]["native"]["time_constant_micros"] =
        serde_json::json!(10);
    assert!(serde_json::from_value::<CellSparseHistoryDescriptorV1>(changed).is_err());

    let (_directory, descriptor, _) = retained_source();
    let before = std::fs::read(&descriptor.witness.path).expect("witness");
    std::fs::write(&descriptor.journal_path, []).expect("empty fixture journal");
    assert!(descriptor.recover(&id(CELL_AGENT)).is_err());
    assert_eq!(
        std::fs::read(&descriptor.journal_path).expect("empty journal"),
        Vec::<u8>::new()
    );
    assert_eq!(
        std::fs::read(&descriptor.witness.path).expect("witness"),
        before
    );
}

#[cfg(unix)]
#[test]
fn cell_source_rejects_journal_witness_hardlink_alias_before_recovery() {
    let (directory, mut descriptor, _) = retained_source();
    let alias = directory.path().join("witness-alias");
    std::fs::hard_link(&descriptor.journal_path, &alias).expect("alias");
    descriptor.witness.path = alias;
    let before = source_bytes(&descriptor);
    assert!(descriptor.recover(&id(CELL_AGENT)).is_err());
    assert_eq!(source_bytes(&descriptor), before);
}

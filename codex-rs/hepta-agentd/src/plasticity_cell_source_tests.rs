use super::*;
use codex_hepta_learning_artifacts::ArtifactEvent;
use codex_hepta_ndu::NduProjectionKindV1;
use codex_hepta_neuron::*;
use codex_hepta_plasticity::ProposalWindowV2;
use codex_hepta_types::Generation;
use tempfile::tempfile;

// Exercise the same public Cell lifecycle as the neuron journal tests. The
// recorded numerical model is a fixture, never external-outcome evidence.
#[allow(dead_code, unused_imports)]
mod cell_fixture {
    use codex_hepta_neuron::*;
    use codex_hepta_types::Digest32;
    include!("../../hepta-neuron/src/cell_test_support.rs");
}
use cell_fixture::d;
use cell_fixture::id;

type CellOwner = CellOwnerJournalV1<FileAnchorWitnessStore>;

fn original_action() -> (Arc<Mutex<CellOwner>>, CellHistoricalCheckpointQueryV1) {
    let definition = cell_fixture::definition();
    let witness = FileAnchorWitnessStore::open(
        tempfile().expect("independent witness file"),
        JournalScope {
            scope_digest: d("cell-owner"),
            objective_digest: d("journal-owner"),
        },
        definition.runtime.generation,
        64,
    )
    .expect("witness owner");
    let mut owner = CellOwnerJournalV1::open(
        tempfile().expect("cell journal file"),
        witness,
        vec![CellJournalPartitionV1 {
            scope: cell_fixture::scope("run1"),
            definition,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        64,
    )
    .expect("typed owner");
    let proposal = cell_fixture::proposal(&mut owner, cell_fixture::input("run1"));
    let receipt = commit_cell_step(&mut owner, proposal, 13).expect("original action");
    let committed = owner
        .witnessed_checkpoint(
            &receipt.scope,
            &receipt.operation_id,
            receipt.semantic_request_digest,
        )
        .expect("original action commit");
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: committed.shared_frame_anchor,
        scope: receipt.scope,
        operation_id: receipt.operation_id,
        semantic_request_digest: receipt.semantic_request_digest,
    };
    (Arc::new(Mutex::new(owner)), query)
}

fn resolver(
    owner: &Arc<Mutex<CellOwner>>,
    action_query: &CellHistoricalCheckpointQueryV1,
    substitute_subject: Option<Digest32>,
) -> Result<
    (
        PlasticityDynamicOwnerEvidenceResolverV1,
        PlasticityOwnerEvidenceQueryV1,
    ),
    PlasticityOwnerEvidenceErrorV1,
> {
    let action = owner
        .lock()
        .expect("original owner")
        .witnessed_plasticity_action(action_query)
        .expect("action observation");
    let subject = substitute_subject.unwrap_or(action.action_subject_digest());
    let values = vec![FixedQ32::ONE];
    let modulator = plasticity_modulator_digest_v1(action.objective_digest(), subject, &values)?;
    let mut ndu = NduProjectionJournalV1::new();
    ndu.append_projection(
        NduProjectionKindV1::Utility,
        d("projection"),
        action.objective_digest(),
        subject,
        modulator,
    )
    .expect("independent NDU fixture");
    ndu.select_projection(
        d("selection"),
        action.objective_digest(),
        subject,
        modulator,
    )
    .expect("select original action subject");
    let binding = PlasticityDynamicSignalBindingV1 {
        layer_id: id("layer:cell"),
        parameter_id: id("parameter:cell"),
        eligibility_index: 0,
        modulator_weights: values.clone(),
    };
    let broadcast = plasticity_modulator_broadcast_digest_v1(std::iter::once(&binding))?;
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
                objective_digest: action.objective_digest(),
                support_digest: d("support"),
                producer_id: id("broadcast:owner"),
                compatibility_digest: d("compatibility"),
                encoded_size_bytes: 32,
            },
        })
        .expect("broadcast artifact owner");
    let query = PlasticityOwnerEvidenceQueryV1 {
        kind: PlasticityOwnerEvidenceKindV1::Eligibility,
        evidence_digest: action.eligibility_digest(),
        objective_digest: action.objective_digest(),
        selected_artifact_digest: action.weights_digest(),
        artifact_registry_head_digest: artifacts.snapshot().head_digest,
        qualification_evidence_head_digest: d("ledger-head"),
        window: ProposalWindowV2 {
            window_id: id("window:cell"),
            window_digest: d("window"),
        },
        dataset_digest: d("dataset"),
        baseline_generation: action.generation(),
        layer_id: None,
        parameter_id: None,
        signal_eligibility: None,
        signal_modulator: None,
        signal_learning_rate: None,
        signal_lower_bound: None,
        signal_upper_bound: None,
        now: 50,
    };
    let resolver = PlasticityDynamicOwnerEvidenceResolverV1::new_with_cell_history(
        id("ndu:owner"),
        id("cell:owner"),
        Arc::new(RwLock::new(ndu)),
        values,
        Arc::clone(owner),
        action_query.clone(),
        artifacts,
        id("broadcast:artifact"),
        vec![binding],
        40,
        60,
    )?;
    Ok((resolver, query))
}

#[test]
fn real_resolver_keeps_original_cell_eligibility_after_later_work() {
    let (owner, original) = original_action();
    let (resolver, query) = resolver(&owner, &original, None).expect("typed resolver");
    let before = resolver.resolve(&query).expect("original eligibility");
    {
        let mut owner = owner.lock().expect("owner");
        let mut input = cell_fixture::input("run1");
        input.operation_id = id("later-action");
        input.monotonic_micros = 20;
        let proposal = cell_fixture::proposal(&mut *owner, input);
        commit_cell_step(&mut *owner, proposal, 23).expect("later real action");
    }
    let after = resolver
        .resolve(&query)
        .expect("original eligibility under live owner");
    assert_eq!(after.evidence_digest, before.evidence_digest);
    assert_eq!(
        after.selected_artifact_digest,
        before.selected_artifact_digest
    );
    assert_eq!(after.baseline_generation, before.baseline_generation);
    assert_ne!(
        after.owner_store_head_digest,
        before.owner_store_head_digest
    );

    let mut substituted = query.clone();
    substituted.evidence_digest = after.owner_store_head_digest;
    assert_eq!(
        resolver.resolve(&substituted),
        Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch)
    );
    let mut substituted = query.clone();
    substituted.selected_artifact_digest = d("different-weights");
    assert_eq!(
        resolver.resolve(&substituted),
        Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch)
    );
    let mut substituted = query.clone();
    substituted.baseline_generation = Generation::new(2).expect("generation");
    assert_eq!(
        resolver.resolve(&substituted),
        Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch)
    );

    owner
        .lock()
        .expect("owner")
        .reset_at_frontier(&original.scope, d("new-frontier"), 2)
        .expect("owner reset");
    assert_eq!(
        resolver.resolve(&query),
        Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch)
    );
}

#[test]
fn real_resolver_rejects_latest_shared_head_as_the_ndu_action_subject() {
    let (owner, original) = original_action();
    let head = owner
        .lock()
        .expect("owner")
        .witnessed_plasticity_action(&original)
        .expect("original action")
        .observed_current_head()
        .checkpoint_digest;
    assert!(matches!(
        resolver(&owner, &original, Some(head)),
        Err(PlasticityOwnerEvidenceErrorV1::ContextMismatch)
    ));
}

#[path = "plasticity_memory_source_tests.rs"]
mod memory_source;

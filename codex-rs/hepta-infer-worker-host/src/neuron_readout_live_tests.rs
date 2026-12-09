//! Real owner, file-backed neuron journal/witness and diagonal arithmetic.
//! The grant issuer, selector, resource facts and training provenance are fixtures.
use super::*;
use codex_hepta_neuron::CellInferenceReadbackPortV1;
use codex_hepta_neuron::DispatchedNeuronInferenceV1;
use codex_hepta_neuron::FileAnchorWitnessStore;
use codex_hepta_neuron::JournalScope;
use codex_hepta_neuron::NeuronInferenceControlPort;
use codex_hepta_neuron::NeuronRuntime;
use codex_hepta_neuron::NeuronRuntimeError;
use codex_hepta_neuron::NeuronTickInputV1;
use codex_hepta_neuron::canonical_feature_vector_digest_v1;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Mutex;
use std::time::Instant;

#[derive(Clone, Copy)]
enum When {
    Current,
    BeforeRead,
    AfterPreview,
}

fn private_file(path: &Path) -> File {
    OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(path)
        .expect("owned file")
}

fn runtime_and_input(
    n: &Fixture,
    store: &Path,
    name: &str,
) -> (NeuronRuntime<FileAnchorWitnessStore>, NeuronTickInputV1) {
    let tick = NeuronTickInputV1 {
        tick_id: n.plan.heads[0].request_id.clone(),
        subject_id: n.plan.snapshot.identity().subject_id.clone(),
        logical_sequence: 1,
        monotonic_time_micros: 1000,
        checkpoint_digest: Digest32::ZERO,
        input_feature_digest: canonical_feature_vector_digest_v1(n.plan.snapshot.features_q24()),
        feature_vector_q24: n.plan.snapshot.features_q24().to_vec(),
        objective_digest: digest("fixture-active-objective"),
        ndu_snapshot_digest: n.plan.snapshot.identity().ndu_snapshot_digest,
        body_generation: Some(1),
        modulator_digest: None,
    };
    // Independently encode the public test fixture principal. The real runtime
    // preflight checks the file's subject and objective against the actual tick.
    let principal = b"fixture-subject";
    assert_eq!(tick.subject_id.as_str().as_bytes(), principal);
    let mut bytes = b"hepta.neuron.subject-scope.v1".to_vec();
    bytes.extend_from_slice(&(principal.len() as u32).to_be_bytes());
    bytes.extend_from_slice(principal);
    let scope = JournalScope {
        scope_digest: Digest32::of_bytes(&bytes),
        objective_digest: tick.objective_digest,
    };
    let witness = FileAnchorWitnessStore::open(
        private_file(&store.join(format!("{name}.witness"))),
        scope,
        n.definition.runtime.generation,
        /*max_records*/ 8,
    )
    .expect("real independent witness");
    let runtime = NeuronRuntime::bootstrap(
        private_file(&store.join(format!("{name}.journal"))),
        n.definition.native.clone(),
        scope,
        /*max_records*/ 8,
        n.definition.runtime.clone(),
        witness,
    )
    .expect("real runtime");
    (runtime, tick)
}

fn runtime_at(
    n: &Fixture,
    store: &Path,
    name: &str,
) -> (
    NeuronRuntime<FileAnchorWitnessStore>,
    DispatchedNeuronInferenceV1,
) {
    let (mut runtime, tick) = runtime_and_input(n, store, name);
    let pending = runtime
        .begin_inference(tick, Instant::now() + Duration::from_secs(20))
        .expect("real preflight");
    let dispatched = runtime
        .mark_inference_dispatched(&pending)
        .expect("live attempt");
    (runtime, dispatched)
}

fn withdraw(owner: &Arc<Mutex<LearningArtifactOwnerService>>) {
    let mut owner = owner.lock().expect("same owner");
    let before = owner
        .current_registry_view(now_seconds())
        .expect("before CURRENT");
    let mut frontier = owner.withdrawal_registry().clone();
    frontier
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("after-real-completion"),
            dataset_digest: digest("fixture-declared-initial-dataset"),
            source_tombstone_digest: digest("fixture-source-tombstone"),
            authority_id: id("fixture-dataset-authority"),
            credential_chain_digest: digest("fixture-withdrawal-credential"),
            signing_key_digest: digest("fixture-withdrawal-key"),
            authority_epoch: 1,
            issued_at: now_seconds(),
        })
        .expect("real frontier record");
    owner
        .install_withdrawal_frontier(frontier)
        .expect("same owner withdrawal");
    let after = owner
        .current_registry_view(now_seconds())
        .expect("after CURRENT");
    assert_eq!(before.receipt(), after.receipt());
    assert_eq!(before.witness_digest(), after.witness_digest());
}

fn exercise(when: When, wrong_context: Option<&str>) {
    let case = Case::new(/*lifetime_seconds*/ 300);
    let (snap, payload) = case
        .publisher
        .files(&case.owner, &case.manifest)
        .expect("selected files");
    let mut numeric = case.numeric;
    let (runtime, mut dispatched) = runtime_at(&numeric, case._store.path(), "first");
    let mut runtime = Some(runtime);
    let (_other, foreign) = runtime_at(&numeric, case._store.path(), "second");
    let permit = dispatched
        .take_dispatch_permit()
        .expect("single owned permit");
    assert!(matches!(
        dispatched.take_dispatch_permit(),
        Err(NeuronRuntimeError::InferenceInFlight)
    ));
    assert_eq!(dispatched.feature_request(), foreign.feature_request());
    let request = permit.feature_request();
    let mut identity = numeric.plan.snapshot.identity().clone();
    identity.source_digest = request.input_digest;
    identity.scope_digest = permit.owner_scope_digest();
    match wrong_context {
        Some("subject") => identity.subject_id = id("different-principal"),
        Some("ndu") => identity.ndu_snapshot_digest = digest("different-ndu"),
        Some("scope") => identity.scope_digest = digest("different-scope"),
        Some("dropped") => drop(runtime.take()),
        None => {}
        _ => panic!("unknown case"),
    }
    numeric.plan = NeuronMicrobatchPlanV1::freeze(
        numeric.plan.worker_id.clone(),
        Arc::new(
            NeuronFrozenFeatureV1::freeze(identity, request.feature_vector_q24.clone())
                .expect("frozen actual feature"),
        ),
        numeric.plan.deadline_unix_ms,
        numeric.plan.heads.clone(),
    )
    .expect("typed valid plan");
    let owner = Arc::new(Mutex::new(case.owner));
    let (observer, calls) = numeric.observer(Observation::Success);
    let (dispatch, mut readback) = RegisteredCellDispatchV1::load_selected(
        Arc::clone(&owner),
        snap,
        payload,
        case.manifest,
        case.ancestors,
        case.selection,
        case.selector,
        &numeric.definition,
        observer,
    )
    .expect("original eligible readout");
    assert!(
        readback
            .read_dispatched_feature(&dispatched)
            .expect("pending live slot")
            .is_none()
    );
    assert!(readback.execute_feature(&request).is_err());
    let mut worker = numeric.worker();
    let result = dispatch.execute(
        permit,
        &mut worker,
        numeric.now,
        &numeric.plan,
        &numeric.signed(&numeric.plan),
        NeuronHostResourceSampleV1::default(),
    );
    if wrong_context.is_some() {
        assert!(matches!(
            result,
            Err(RegisteredCellReconstructionErrorV1::Admission(_))
        ));
        assert_eq!(calls.get(), (0, 0));
        assert_eq!(worker.metrics.recorded_sequence(), 0);
        return;
    }
    let terminal = result.expect("real numerical result with fsynced original terminal");
    assert_eq!(terminal.metric_sequence, 2);
    assert_eq!(calls.get(), (1, 1));
    assert!(readback.read_feature(&request).is_err());
    assert!(readback.read_dispatched_feature(&foreign).is_err());
    if matches!(when, When::BeforeRead) {
        withdraw(&owner);
    }
    let runtime = runtime.as_mut().expect("live original owner");
    let preview = runtime.finish_inference(&dispatched, &mut readback);
    match when {
        When::BeforeRead => {
            assert!(matches!(
                preview,
                Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
            ));
        }
        When::AfterPreview => {
            let prepared = preview.expect("current at preview");
            withdraw(&owner);
            assert!(matches!(
                runtime.commit_prepared(prepared),
                Err(NeuronRuntimeError::Model(NeuronModelError::Rejected))
            ));
        }
        When::Current => {
            let prepared = preview.expect("current preview");
            runtime
                .commit_prepared(prepared)
                .expect("real journal and witness commit");
        }
    }
    assert_eq!(
        runtime
            .current_anchor()
            .expect("actual durable journal frontier")
            .is_some(),
        matches!(when, When::Current)
    );
    assert_eq!(worker.metrics.recorded_sequence(), terminal.metric_sequence);
    assert_eq!(calls.get(), (1, 1));
}

#[test]
fn registered_live_receipt_reaches_current_neuron_checkpoint() {
    exercise(When::Current, None);
}
#[test]
fn registered_live_withdrawal_between_terminal_and_read_keeps_ack() {
    exercise(When::BeforeRead, None);
}
#[test]
fn registered_live_withdrawal_between_preview_and_commit_keeps_journal_empty() {
    exercise(When::AfterPreview, None);
}
#[test]
fn registered_live_foreign_subject_scope_or_ndu_rejects_before_claim() {
    for mismatch in ["subject", "scope", "ndu", "dropped"] {
        exercise(When::Current, Some(mismatch));
    }
}

/// Exercise the public product owner that permanently owns this readback
/// port. The composition retains the original host signing/selection fixture.
#[test]
fn configured_agentd_reads_the_sealed_worker_output_and_commits_once() {
    let case = Case::new(/*lifetime_seconds*/ 300);
    let (snapshot, payload) = case
        .publisher
        .files(&case.owner, &case.manifest)
        .expect("selected files");
    let mut numeric = case.numeric;
    let (runtime, tick) = runtime_and_input(&numeric, case._store.path(), "product");
    let (observer, calls) = numeric.observer(Observation::Success);
    let original = Arc::new(Mutex::new(case.owner));
    let (dispatch, readback) = RegisteredCellDispatchV1::load_selected(
        Arc::clone(&original),
        snapshot,
        payload,
        case.manifest,
        case.ancestors,
        case.selection,
        case.selector,
        &numeric.definition,
        observer,
    )
    .expect("selected live readback paired with its only writer");
    let mut owner = codex_hepta_agentd::AgentdNeuronOwner::new(runtime, readback);
    let pending = owner
        .begin_inference(tick, Instant::now() + Duration::from_secs(20))
        .expect("real product owner preflight");
    let mut dispatched = owner
        .mark_inference_dispatched(&pending)
        .expect("original owner dispatch handle");
    assert!(matches!(
        owner.finish_inference(&dispatched),
        Err(NeuronRuntimeError::InferenceReadbackPending)
    ));
    let permit = dispatched
        .take_dispatch_permit()
        .expect("one external operation");
    let request = permit.feature_request();
    let mut identity = numeric.plan.snapshot.identity().clone();
    identity.source_digest = request.input_digest;
    identity.scope_digest = permit.owner_scope_digest();
    numeric.plan = NeuronMicrobatchPlanV1::freeze(
        numeric.plan.worker_id.clone(),
        Arc::new(
            NeuronFrozenFeatureV1::freeze(identity, request.feature_vector_q24)
                .expect("original features"),
        ),
        numeric.plan.deadline_unix_ms,
        numeric.plan.heads.clone(),
    )
    .expect("original worker reservation and scope");
    let mut worker = numeric.worker();
    let ack = dispatch
        .execute(
            permit,
            &mut worker,
            numeric.now,
            &numeric.plan,
            &numeric.signed(&numeric.plan),
            NeuronHostResourceSampleV1::default(),
        )
        .expect("real original terminal");
    let held = original
        .try_lock()
        .expect("fixture holds the same artifact owner");
    assert!(matches!(
        owner.finish_inference(&dispatched),
        Err(NeuronRuntimeError::Model(NeuronModelError::Unavailable))
    ));
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(worker.metrics.recorded_sequence(), ack.metric_sequence);
    drop(held);
    let prepared = owner
        .finish_inference(&dispatched)
        .expect("private configured port read the authentic terminal");
    let checkpoint = prepared.checkpoint().digest();
    let committed = owner
        .commit_prepared(prepared)
        .expect("product owner rechecks artifact and commits");
    assert_eq!(committed.tick.checkpoint_after, checkpoint);
    assert_eq!(
        owner
            .runtime()
            .current_anchor()
            .expect("actual journal")
            .expect("one checkpoint")
            .checkpoint_digest,
        checkpoint
    );
    assert_eq!(calls.get(), (1, 1));
    assert_eq!(ack.metric_sequence, worker.metrics.recorded_sequence());
    assert_eq!(ack.metric_sequence, 2);
}

#[path = "neuron_readout_withdrawal_tests.rs"]
mod terminal_withdrawal;

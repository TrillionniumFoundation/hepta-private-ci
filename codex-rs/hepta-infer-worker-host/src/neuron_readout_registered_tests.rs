use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SystemAuthorityClock;
use codex_hepta_learning_artifacts::*;
use codex_hepta_neuron::CellReadoutArtifactV1;
use codex_hepta_neuron::CellReadoutHostObservationV1;
use codex_hepta_neuron::CellReadoutHostObserverV1;
use codex_hepta_neuron::CellReadoutLineageV1;
use codex_hepta_neuron::NeuronModelError;
use codex_hepta_neuron::NeuronModelRequestV1;
use codex_hepta_neuron::cell_readout_reconstruction_manifest_v1;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;

use super::support::Fixture;
use super::support::Observation;
use super::support::Q;
use super::support::digest;
use super::support::id;
use crate::neuron_microbatch::*;

#[path = "neuron_readout_registered_owner_tests.rs"]
mod owner;

fn now_seconds() -> u64 {
    crate::neuron_microbatch::system_unix_ms().expect("actual system clock") / 1000
}

struct Case {
    _store: tempfile::TempDir,
    numeric: Fixture,
    publisher: owner::Publisher,
    owner: LearningArtifactOwnerService,
    manifest: ValidatedArtifactManifestV2,
    ancestors: Vec<ValidatedArtifactManifestV2>,
    selection: SignedArtifactSelectionV1,
    selector: Arc<ArtifactSelectionVerifierV1>,
}

impl Case {
    fn new(lifetime_seconds: u64) -> Self {
        let store = tempfile::tempdir().expect("isolated actual owner store");
        let numeric = Fixture::new();
        let now = now_seconds();
        let publisher =
            owner::Publisher::new(store.path().to_path_buf(), now).expect("fixture trust");
        let mut owner =
            LearningArtifactOwnerService::open(publisher.config.clone()).expect("real owner");
        let artifact = CellReadoutArtifactV1::from_bytes(
            &numeric.payload,
            numeric.definition.runtime.head_digest,
        )
        .expect("canonical original payload");
        let manifest = cell_reconstruction_artifact_manifest_v1(
            &numeric.definition,
            &artifact,
            CellReconstructionArtifactProfileV1 {
                artifact_id: id("declared-readout-genesis"),
                producer_id: publisher.config.writer_lease.producer_id.clone(),
                training_code_digest: digest("fixture-declared-code"),
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: vec![digest("fixture-declared-initial-dataset")],
                created_at: now,
                expires_at: now + lifetime_seconds,
            },
            &[],
            now,
        )
        .expect("typed declaration, not training evidence");
        owner
            .publish(
                publisher
                    .request(&owner, &manifest, &numeric.payload)
                    .expect("independent fixture writer request"),
            )
            .expect("actual publication");
        let (selection, selector) = publisher
            .selection(&owner, &manifest, now + 600)
            .expect("independent fixture selection");
        Self {
            _store: store,
            numeric,
            publisher,
            owner,
            manifest,
            ancestors: Vec::new(),
            selection,
            selector,
        }
    }

    fn reader<O: CellReadoutHostObserverV1>(
        &self,
        observer: O,
    ) -> Result<RegisteredCellReconstructionWorkerV1<O>, Box<dyn std::error::Error + Send + Sync>>
    {
        let (snapshot, payload) = self.publisher.files(&self.owner, &self.manifest)?;
        RegisteredCellReconstructionWorkerV1::load_selected(
            &self.owner,
            snapshot,
            payload,
            self.manifest.clone(),
            self.ancestors.clone(),
            self.selection.clone(),
            Arc::clone(&self.selector),
            &self.numeric.definition,
            observer,
        )
    }

    // An explicit lineage mechanism fixture, not a claimed training completion.
    fn inherit(&mut self) {
        let mut artifact = CellReadoutArtifactV1::from_bytes(
            &self.numeric.payload,
            self.numeric.definition.runtime.head_digest,
        )
        .expect("parent payload");
        artifact.generation += 1;
        artifact.lineage = Some(CellReadoutLineageV1 {
            parent: self.numeric.definition.runtime.head_digest.into_array(),
            dataset: digest("fixture-declared-child-dataset").into_array(),
            profile: digest("fixture-declared-fit-profile").into_array(),
            parameter_mask: digest("fixture-declared-parameter-mask").into_array(),
        });
        self.numeric.payload = artifact.to_bytes().expect("canonical child fixture");
        let definition = &mut self.numeric.definition;
        let generation = Generation::new(artifact.generation).expect("child generation");
        let content = artifact.digest().expect("child digest");
        definition.native.generation = generation;
        definition.native.model_digest = content;
        definition.runtime.generation = generation;
        definition.runtime.head_digest = content;
        definition.runtime.weights_digest = content;
        definition.runtime.model_manifest_digest =
            cell_readout_reconstruction_manifest_v1(&artifact).expect("child mapping");
        definition.runtime.native_config_digest =
            definition.native.digest().expect("native config");
        definition.runtime.calibration.generation = generation;
        let mut identity = self.numeric.plan.snapshot.identity().clone();
        identity.generation = generation;
        let mut heads = self.numeric.plan.heads.clone();
        heads[0].head_digest = content;
        self.numeric.plan = NeuronMicrobatchPlanV1::freeze(
            self.numeric.plan.worker_id.clone(),
            Arc::new(
                NeuronFrozenFeatureV1::freeze(
                    identity,
                    self.numeric.plan.snapshot.features_q24().to_vec(),
                )
                .expect("child snapshot"),
            ),
            self.numeric.plan.deadline_unix_ms,
            heads,
        )
        .expect("child plan");
        self.ancestors = vec![self.manifest.clone()];
        let now = now_seconds();
        self.manifest = cell_reconstruction_artifact_manifest_v1(
            definition,
            &artifact,
            CellReconstructionArtifactProfileV1 {
                artifact_id: id("declared-readout-child"),
                producer_id: self.publisher.config.writer_lease.producer_id.clone(),
                training_code_digest: digest("fixture-declared-child-code"),
                provenance_mode: ProvenanceModeV1::DatasetDerived,
                source_dataset_digests: Vec::new(),
                created_at: now,
                expires_at: now + 300,
            },
            &self.ancestors,
            now,
        )
        .expect("complete declared ancestry");
        self.owner
            .publish(
                self.publisher
                    .request(&self.owner, &self.manifest, &self.numeric.payload)
                    .expect("child request"),
            )
            .expect("actual child publication");
        (self.selection, self.selector) = self
            .publisher
            .selection(&self.owner, &self.manifest, now + 600)
            .expect("child selection");
    }
}

#[test]
fn registered_readout_cold_owner_load_and_existing_replay_fence() {
    let lifetime_seconds = 300;
    let mut case = Case::new(lifetime_seconds);
    let mut worker = case.numeric.worker();
    let (observer, warm_calls) = case.numeric.observer(Observation::Success);
    let mut model = case.reader(observer).expect("selected live reader");
    let signed = case.numeric.signed(&case.numeric.plan);
    let warm = model
        .execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &case.numeric.plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("actual authorized readout");
    assert_eq!(warm_calls.get(), (1, 1));
    drop(model);
    drop(worker);
    drop(case.owner);
    let mut config = case.publisher.config.clone();
    config.now = now_seconds();
    case.owner = LearningArtifactOwnerService::open(config).expect("cold original owner files");
    let mut worker = case.numeric.worker();
    let (observer, replay_calls) = case.numeric.observer(Observation::Success);
    let mut replay = case.reader(observer).expect("cold selected bytes");
    assert!(matches!(
        replay.execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &case.numeric.plan,
            &signed,
            NeuronHostResourceSampleV1::default()
        ),
        Err(RegisteredCellReconstructionErrorV1::Worker(
            NeuronMicrobatchErrorV1::PlanReplayed
        ))
    ));
    assert_eq!(replay_calls.get(), (0, 0));
    let mut heads = case.numeric.plan.heads.clone();
    heads[0].request_id = id("cold-new-request");
    heads[0].reservation_id = id("cold-new-reservation");
    let plan = NeuronMicrobatchPlanV1::freeze(
        case.numeric.plan.worker_id.clone(),
        Arc::clone(&case.numeric.plan.snapshot),
        case.numeric.plan.deadline_unix_ms,
        heads,
    )
    .expect("distinct cold invocation");
    let mut signed = case.numeric.signed(&plan);
    signed.grant.nonce = [83; 32];
    signed.grant.grant_id = "cold-new-grant".into();
    signed.signature = case
        .numeric
        .signing
        .sign(&signed.grant.signing_bytes().expect("binding"))
        .to_bytes()
        .to_vec();
    let (observer, cold_calls) = case.numeric.observer(Observation::Success);
    let mut cold = case.reader(observer).expect("fresh cold reader");
    let result = cold
        .execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &plan,
            &signed,
            NeuronHostResourceSampleV1::default(),
        )
        .expect("actual cold numerical use");
    assert_eq!(
        result.feature_receipt.drive_q24,
        warm.feature_receipt.drive_q24
    );
    assert_eq!(
        result.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(result.execution.metric_sequence, 4);
    assert_eq!(cold_calls.get(), (1, 1));
    assert!(!result.feature_receipt.authority.grants_any());
    println!(
        "C2 numerical calls: warm={:?} cold={:?} replay={:?}",
        warm_calls.get(),
        cold_calls.get(),
        replay_calls.get()
    );
}

#[test]
fn registered_readout_rejects_signed_but_wrong_typed_interpretations() {
    let lifetime_seconds = 300;
    for variant in 0..5 {
        let mut case = Case::new(lifetime_seconds);
        if variant != 0 {
            case.inherit();
        }
        let mut value = case.manifest.manifest.clone();
        value.artifact_id = id("wrong-typed-declaration");
        match variant {
            0 => value.objective_class_digest = digest("wrong-target"),
            1 => value.schema_profile_digest = digest("wrong-schema"),
            2 => value.normalization_digest = digest("wrong-normalizer"),
            3 => value.compatibility_digest = digest("wrong-definition"),
            4 => value.source_dataset_digests = vec![digest("omits-inherited-datasets")],
            _ => unreachable!(),
        }
        case.manifest = validate_artifact_manifest_v2(value, now_seconds())
            .expect("generic V2 accepts this signed declaration");
        case.owner
            .publish(
                case.publisher
                    .request(&case.owner, &case.manifest, &case.numeric.payload)
                    .expect("generic publication request"),
            )
            .expect("real owner publication");
        (case.selection, case.selector) = case
            .publisher
            .selection(&case.owner, &case.manifest, now_seconds() + 600)
            .expect("independent fixture selects that actual record");
        let (observer, calls) = case.numeric.observer(Observation::Success);
        assert!(case.reader(observer).is_err(), "typed variant {variant}");
        assert_eq!(calls.get(), (0, 0));
    }
    let mut case = Case::new(lifetime_seconds);
    case.inherit();
    case.ancestors.clear();
    let (observer, calls) = case.numeric.observer(Observation::Success);
    assert!(case.reader(observer).is_err());
    assert_eq!(calls.get(), (0, 0));
}

#[test]
fn registered_readout_withdrawal_refuses_even_with_identical_current() {
    let lifetime_seconds = 300;
    for inherited in [false, true] {
        let mut case = Case::new(lifetime_seconds);
        if inherited {
            case.inherit();
        }
        let (observer, calls) = case.numeric.observer(Observation::Success);
        let mut model = case.reader(observer).expect("initially current reader");
        let before = case
            .owner
            .current_registry_view(now_seconds())
            .expect("original current");
        let mut withdrawals = case.owner.withdrawal_registry().clone();
        withdrawals
            .append(DatasetWithdrawalNoticeV1 {
                notice_id: id("withdraw-declared-initial-dataset"),
                dataset_digest: digest("fixture-declared-initial-dataset"),
                source_tombstone_digest: digest("fixture-source-tombstone"),
                authority_id: id("fixture-dataset-authority"),
                credential_chain_digest: digest("fixture-withdrawal-credential"),
                signing_key_digest: digest("fixture-withdrawal-key"),
                authority_epoch: 1,
                issued_at: now_seconds(),
            })
            .expect("actual withdrawal record");
        case.owner
            .install_withdrawal_frontier(withdrawals)
            .expect("actual owner frontier");
        let after = case
            .owner
            .current_registry_view(now_seconds())
            .expect("same registry current");
        assert_eq!(before.receipt(), after.receipt());
        assert_eq!(before.witness_digest(), after.witness_digest());
        let mut worker = case.numeric.worker();
        let error = model
            .execute_authorized(
                &case.owner,
                &mut worker,
                case.numeric.now,
                &case.numeric.plan,
                &case.numeric.signed(&case.numeric.plan),
                NeuronHostResourceSampleV1::default(),
            )
            .expect_err("withdrawal must refuse");
        assert!(error.to_string().contains("WithdrawnDataset"));
        let closed = model
            .execute_authorized(
                &case.owner,
                &mut worker,
                case.numeric.now,
                &case.numeric.plan,
                &case.numeric.signed(&case.numeric.plan),
                NeuronHostResourceSampleV1::default(),
            )
            .expect_err("closed after rejection");
        assert!(closed.to_string().contains("reader is closed"));
        assert_eq!(calls.get(), (0, 0));
        assert_eq!(worker.metrics.recorded_sequence(), 0);
    }
}

fn sleep_past(expiry_seconds: u64) {
    let until_ms = (expiry_seconds + 1) * 1000 + 20;
    let now_ms = crate::neuron_microbatch::system_unix_ms().expect("real system clock");
    if now_ms < until_ms {
        std::thread::sleep(Duration::from_millis(until_ms - now_ms));
    }
    assert!(now_seconds() > expiry_seconds);
}

#[test]
fn registered_readout_selector_mismatch_and_expiry_never_call_model() {
    let lifetime_seconds = 300;
    let mut case = Case::new(lifetime_seconds);
    let correct = case.selection.clone();
    case.selection.artifact_id = id("wrong-selected-model");
    let (observer, mismatch_calls) = case.numeric.observer(Observation::Success);
    assert!(case.reader(observer).is_err());
    assert_eq!(mismatch_calls.get(), (0, 0));
    case.selection = correct;
    let expiry = now_seconds() + 2;
    (case.selection, case.selector) = case
        .publisher
        .selection(&case.owner, &case.manifest, expiry)
        .expect("initially live short selection");
    let (observer, calls) = case.numeric.observer(Observation::Success);
    let mut model = case.reader(observer).expect("initially selected");
    sleep_past(expiry);
    let mut worker = case.numeric.worker();
    assert!(matches!(
        model.execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &case.numeric.plan,
            &case.numeric.signed(&case.numeric.plan),
            NeuronHostResourceSampleV1::default()
        ),
        Err(RegisteredCellReconstructionErrorV1::Admission(_))
    ));
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 0);
}

struct DelayingRealClock {
    armed: AtomicBool,
    until_seconds: AtomicU64,
}
impl AuthorityClock for DelayingRealClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        if self.armed.swap(/* val */ false, Ordering::SeqCst) {
            sleep_past(self.until_seconds.load(Ordering::SeqCst));
        }
        SystemAuthorityClock.now_unix_ms()
    }
}

#[test]
fn registered_readout_rechecks_actual_time_after_claim_wait() {
    let lifetime_seconds = 8;
    let mut case = Case::new(lifetime_seconds);
    let expiry = case.manifest.manifest.expires_at;
    let initially_armed = false;
    let clock = Arc::new(DelayingRealClock {
        armed: AtomicBool::new(initially_armed),
        until_seconds: AtomicU64::new(expiry),
    });
    let authority_root = tempfile::tempdir().expect("separate original authority store");
    case.numeric.authority = FinalUseAuthority::open_state_dir_with_clock(
        authority_root.path(),
        "fixture-reconstruction-issuer".into(),
        case.numeric.signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
        clock.clone(),
    )
    .expect("actual authority with delaying real clock");
    let (observer, calls) = case.numeric.observer(Observation::Success);
    let mut model = case.reader(observer).expect("valid before claim wait");
    let mut worker = case.numeric.worker();
    clock.armed.store(/* val */ true, Ordering::SeqCst);
    let error = model
        .execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &case.numeric.plan,
            &case.numeric.signed(&case.numeric.plan),
            NeuronHostResourceSampleV1::default(),
        )
        .expect_err("expired inside actual dispatch");
    assert!(matches!(
        error,
        RegisteredCellReconstructionErrorV1::DispatchRejected { .. }
    ));
    assert!(error.to_string().contains("ManifestTimeWindow"));
    assert_eq!(calls.get(), (0, 0));
    assert_eq!(worker.metrics.recorded_sequence(), 1);
    assert!(worker.poisoned);
    drop(worker);
    assert_eq!(case.numeric.worker().metrics.recorded_sequence(), 1);
    println!(
        "C2 claim wait crossed expiry={expiry}, now={}, calls={:?}, durable intent=1",
        now_seconds(),
        calls.get()
    );
}

struct DelayingObserver<O> {
    inner: O,
    expiry_seconds: u64,
}
impl<O: CellReadoutHostObserverV1> CellReadoutHostObserverV1 for DelayingObserver<O> {
    fn begin(&mut self, request: &NeuronModelRequestV1) -> Result<(), NeuronModelError> {
        self.inner.begin(request)
    }
    fn finish(
        &mut self,
        request: &NeuronModelRequestV1,
    ) -> Result<CellReadoutHostObservationV1, NeuronModelError> {
        sleep_past(self.expiry_seconds);
        self.inner.finish(request)
    }
}

#[test]
fn registered_readout_postcheck_keeps_completed_terminal_acknowledgement() {
    let lifetime_seconds = 8;
    let case = Case::new(lifetime_seconds);
    let (inner, calls) = case.numeric.observer(Observation::Success);
    let observer = DelayingObserver {
        inner,
        expiry_seconds: case.manifest.manifest.expires_at,
    };
    let mut model = case.reader(observer).expect("initially valid reader");
    let mut worker = case.numeric.worker();
    let error = model
        .execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &case.numeric.plan,
            &case.numeric.signed(&case.numeric.plan),
            NeuronHostResourceSampleV1::default(),
        )
        .expect_err("completed but no longer current");
    let RegisteredCellReconstructionErrorV1::CompletedUnavailable {
        historical_execution,
        cause,
    } = error
    else {
        panic!("must retain actual completed acknowledgement")
    };
    assert!(cause.to_string().contains("ManifestTimeWindow"));
    assert_eq!(
        historical_execution.feature_receipt.prediction_q24,
        vec![Q / 2, Q / 2, Q / 2, 0, -Q / 4]
    );
    assert_eq!(historical_execution.execution.metric_sequence, 2);
    assert_eq!(worker.metrics.recorded_sequence(), 2);
    assert!(!historical_execution.feature_receipt.authority.grants_any());
    let error = model
        .execute_authorized(
            &case.owner,
            &mut worker,
            case.numeric.now,
            &case.numeric.plan,
            &case.numeric.signed(&case.numeric.plan),
            NeuronHostResourceSampleV1::default(),
        )
        .expect_err("reader stays closed");
    assert!(error.to_string().contains("reader is closed"));
    assert_eq!(calls.get(), (1, 1));
    println!(
        "C2 postcheck refused after actual calls={:?}, terminal sequence={}",
        calls.get(),
        historical_execution.execution.metric_sequence
    );
}

#[path = "neuron_readout_live_tests.rs"]
mod live;

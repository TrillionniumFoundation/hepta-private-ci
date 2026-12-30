//! Engineering tests with explicit fixture keys and observations. Actual owner
//! ledgers, fitting, publication, sealed selection and ordinary SQLite reads run;
//! no fixture metric is evidence of independent users or improved task utility.

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_artifacts::PinnedCandidateSpec;
use codex_hepta_learning_artifacts::VerifiedCurrentRegistryViewV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SourceDraft;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;

use super::fixture::Fixture;
use super::fixture::now_ms;
use super::owners::digest;
use crate::CognitiveAdmissionCurrentV1;
use crate::CognitiveContextItem;
use crate::CognitiveRankerEvaluationOwnerV1;
use crate::CurrentCognitiveAdmissionV1;
use crate::CurrentCognitiveRegistry;
use crate::PinnedCognitiveRanker;
use crate::cognitive_action_id;
use crate::cognitive_sensor_id;

struct Registry(Arc<Fixture>);
impl CurrentCognitiveRegistry for Registry {
    fn current(&self) -> Result<VerifiedCurrentRegistryViewV1, String> {
        self.0
            .owner
            .current_registry_view(now_ms())
            .map_err(|error| error.to_string())
    }
}

struct Admission {
    verifier: Mutex<Option<Arc<LearningEvidenceVerifierV1>>>,
    now: AtomicU64,
}
impl Admission {
    fn new(f: &Fixture) -> Arc<Self> {
        Arc::new(Self {
            verifier: Mutex::new(Some(Arc::clone(&f.sign_b.verifier))),
            now: AtomicU64::new(super::super::now_pair().expect("clock").1),
        })
    }
}
impl CurrentCognitiveAdmissionV1 for Admission {
    fn current(&self) -> Result<CognitiveAdmissionCurrentV1, String> {
        Ok(CognitiveAdmissionCurrentV1 {
            verifier: self
                .verifier
                .lock()
                .expect("trust lock")
                .clone()
                .ok_or("current learning trust unavailable")?,
            now: self.now.load(Ordering::SeqCst),
        })
    }
}

fn owner() -> AgentId {
    AgentId::parse("00000000-0000-4000-8000-000000000119").expect("owner")
}

fn pins(f: &Fixture) -> (PinnedCandidateSpec, TabularPayloadPinV1) {
    let artifact = f.request.candidate.artifact();
    let view = f
        .owner
        .current_registry_view(now_ms())
        .expect("owner CURRENT");
    (
        PinnedCandidateSpec {
            registry_receipt: view.receipt(),
            manifest: view
                .registry()
                .manifest(&artifact.artifact_id)
                .expect("published manifest")
                .clone(),
        },
        TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(
                &encode_tabular_payload_v1(artifact).expect("payload"),
            ),
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        },
    )
}

fn evaluation_owner(f: &Fixture) -> Arc<CognitiveRankerEvaluationOwnerV1> {
    Arc::new(
        CognitiveRankerEvaluationOwnerV1::new(
            Arc::clone(&f.b),
            f.request.evaluation_dataset.clone(),
        )
        .expect("bounded actual evaluation owner"),
    )
}

fn load(
    f: &Arc<Fixture>,
    admission: &Arc<Admission>,
    selected: PinnedCandidateSpec,
    pin: TabularPayloadPinV1,
) -> Result<PinnedCognitiveRanker, String> {
    let (snapshot, payload) = f.files();
    PinnedCognitiveRanker::load_evaluated(
        owner(),
        2,
        snapshot,
        payload,
        selected,
        pin,
        Arc::new(Registry(Arc::clone(f))),
        &f.request.selection,
        admission.clone(),
        evaluation_owner(f),
    )
}

async fn memory() -> (tempfile::TempDir, CognitiveStore, Vec<CognitiveContextItem>) {
    let directory = tempfile::tempdir().expect("Memory root");
    let fleet = directory
        .path()
        .canonicalize()
        .expect("canonical root")
        .join("fleet");
    std::fs::create_dir(&fleet).expect("Fleet directory");
    let layout = HeptaFleetRoot::parse(fleet)
        .expect("Fleet root")
        .layout()
        .agent(&owner());
    let store = CognitiveStore::open(&layout).await.expect("SQLite owner");
    let access = CognitiveAccess::agent_private(owner());
    let scope = CognitiveScope::AgentPrivate;
    let citation = store
        .append_source(
            &access,
            &SourceDraft {
                scope: scope.clone(),
                kind: LedgerSourceKind::ExplicitMemoryDirective,
                event_key: "ranker-admission-source".to_owned(),
                content: b"verified lemon descriptions".to_vec(),
                observed_at_unix_seconds: 100,
            },
        )
        .await
        .expect("source");
    for name in ["alpha", "beta"] {
        store
            .remember_memory(
                &access,
                &MemoryDraft {
                    stable_key: name.to_owned(),
                    revision: MemoryRevisionDraft {
                        scope: scope.clone(),
                        content: format!("verified lemon orchard {name}"),
                        verification: MemoryVerification::Verified,
                        lifecycle: MemoryLifecycleState::Active,
                        valid_from_unix_seconds: 100,
                        valid_to_unix_seconds: None,
                        citations: vec![citation.clone()],
                    },
                },
            )
            .await
            .expect("memory");
    }
    let baseline = crate::cognitive_context::read(&store, &owner(), 2, "lemon", 4, None)
        .await
        .expect("ordinary baseline read");
    assert_eq!(baseline.items.len(), 2);
    (directory, store, baseline.items)
}

async fn ranking_fixture(items: &[CognitiveContextItem]) -> Arc<Fixture> {
    Arc::new(
        Fixture::with_training_ids(
            cognitive_sensor_id("lemon").expect("query"),
            [
                cognitive_action_id(&items[1]).expect("higher-valued action"),
                cognitive_action_id(&items[0]).expect("lower-valued action"),
            ],
        )
        .await,
    )
}

#[tokio::test]
async fn signed_selection_reaches_ordinary_read_and_exact_successor_cold_reload() {
    let (_root, store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let admission = Admission::new(&f);
    let (selected, pin) = pins(&f);
    assert_ne!(
        pin.artifact_digest, pin.payload_digest,
        "different identity domains"
    );
    assert_ne!(
        pin.dataset_digest,
        f.request.selection.receipt().dataset_digest,
        "training and held-out evaluation are distinct owner datasets"
    );
    assert_eq!(
        selected.manifest.support_digest,
        f.request
            .original_publication
            .admission
            .validated_manifest
            .manifest_digest,
        "V2 registry support binds the validated manifest closure"
    );
    let before = encode_tabular_payload_v1(f.request.candidate.artifact()).expect("bytes");
    let ranker =
        Arc::new(load(&f, &admission, selected.clone(), pin.clone()).expect("evaluated loader"));
    let first = crate::cognitive_context::read(&store, &owner(), 2, "lemon", 1, Some(&ranker))
        .await
        .expect("ordinary selected read");
    assert_eq!(first.items, vec![items[1].clone()]);
    // Ordinary read ranks admitted items, then authenticates the policy with
    // the existing empty-item rank probe in cognitive_context.rs.
    assert_eq!(ranker.metrics().rankings_applied, 2);
    drop(ranker);
    // Reopen the same durable publication files, not retained decoded weights.
    let ranker = Arc::new(load(&f, &admission, selected, pin).expect("successor cold reload"));
    let second = crate::cognitive_context::read(&store, &owner(), 2, "lemon", 1, Some(&ranker))
        .await
        .expect("reloaded ordinary selected read");
    assert_eq!(second.items, first.items);
    assert_eq!(
        ranker.metrics().rankings_applied,
        2,
        "fresh cache performs the same read and policy probe"
    );
    assert!(
        ranker.require_identity(&owner(), 1).is_err(),
        "predecessor generation stays fenced"
    );
    assert_eq!(
        encode_tabular_payload_v1(f.request.candidate.artifact()).expect("bytes"),
        before
    );
}

#[tokio::test]
async fn evaluated_loader_rejects_canonical_bytes_and_training_pin_substitution() {
    let f = Arc::new(Fixture::new().await);
    let admission = Admission::new(&f);
    let (selected, pin) = pins(&f);
    let mut wrong = pin.clone();
    wrong.artifact_digest = pin.payload_digest;
    assert!(load(&f, &admission, selected.clone(), wrong).is_err());
    let mut wrong = pin.clone();
    wrong.payload_digest = pin.artifact_digest;
    assert!(load(&f, &admission, selected.clone(), wrong).is_err());
    let mut wrong = pin.clone();
    wrong.dataset_digest = f.request.selection.receipt().dataset_digest;
    assert!(load(&f, &admission, selected.clone(), wrong).is_err());
    let mut wrong = pin.clone();
    wrong.objective_digest = digest("different objective");
    assert!(load(&f, &admission, selected.clone(), wrong).is_err());
    load(&f, &admission, selected, pin).expect("unchanged exact bindings accepted");
}

#[tokio::test]
async fn evaluated_loader_rejects_expired_or_unavailable_independent_authority() {
    let f = Arc::new(Fixture::new().await);
    let admission = Admission::new(&f);
    let at_admission = admission.now.load(Ordering::SeqCst);
    let (selected, pin) = pins(&f);
    admission
        .now
        .store(f.sign_b.now + 300_000_001, Ordering::SeqCst);
    assert!(load(&f, &admission, selected.clone(), pin.clone()).is_err());
    admission.now.store(at_admission, Ordering::SeqCst);
    *admission.verifier.lock().expect("trust lock") = None;
    assert!(load(&f, &admission, selected, pin).is_err());
}

#[tokio::test]
async fn current_trust_change_closes_ranker_before_reordering_and_cache_cannot_revive() {
    let (_root, _store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let admission = Admission::new(&f);
    let (selected, pin) = pins(&f);
    let ranker = load(&f, &admission, selected, pin).expect("evaluated loader");
    *admission.verifier.lock().expect("trust lock") = Some(Arc::clone(&f.sign_a.verifier));
    let mut output = items.clone();
    assert!(ranker.rank(&owner(), 2, "lemon", &mut output).is_err());
    assert_eq!(output, items);
    assert_eq!(ranker.metrics().revalidation_failures, 1);
    *admission.verifier.lock().expect("trust lock") = Some(Arc::clone(&f.sign_b.verifier));
    assert!(
        ranker.rank(&owner(), 2, "lemon", &mut output).is_err(),
        "closed cache needs explicit reload"
    );
    assert_eq!(ranker.metrics().rankings_applied, 0);
}

#[tokio::test]
async fn selection_expiry_between_ordinary_read_and_final_use_closes_cache() {
    let (_root, store, items) = memory().await;
    let f = ranking_fixture(&items).await;
    let admission = Admission::new(&f);
    let original_time = admission.now.load(Ordering::SeqCst);
    let (selected, pin) = pins(&f);
    let ranker = Arc::new(load(&f, &admission, selected, pin).expect("evaluated loader"));
    let read = crate::cognitive_context::read(&store, &owner(), 2, "lemon", 1, Some(&ranker))
        .await
        .expect("ordinary selected read");
    admission
        .now
        .store(f.sign_b.now + 300_000_001, Ordering::SeqCst);
    let result = crate::cognitive_context::revalidate_with_retrieval_context(
        crate::cognitive_context::test_context_plans(),
        &store,
        &owner(),
        &read.snapshot_digest,
        &read.read_digest,
        read.omitted_records,
        &read.items,
        read.plan.as_ref(),
        Some(&ranker),
        2,
        None,
    )
    .await;
    assert!(result.is_err(), "expired selection cannot reach final use");
    admission.now.store(original_time, Ordering::SeqCst);
    assert!(
        ranker.revalidate().is_err(),
        "restoring the clock cannot resurrect a closed cache"
    );
    // Ordinary read ranks admitted items, then authenticates the policy with
    // the existing empty-item rank probe in cognitive_context.rs.
    assert_eq!(ranker.metrics().rankings_applied, 2);
    assert_eq!(ranker.metrics().revalidation_failures, 1);
}

#[path = "cognitive_ranker_rollback_tests.rs"]
mod rollback;

#[path = "cognitive_ranker_currentness_tests.rs"]
mod currentness;

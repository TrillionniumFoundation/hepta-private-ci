//! Authored numeric/source fixtures plus the real durable authority lease owner.
//! These rows do not claim external teacher provenance or production Replay.

use codex_hepta_agentd::CellHeadModelUpdateLeaseV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::*;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingAuthorizationOwnerV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingContextV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingJournalV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingOwnerBindingV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingOwnerBudgetV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingPreviewV1;
use codex_hepta_neuron::budgeted_cell_head_training::CellHeadTrainingUseV1;
use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::fs::File;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

pub type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub const Q: i64 = 1 << 24;
pub type E = CellHeadTrainingErrorV1;
pub const OWNER: &str = "qualification-original-model-authority";
pub const LEASE: &str = "explicit-action-fit-lease";

pub fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(id) => id,
        Err(error) => panic!("invalid fixture ID: {error}"),
    }
}
pub fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub fn owners() -> CellHeadTrainingOwnerBindingV1 {
    CellHeadTrainingOwnerBindingV1 {
        budget: CellHeadTrainingOwnerBudgetV1 {
            maximum_observation_bytes: 1_048_576,
            maximum_frame_payload_bytes: 8_388_608,
        },
        training_owner_id: id("original-model-lease-training-file"),
        attempt_id: id("one-explicit-bounded-fit"),
        source_owner_id: id("authored-source-fixture-owner"),
        source_authorization_id: id("authored-source-fixture-permission"),
        update_owner_id: id(OWNER),
        update_authorization_id: id(LEASE),
    }
}
pub fn file(root: &Path, name: &str) -> TestResult<File> {
    Ok(OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(root.join(name))?)
}
pub fn witness(root: &Path) -> TestResult<FileAnchorWitnessStore> {
    Ok(FileAnchorWitnessStore::open(
        file(root, "attempt-witness")?,
        JournalScope {
            scope_digest: d("one-original-attempt-and-six-fixture-owner-identities"),
            objective_digest: d("model-authority-boundary-qualification"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?)
}
pub fn open_journal(root: &Path) -> TestResult<CellHeadTrainingJournalV1<FileAnchorWitnessStore>> {
    Ok(CellHeadTrainingJournalV1::open(
        file(root, "attempt")?,
        witness(root)?,
        owners(),
    )?)
}

/// Deterministic test time, never claimed to be protected production time.
pub struct Clock {
    pub now: AtomicU64,
    pub reads: AtomicUsize,
    pub expire_at_read: AtomicUsize,
}
impl Clock {
    pub fn new() -> Self {
        Self {
            now: AtomicU64::new(2_000),
            reads: AtomicUsize::new(0),
            expire_at_read: AtomicUsize::new(usize::MAX),
        }
    }
}
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        let read = self.reads.fetch_add(1, Ordering::SeqCst) + 1;
        Ok(if read >= self.expire_at_read.load(Ordering::SeqCst) {
            4_000
        } else {
            self.now.load(Ordering::SeqCst)
        })
    }
}

/// A test frontier outside the real registry, retained across its cold reopen.
/// It is not a production durable/attested implementation of this dependency.
pub struct FixtureFrontier(pub Mutex<AuthorityLeaseFrontier>);
impl AuthorityFrontierStore<AuthorityLeaseFrontier> for FixtureFrontier {
    fn load(&self, owner: &str) -> Result<AuthorityLeaseFrontier, AuthorityTrustError> {
        if owner != OWNER {
            return Err(AuthorityTrustError::Invalid);
        }
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }
    fn compare_and_set(
        &self,
        owner: &str,
        expected: &AuthorityLeaseFrontier,
        next: &AuthorityLeaseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        if owner != OWNER {
            return Err(AuthorityTrustError::Invalid);
        }
        let mut current = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *current != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *current = *next;
        Ok(())
    }
}
pub fn registry(
    root: &Path,
    clock: Arc<Clock>,
    frontier: Arc<FixtureFrontier>,
) -> TestResult<AuthorityLeaseRegistry> {
    Ok(AuthorityLeaseRegistry::open_state_dir_with_trust(
        &root.join("model-authority"),
        OWNER.to_owned(),
        clock,
        frontier,
    )?)
}
pub fn lease(binding: AuthorityLeaseBinding) -> AuthorityLease {
    AuthorityLease {
        schema_version: 1,
        lease_id: LEASE.to_owned(),
        authority_epoch: 7,
        revision: 1,
        binding,
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 4_000,
    }
}

pub struct Numerical {
    pub parent: CellHeadArtifactV1,
    binding: CellActionHeadBindingV1,
    supervision: CellActionHeadTrainingSpecV1,
    data: CellHeadUpdateDatasetV1,
    plan: CellHeadUpdatePlanV1,
}
impl Numerical {
    pub fn context(&self) -> CellHeadTrainingContextV1<'_> {
        CellHeadTrainingContextV1 {
            binding: &self.binding,
            supervision: &self.supervision,
        }
    }

    pub fn new(value_bias: i64) -> TestResult<Self> {
        let generation = Generation::new(/*value*/ 1)?;
        let profile = d("authored-five-coordinate-source-fixture");
        let driver =
            CellActivationIdentityEncoderV1::new(profile, generation, /*input_width*/ 5)?;
        let encoder_digest = driver.encoder_digest();
        let mut encoder = driver.into_owner()?;
        let mut next_encoder = CellActivationIdentityEncoderV1::new(
            profile,
            generation.next()?,
            /*input_width*/ 5,
        )?
        .into_owner()?;
        let cell = id("qualification-dense-action-head");
        let weights = vec![0; 20];
        let bias = vec![0, 0, value_bias, Q / 2];
        let digest = canonical_cell_head_digest_v1(
            &cell,
            generation,
            encoder_digest,
            /*input_width*/ 5,
            /*action_width*/ 2,
            &weights,
            &bias,
            Q,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell.clone(),
            generation,
            encoder_digest,
            digest,
            /*input_width*/ 5,
            /*action_width*/ 2,
            weights,
            bias,
            Q,
        )?);
        let bytes = parent.to_bytes()?;
        let binding = FrozenCellActionHeadV1::from_activation_identity_bytes(
            &bytes,
            CellActionHeadSpecV1 {
                artifact_digest: Digest32::of_bytes(&bytes),
                source_profile_digest: profile,
                source_input_width: 5,
                candidate_ids: vec![id("a"), id("b")],
            },
        )?
        .binding()
        .clone();
        let head_scope = CellScopeV1 {
            agent_id: id("fixture-agent"),
            cell_id: cell.clone(),
            run_id: id("fixture-run"),
            principal_digest: d("fixture-principal"),
        };
        let mut source_scope = head_scope.clone();
        source_scope.cell_id = id("fixture-observe-source");
        let supervision = CellActionHeadTrainingSpecV1 {
            source_scope,
            route_policy_digest: d("authored-route"),
            action_semantics_digest: d("ordered-a-b"),
            target_recipe_digest: d("authored-one-hot-actions-no-value-target"),
        };
        let mut training = Vec::new();
        let mut retention = Vec::new();
        for index in 0..6 {
            let values = vec![Q, (index + 1) * Q / 16, Q / 3, 0, 0];
            let mut request = SharedEncoderRequestV1 {
                request_id: id(&format!("feature-{index}")),
                generation,
                encoder_digest,
                input_digest: canonical_shared_encoder_input_digest_v1(&values),
                input_features_q24: values,
            };
            let features = encoder.encode_for_cells(&request, std::slice::from_ref(&cell))?;
            let row_id = d(&format!("authored-row-{index}"));
            let source_digest = d(&format!("authored-source-{index}"));
            if index < 4 {
                training.push(CellHeadFitSampleV1 {
                    row_id,
                    source_digest,
                    features,
                    targets_q24: vec![Q, 0],
                });
            } else {
                request.generation = generation.next()?;
                let candidate_features =
                    next_encoder.encode_for_cells(&request, std::slice::from_ref(&cell))?;
                retention.push(CellHeadRetentionSampleV1 {
                    row_id,
                    source_digest,
                    parent_features: features,
                    candidate_features,
                    targets_q24: vec![Q, 0],
                });
            }
        }
        let data = CellHeadUpdateDatasetV1 {
            scope: head_scope,
            source_frontier: d("authored-frozen-source-cut"),
            source_receipt_digest: d("authored-fixture-row-list"),
            credit_profile_digest: d("fixture-no-utility-credit"),
            training,
            retention,
        };
        let plan = CellHeadUpdatePlanV1 {
            ridge: CellHeadRidgePlanV1 {
                ridge: 4.0,
                maximum_parameter_delta_q24: 8 * Q,
                maximum_solver_payload_bytes: 1_048_576,
                maximum_solver_multiply_adds: 1_000_000,
            },
            maximum_retention_error_increase_q48: 0,
            maximum_retention_output_delta_q24: 8 * Q as u64,
        };
        Ok(Self {
            parent,
            binding,
            supervision,
            data,
            plan,
        })
    }
    pub fn learner(&self) -> TestResult<CellHeadUpdateLearnerV1<'_>> {
        Ok(CellHeadUpdateLearnerV1::new_for_action_only(
            &self.binding,
            &self.supervision,
            &self.parent,
            &self.data,
            &self.plan,
        )?)
    }
    pub fn request(
        &self,
        learner: &CellHeadUpdateLearnerV1<'_>,
    ) -> TestResult<CellUpdateRequestV1> {
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for p in learner.trainable_parameters() {
            mask.extend_from_slice(&(p.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(p.as_str().as_bytes());
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: owners().attempt_id,
            scope: self.data.scope.clone(),
            base_bundle_digest: learner.proposal_base_digest(),
            source_frontier: self.data.source_frontier,
            dataset_digest: learner.dataset_digest(),
            dataset_bytes: learner.dataset_bytes(),
            credit_profile_digest: self.data.credit_profile_digest,
            trainable_mask_digest: Digest32::of_bytes(&mask),
            trainable_parameters: learner.trainable_parameters().to_vec(),
            from_generation: self.parent.head().generation(),
            candidate_generation: self.parent.head().generation().next()?,
            budget: CellUpdateBudgetV1 {
                maximum_dataset_bytes: learner.dataset_bytes(),
                maximum_steps: learner.steps_bound(),
                maximum_elapsed_micros: 5_000_000,
                maximum_working_bytes: learner.working_bytes_bound(),
            },
        })
    }
}

#[derive(Clone, Copy)]
pub enum ModelObservation {
    Live,
    Forged,
}
#[derive(Clone, Copy)]
pub enum EntryAction {
    Continue,
    ExitProcess,
}
pub struct FixtureAuthorization {
    pub model: CellHeadModelUpdateLeaseV1,
    pub source_use: Digest32,
    pub observation: ModelObservation,
    pub entries: usize,
    pub entry_action: EntryAction,
    pub active: Arc<AtomicBool>,
}
impl CellHeadTrainingAuthorizationOwnerV1 for FixtureAuthorization {
    fn read_source_use(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        // Explicit fixture consent over the authored rows, never a Memory grant.
        if usage.digest() != self.source_use {
            return Err(E::SourceUseDenied);
        }
        Ok(CellHeadTrainingAuthorizationReadbackV1 {
            owner_id: usage.owners().source_owner_id.clone(),
            authorization_id: usage.owners().source_authorization_id.clone(),
            revision: 1,
            current_frontier: usage.inputs().request.source_frontier,
            authorization_digest: d("fixture-only-authored-source-policy"),
            use_digest: usage.digest(),
        })
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        match self.observation {
            ModelObservation::Live => self.model.read_model_update(usage),
            ModelObservation::Forged => Ok(CellHeadTrainingAuthorizationReadbackV1 {
                owner_id: usage.owners().update_owner_id.clone(),
                authorization_id: usage.owners().update_authorization_id.clone(),
                revision: 1,
                current_frontier: d("forged-public-frontier"),
                authorization_digest: d("forged-public-authorization"),
                use_digest: usage.digest(),
            }),
        }
    }
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.model.with_model_update(usage, |observed| {
            self.entries += 1;
            self.active.store(true, Ordering::SeqCst);
            let result = match self.entry_action {
                EntryAction::Continue => consume(observed),
                EntryAction::ExitProcess => std::process::exit(42),
            };
            self.active.store(false, Ordering::SeqCst);
            result
        })
    }
}

pub fn authorization(
    registry: &AuthorityLeaseRegistry,
    preview: &CellHeadTrainingPreviewV1,
) -> TestResult<FixtureAuthorization> {
    Ok(FixtureAuthorization {
        model: CellHeadModelUpdateLeaseV1::new(
            registry.verifier(),
            id(LEASE),
            /*revision*/ 1,
        )?,
        source_use: preview.digest(),
        observation: ModelObservation::Live,
        entries: 0,
        entry_action: EntryAction::Continue,
        active: Arc::new(AtomicBool::new(false)),
    })
}

pub fn authority(
    root: &Path,
) -> TestResult<(Arc<Clock>, Arc<FixtureFrontier>, AuthorityLeaseRegistry)> {
    let clock = Arc::new(Clock::new());
    let frontier = Arc::new(FixtureFrontier(Mutex::new(
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7)?,
    )));
    let owner = registry(root, clock.clone(), frontier.clone())?;
    Ok((clock, frontier, owner))
}

//! Authored multi-context rows and source consent; real model lease machinery.
//! Source policies, clock and frontier are explicit fixtures, not production
//! Memory grants, independently authenticated users or externally protected time.

use codex_hepta_agentd::CellHeadSourceSetModelUpdateLeaseV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::*;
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
pub type E = CellHeadTrainingErrorV1;
pub const Q: i64 = 1 << 24;
pub const OWNER: &str = "qualification-strict-model-authority";
pub const LEASE: &str = "explicit-strict-source-set-fit";
pub fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid authored fixture ID: {error}"),
    }
}
pub fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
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
        file(root, "strict-witness")?,
        JournalScope {
            scope_digest: d("one-original-strict-attempt-fixture"),
            objective_digest: d("strict-model-lease-boundary-qualification"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?)
}
pub fn open_journal(
    root: &Path,
    owners: CellHeadSourceSetTrainingOwnerBindingV1,
) -> TestResult<CellHeadSourceSetTrainingJournalV1<FileAnchorWitnessStore>> {
    Ok(CellHeadSourceSetTrainingJournalV1::open(
        file(root, "strict-attempt")?,
        witness(root)?,
        owners,
    )?)
}

pub struct Clock {
    pub now: AtomicU64,
    pub reads: AtomicUsize,
    pub expire_at_read: AtomicUsize,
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
pub struct FixtureFrontier(Mutex<AuthorityLeaseFrontier>);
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
        &root.join("strict-model-authority"),
        OWNER.to_owned(),
        clock,
        frontier,
    )?)
}
pub fn authority(
    root: &Path,
) -> TestResult<(Arc<Clock>, Arc<FixtureFrontier>, AuthorityLeaseRegistry)> {
    let clock = Arc::new(Clock {
        now: AtomicU64::new(2_000),
        reads: AtomicUsize::new(0),
        expire_at_read: AtomicUsize::new(usize::MAX),
    });
    let frontier = Arc::new(FixtureFrontier(Mutex::new(
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7)?,
    )));
    let owner = registry(root, clock.clone(), frontier.clone())?;
    Ok((clock, frontier, owner))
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
    pub binding: CellActionHeadBindingV1,
    pub data: CellHeadUpdateDatasetV1,
    pub plan: CellHeadUpdatePlanV1,
}
impl Numerical {
    pub fn new(value_bias: i64) -> TestResult<Self> {
        Self::new_with_first_input(value_bias, Q)
    }
    /// Change an actual owner-encoded scalar, never construct a private feature
    /// batch from caller-supplied digests.
    pub fn new_with_first_input(value_bias: i64, first_input_q24: i64) -> TestResult<Self> {
        let generation = Generation::new(/*value*/ 1)?;
        let profile = d("authored-strict-five-coordinate-source");
        let driver =
            CellActivationIdentityEncoderV1::new(profile, generation, /*input_width*/ 5)?;
        let space = driver.encoder_digest();
        let mut encoder = driver.into_owner()?;
        let mut next_encoder = CellActivationIdentityEncoderV1::new(
            profile,
            generation.next()?,
            /*input_width*/ 5,
        )?
        .into_owner()?;
        let cell = id("strict-qualification-dense-head");
        let weights = vec![0; 20];
        let bias = vec![0, 0, value_bias, Q / 2];
        let digest = canonical_cell_head_digest_v1(
            &cell, generation, space, /*input_width*/ 5, /*action_width*/ 2, &weights,
            &bias, Q,
        );
        let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
            cell.clone(),
            generation,
            space,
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
        let mut training = Vec::new();
        let mut retention = Vec::new();
        for index in 0..6 {
            let mut values = vec![Q, (index + 1) * Q / 16, Q / 3, 0, 0];
            if index == 0 {
                values[0] = first_input_q24;
            }
            let mut request = SharedEncoderRequestV1 {
                request_id: id(&format!("strict-feature-{index}")),
                generation,
                encoder_digest: space,
                input_digest: canonical_shared_encoder_input_digest_v1(&values),
                input_features_q24: values,
            };
            let features = encoder.encode_for_cells(&request, std::slice::from_ref(&cell))?;
            let row_id = d(&format!("authored-strict-row-{index}"));
            let source_digest = d(&format!("authored-strict-source-{index}"));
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
        Ok(Self {
            parent,
            binding,
            data: CellHeadUpdateDatasetV1 {
                scope: CellScopeV1 {
                    agent_id: id("fixture-agent"),
                    cell_id: cell,
                    run_id: id("fixture-run"),
                    principal_digest: d("fixture-principal"),
                },
                source_frontier: d("authored-union-frontier"),
                source_receipt_digest: d("authored-complete-fixture-row-list"),
                credit_profile_digest: d("fixture-no-utility-credit"),
                training,
                retention,
            },
            plan: CellHeadUpdatePlanV1 {
                ridge: CellHeadRidgePlanV1 {
                    ridge: 4.0,
                    maximum_parameter_delta_q24: 8 * Q,
                    maximum_solver_payload_bytes: 1_048_576,
                    maximum_solver_multiply_adds: 1_000_000,
                },
                maximum_retention_error_increase_q48: 0,
                maximum_retention_output_delta_q24: 8 * Q as u64,
            },
        })
    }
    pub fn request(
        &self,
        learner: &CellHeadUpdateLearnerV1<'_>,
    ) -> TestResult<CellUpdateRequestV1> {
        let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
        for parameter in learner.trainable_parameters() {
            mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
            mask.extend_from_slice(parameter.as_str().as_bytes());
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: id("one-explicit-strict-attempt"),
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

pub struct Sources {
    set: CellHeadActionOnlySourceSetV1,
    groups: Vec<CellHeadSourceRetentionGroupV1>,
    contexts: Vec<Digest32>,
}
impl Sources {
    pub fn new(n: &Numerical) -> TestResult<Self> {
        let mut contributions = Vec::new();
        let mut groups = Vec::new();
        let mut contexts = Vec::new();
        for index in 0..2 {
            let mut scope = n.data.scope.clone();
            scope.cell_id = id("authored-observe-source");
            scope.run_id = id(&format!("declared-source-context-{index}"));
            let spec = CellActionHeadTrainingSpecV1 {
                source_scope: scope,
                route_policy_digest: d("authored-route"),
                action_semantics_digest: d("ordered-a-b"),
                target_recipe_digest: d("authored-one-hot-actions"),
            };
            let source = CellHeadActionOnlyStatisticsV1::from_samples(
                &n.binding,
                &spec,
                &n.data.scope,
                &n.parent,
                &n.data.training[index * 2..index * 2 + 2],
            )?;
            contexts.push(source.context_digest());
            groups.push(CellHeadSourceRetentionGroupV1::from_rows(
                &source,
                &n.data.retention[index..index + 1],
            )?);
            contributions.push(source);
        }
        Ok(Self {
            set: CellHeadActionOnlySourceSetV1::from_contributions(&contributions)?,
            groups,
            contexts,
        })
    }
    pub fn learner<'a>(&'a self, n: &'a Numerical) -> TestResult<CellHeadUpdateLearnerV1<'a>> {
        Ok(
            CellHeadUpdateLearnerV1::new_for_action_only_source_retention(
                &n.binding,
                &n.parent,
                &n.data,
                &n.plan,
                &self.set,
                &self.groups,
            )?,
        )
    }
    pub fn owners(&self, n: &Numerical) -> CellHeadSourceSetTrainingOwnerBindingV1 {
        let rows: Vec<_> = n
            .data
            .training
            .iter()
            .enumerate()
            .map(|(index, row)| CellHeadSourceGrantRowV1 {
                kind: CellHeadSourceGrantRowKindV1::Training,
                row_id: row.row_id,
                context_digest: self.contexts[index / 2],
            })
            .chain(n.data.retention.iter().enumerate().map(|(index, row)| {
                CellHeadSourceGrantRowV1 {
                    kind: CellHeadSourceGrantRowKindV1::Retention,
                    row_id: row.row_id,
                    context_digest: self.contexts[index],
                }
            }))
            .collect();
        CellHeadSourceSetTrainingOwnerBindingV1 {
            budget: CellHeadSourceSetTrainingBudgetV1 {
                maximum_material_bytes: 16 * 1_048_576,
                maximum_frame_payload_bytes: 64 * 1_048_576,
            },
            training_owner_id: id("original-strict-model-lease-training-file"),
            attempt_id: id("one-explicit-strict-attempt"),
            update_owner_id: id(OWNER),
            update_authorization_id: id(LEASE),
            // One grant spans all contexts, two additional required coauthors
            // cover subsets. These authored grants are not real Memory policy.
            sources: (0..3)
                .map(|index| CellHeadSourceGrantBindingV1 {
                    owner_id: id(&format!("fixture-original-source-{index}")),
                    authorization_id: id(&format!("fixture-source-grant-{index}")),
                    frozen_frontier: d(&format!("fixture-source-frontier-{index}")),
                    rows: rows
                        .iter()
                        .enumerate()
                        .filter(|(row, _)| index == 0 || row % 2 == index - 1)
                        .map(|(_, row)| row.clone())
                        .collect(),
                })
                .collect(),
        }
    }
}

pub struct FixtureAuthorization {
    pub model: CellHeadSourceSetModelUpdateLeaseV1,
    source_use: Digest32,
    sources: Vec<CellHeadSourceGrantBindingV1>,
    pub source_reads: Vec<u32>,
    pub entries: usize,
    pub forged_model_observation: bool,
    pub active: Arc<AtomicBool>,
}
impl CellHeadSourceSetTrainingAuthorizationOwnerV1 for FixtureAuthorization {
    fn read_source_use(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        grant: &CellHeadSourceGrantBindingV1,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        if usage.digest() != self.source_use || usage.owners().sources != self.sources {
            return Err(E::SourceUseDenied);
        }
        let index = self
            .sources
            .iter()
            .position(|source| source == grant)
            .ok_or(E::SourceUseDenied)?;
        self.source_reads[index] += 1;
        Ok(CellHeadTrainingAuthorizationReadbackV1 {
            owner_id: grant.owner_id.clone(),
            authorization_id: grant.authorization_id.clone(),
            revision: 1,
            current_frontier: grant.frozen_frontier,
            authorization_digest: d(
                "explicit-fixture-consent-over-complete-use-and-required-grants",
            ),
            use_digest: usage.digest(),
        })
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        if self.forged_model_observation {
            return Ok(CellHeadTrainingAuthorizationReadbackV1 {
                owner_id: usage.owners().update_owner_id.clone(),
                authorization_id: usage.owners().update_authorization_id.clone(),
                revision: 1,
                current_frontier: d("forged-frontier"),
                authorization_digest: d("forged-model-readback"),
                use_digest: usage.digest(),
            });
        }
        self.model.read_model_update(usage)
    }
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        self.model.with_model_update(usage, |observation| {
            self.entries += 1;
            self.active.store(true, Ordering::SeqCst);
            let result = consume(observation);
            self.active.store(false, Ordering::SeqCst);
            result
        })
    }
}
pub fn authorization(
    owner: &AuthorityLeaseRegistry,
    preview: &CellHeadSourceSetTrainingPreviewV1,
) -> TestResult<FixtureAuthorization> {
    Ok(FixtureAuthorization {
        model: CellHeadSourceSetModelUpdateLeaseV1::new(
            owner.verifier(),
            id(LEASE),
            /*revision*/ 1,
        )?,
        source_use: preview.digest(),
        sources: preview.owners().sources.clone(),
        source_reads: vec![0; preview.owners().sources.len()],
        entries: 0,
        forged_model_observation: false,
        active: Arc::new(AtomicBool::new(false)),
    })
}

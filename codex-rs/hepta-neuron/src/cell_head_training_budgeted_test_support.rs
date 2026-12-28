use super::*;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::scope;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use serde::Serialize;
use std::fs::File;
use std::fs::OpenOptions;
use std::fs::{self};
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

pub(in crate::cell_head_training) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub(in crate::cell_head_training) const Q: i64 = 1 << 24;
static NEXT: AtomicU64 = AtomicU64::new(0);

pub(in crate::cell_head_training) struct Temp(pub(in crate::cell_head_training) PathBuf);
impl Temp {
    pub(in crate::cell_head_training) fn new() -> TestResult<Self> {
        let root = std::env::temp_dir().join(format!(
            "hepta-budgeted-training-owner-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&root)?;
        Ok(Self(root))
    }
    pub(in crate::cell_head_training) fn file(&self, name: &str) -> TestResult<File> {
        Ok(OpenOptions::new()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .open(self.0.join(name))?)
    }
    pub(in crate::cell_head_training) fn write(&self, name: &str, bytes: &[u8]) -> TestResult {
        let mut file = OpenOptions::new()
            .write(true)
            .create(true)
            .truncate(true)
            .open(self.0.join(name))?;
        file.write_all(bytes)?;
        file.sync_all()?;
        #[cfg(unix)]
        File::open(&self.0)?.sync_all()?;
        Ok(())
    }
    pub(in crate::cell_head_training) fn witness(&self) -> TestResult<FileAnchorWitnessStore> {
        Ok(FileAnchorWitnessStore::open(
            self.file("training-witness")?,
            JournalScope {
                scope_digest: Digest32::of_bytes(&codec::owners_bytes(&owners())?),
                objective_digest: d("original-training-attempt-fixture"),
            },
            Generation::new(/*value*/ 1)?,
            /*max_records*/ 2,
        )?)
    }
    pub(in crate::cell_head_training) fn open(
        &self,
    ) -> TestResult<CellHeadTrainingJournalV1<FileAnchorWitnessStore>> {
        Ok(CellHeadTrainingJournalV1::open(
            self.file("training")?,
            self.witness()?,
            owners(),
        )?)
    }

    pub(in crate::cell_head_training) fn change_policy(
        &self,
        source: bool,
        revision: u64,
    ) -> TestResult {
        let mut policy: TestPolicy =
            serde_json::from_slice(&fs::read(self.0.join("fixture-authority-policy"))?)?;
        if source {
            policy.source_revision = revision;
        } else {
            policy.update_revision = revision;
        }
        self.write("fixture-authority-policy", &serde_json::to_vec(&policy)?)
    }
}
impl Drop for Temp {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

pub(in crate::cell_head_training) fn owners() -> CellHeadTrainingOwnerBindingV1 {
    CellHeadTrainingOwnerBindingV1 {
        budget: CellHeadTrainingOwnerBudgetV1 {
            maximum_observation_bytes: 1_048_576,
            maximum_frame_payload_bytes: 8 * 1_048_576,
        },
        training_owner_id: id("original-training-owner"),
        attempt_id: id("explicit-action-only-attempt"),
        source_owner_id: id("fixture-source-use-owner"),
        source_authorization_id: id("fixture-source-authorization"),
        update_owner_id: id("fixture-model-update-owner"),
        update_authorization_id: id("fixture-update-authorization"),
    }
}

type QueryWire = (u64, [u8; 32], [u8; 32]);
type Source = CellOwnerJournalV1<FileAnchorWitnessStore>;
fn original_history(
    temp: &Temp,
) -> TestResult<(
    Source,
    Vec<CellHistoricalCheckpointQueryV1>,
    CellWitnessedHistoryV1,
)> {
    let witness = FileAnchorWitnessStore::open(
        temp.file("source-witness")?,
        JournalScope {
            scope_digest: d("original-source-fixture"),
            objective_digest: d("source-qualification"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 64,
    )?;
    let mut source = CellOwnerJournalV1::open(
        temp.file("source-state")?,
        witness,
        vec![CellJournalPartitionV1 {
            scope: scope("training-source"),
            definition: definition(),
            source_frontier: d("frontier"),
            writer_epoch: 1,
        }],
        /*max_records*/ 64,
    )?;
    if !temp.0.join("source-queries").exists() {
        let mut queries: Vec<QueryWire> = Vec::new();
        let mut model = crate::cell_test_support::Model {
            calls: 0,
            latency: 20,
        };
        for index in 0..6 {
            let mut input = input("training-source");
            input.operation_id = id(&format!("source-operation-{index}"));
            input.monotonic_micros = 10 + index * 10;
            input.deadline_micros = input.monotonic_micros + 100;
            let now = input.monotonic_micros;
            let prepared = prepare_cell_step(
                &definition(),
                &source,
                &crate::cell_test_support::Encoder,
                input,
                now,
            )?;
            let inferred = infer_cell(prepared, &mut source, &mut model, now + 1)?;
            let proposal = decide_cell(inferred, now + 2)?;
            let receipt = commit_cell_step(&mut source, proposal, now + 3)?;
            let witnessed = source.witnessed_checkpoint(
                &receipt.scope,
                &receipt.operation_id,
                receipt.semantic_request_digest,
            )?;
            queries.push((
                witnessed.shared_frame_anchor.sequence,
                witnessed.shared_frame_anchor.checkpoint_digest.into_array(),
                receipt.semantic_request_digest.into_array(),
            ));
        }
        assert_eq!(model.calls, 6);
        temp.write("source-queries", &serde_json::to_vec(&queries)?)?;
    }
    let wire: Vec<QueryWire> = serde_json::from_slice(&fs::read(temp.0.join("source-queries"))?)?;
    let queries = wire
        .into_iter()
        .enumerate()
        .map(
            |(index, (sequence, digest, semantic))| CellHistoricalCheckpointQueryV1 {
                commit_frame_anchor: JournalAnchor {
                    sequence,
                    checkpoint_digest: Digest32::from_array(digest),
                },
                scope: scope("training-source"),
                operation_id: id(&format!("source-operation-{index}")),
                semantic_request_digest: Digest32::from_array(semantic),
            },
        )
        .collect::<Vec<_>>();
    let history = source.witnessed_history(&queries)?;
    Ok((source, queries, history))
}

fn history_digest(history: &CellWitnessedHistoryV1) -> Digest32 {
    let mut result = Digest32::of_parts(&[
        b"controlled-original-source-history",
        history.journal_header_digest.as_array(),
        history.observed_current_head.checkpoint_digest.as_array(),
    ]);
    for row in &history.checkpoints {
        result = Digest32::of_parts(&[
            result.as_array(),
            row.commit_frame_anchor.checkpoint_digest.as_array(),
            row.receipt.checkpoint_after.as_array(),
            row.receipt.semantic_request_digest.as_array(),
        ]);
    }
    result
}

pub(in crate::cell_head_training) struct Numerical {
    pub(in crate::cell_head_training) parent: CellHeadArtifactV1,
    pub(in crate::cell_head_training) binding: CellActionHeadBindingV1,
    pub(in crate::cell_head_training) supervision: CellActionHeadTrainingSpecV1,
    pub(in crate::cell_head_training) data: CellHeadUpdateDatasetV1,
    pub(in crate::cell_head_training) plan: CellHeadUpdatePlanV1,
}
impl Numerical {
    pub(in crate::cell_head_training) fn context(&self) -> CellHeadTrainingContextV1<'_> {
        CellHeadTrainingContextV1 {
            binding: &self.binding,
            supervision: &self.supervision,
        }
    }
    pub(in crate::cell_head_training) fn learner(&self) -> TestResult<CellHeadUpdateLearnerV1<'_>> {
        Ok(CellHeadUpdateLearnerV1::new_for_action_only(
            &self.binding,
            &self.supervision,
            &self.parent,
            &self.data,
            &self.plan,
        )?)
    }
    pub(in crate::cell_head_training) fn request(
        &self,
        learner: &CellHeadUpdateLearnerV1<'_>,
    ) -> TestResult<CellUpdateRequestV1> {
        let mut bytes = b"hepta.cell.trainable-mask.v1".to_vec();
        for p in learner.trainable_parameters() {
            bytes.extend_from_slice(&(p.as_str().len() as u32).to_be_bytes());
            bytes.extend_from_slice(p.as_str().as_bytes());
        }
        Ok(CellUpdateRequestV1 {
            proposal_id: owners().attempt_id,
            scope: self.data.scope.clone(),
            base_bundle_digest: learner.proposal_base_digest(),
            source_frontier: self.data.source_frontier,
            dataset_digest: learner.dataset_digest(),
            dataset_bytes: learner.dataset_bytes(),
            credit_profile_digest: self.data.credit_profile_digest,
            trainable_mask_digest: Digest32::of_bytes(&bytes),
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

/// Trusted dependency-injected fixture administration, deliberately not a
/// production Memory permission adapter. Policy is held by this original owner;
/// no journal caller can submit a permission boolean or unsigned receipt.
#[derive(Serialize, Deserialize)]
struct TestPolicy {
    complete_use: [u8; 32],
    history: [u8; 32],
    source_revision: u64,
    update_revision: u64,
}
pub(in crate::cell_head_training) struct FixtureAuthority {
    root: PathBuf,
    source: Source,
    queries: Vec<CellHistoricalCheckpointQueryV1>,
    pub(in crate::cell_head_training) reads: (u32, u32),
}
impl FixtureAuthority {
    fn observe(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
        source: bool,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        if source {
            self.reads.0 += 1;
        } else {
            self.reads.1 += 1;
        }
        let bytes = fs::read(self.root.join("fixture-authority-policy"))
            .map_err(|_| E::AuthorizationUnavailable)?;
        let policy: TestPolicy =
            serde_json::from_slice(&bytes).map_err(|_| E::AuthorizationUnavailable)?;
        let revision = if source {
            policy.source_revision
        } else {
            policy.update_revision
        };
        if revision == 0 {
            return Err(if source {
                E::SourceUseDenied
            } else {
                E::ModelUpdateDenied
            });
        }
        if policy.complete_use != usage.digest().into_array() {
            return Err(E::AuthorizationChanged);
        }
        if source {
            let history = self.source.witnessed_history(&self.queries)?;
            let current = self
                .source
                .snapshot(&usage.inputs().supervision.source_scope)?;
            if policy.history != history_digest(&history).into_array()
                || current.source_frontier != usage.inputs().request.source_frontier
            {
                return Err(E::AuthorizationChanged);
            }
        }
        let b = usage.owners();
        Ok(CellHeadTrainingAuthorizationReadbackV1 {
            owner_id: if source {
                b.source_owner_id.clone()
            } else {
                b.update_owner_id.clone()
            },
            authorization_id: if source {
                b.source_authorization_id.clone()
            } else {
                b.update_authorization_id.clone()
            },
            revision,
            current_frontier: if source {
                usage.inputs().request.source_frontier
            } else {
                d("fixture-current-update-frontier")
            },
            // The fixture stores two independent grants in one policy file.
            // Bind the observed grant's revision, so changing the other grant
            // does not falsely change this authorization's identity.
            authorization_digest: Digest32::of_parts(&[
                b"hepta.fixture.training-grant.v1",
                if source { b"source" } else { b"model-update" },
                &policy.complete_use,
                &policy.history,
                &revision.to_be_bytes(),
            ]),
            use_digest: usage.digest(),
        })
    }
}
impl CellHeadTrainingAuthorizationOwnerV1 for FixtureAuthority {
    fn read_source_use(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.observe(usage, /*source*/ true)
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.observe(usage, /*source*/ false)
    }

    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        // This is an explicitly trusted fixture policy, not a production grant.
        let observed = self.read_model_update(usage)?;
        consume(observed)
    }
}

pub(in crate::cell_head_training) fn numerical(
    temp: &Temp,
    mode: &str,
) -> TestResult<(Numerical, FixtureAuthority)> {
    let (source, queries, history) = original_history(temp)?;
    let generation = Generation::new(/*value*/ 1)?;
    let profile = definition().semantic_digest()?;
    let driver = CellActivationIdentityEncoderV1::new(profile, generation, /*input_width*/ 5)?;
    let encoder_digest = driver.encoder_digest();
    let mut encoder = driver.into_owner()?;
    let mut next_encoder =
        CellActivationIdentityEncoderV1::new(profile, generation.next()?, /*input_width*/ 5)?
            .into_owner()?;
    let cell = id("independent-training-head");
    let weights = vec![0; 25];
    let candidate_ids = vec![id("a"), id("b"), id("abstain")];
    let mut bias = vec![0, 0, 0, Q / 7, Q / 2];
    if mode == "no-update" {
        let original_action = &history.checkpoints[0].receipt.selected_candidate;
        assert!(
            history
                .checkpoints
                .iter()
                .all(|row| &row.receipt.selected_candidate == original_action)
        );
        let label = candidate_ids
            .iter()
            .position(|id| id == original_action)
            .ok_or("unbound original action")?;
        bias[label] = Q;
    }
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder_digest,
        /*input_width*/ 5,
        /*action_width*/ 3,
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
        /*action_width*/ 3,
        weights,
        bias,
        Q,
    )?);
    let bytes = parent.to_bytes()?;
    let port = FrozenCellActionHeadV1::from_activation_identity_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: profile,
            source_input_width: 5,
            candidate_ids,
        },
    )?;
    let binding = port.binding().clone();
    let mut head_scope = scope("training-source");
    head_scope.cell_id = cell.clone();
    let supervision = CellActionHeadTrainingSpecV1 {
        source_scope: scope("training-source"),
        route_policy_digest: d("controlled-source-route"),
        action_semantics_digest: d("original-ordered-a-b-abstain"),
        target_recipe_digest: d("original-witnessed-action-onehot-no-value"),
    };
    let mut training = Vec::new();
    let mut retention = Vec::new();
    for (index, row) in history.checkpoints.iter().enumerate() {
        let values = row
            .activation_q24()
            .ok_or("missing original activation")?
            .to_vec();
        let mut request = SharedEncoderRequestV1 {
            request_id: id(&format!("original-source-feature-{index}")),
            generation,
            encoder_digest,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        };
        let features = encoder.encode_for_cells(&request, std::slice::from_ref(&cell))?;
        let mut targets = vec![0; 3];
        let label = binding
            .spec
            .candidate_ids
            .iter()
            .position(|id| *id == row.receipt.selected_candidate)
            .ok_or("unbound original action")?;
        targets[label] = Q;
        let row_id = row.commit_frame_anchor.checkpoint_digest;
        let source_digest = row.receipt.checkpoint_after;
        if index < 4 {
            training.push(CellHeadFitSampleV1 {
                row_id,
                source_digest,
                features,
                targets_q24: targets,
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
                targets_q24: targets,
            });
        }
    }
    let data = CellHeadUpdateDatasetV1 {
        scope: head_scope,
        source_frontier: d("frontier"),
        source_receipt_digest: history_digest(&history),
        credit_profile_digest: d("action-only-fixture-no-reward"),
        training,
        retention,
    };
    let plan = CellHeadUpdatePlanV1 {
        ridge: CellHeadRidgePlanV1 {
            ridge: 4.0,
            maximum_parameter_delta_q24: if matches!(mode, "no-update" | "fitter-refusal") {
                0
            } else {
                8 * Q
            },
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 100_000_000,
        },
        maximum_retention_error_increase_q48: 0,
        maximum_retention_output_delta_q24: if mode == "retention-refusal" {
            0
        } else {
            8 * Q as u64
        },
    };
    let numerical = Numerical {
        parent,
        binding,
        supervision,
        data,
        plan,
    };
    let learner = numerical.learner()?;
    let request = numerical.request(&learner)?;
    let (parent, observations) = learner.budgeted_training_admission_material(
        &numerical.binding,
        &numerical.supervision,
        owners().budget.maximum_observation_bytes as usize,
    )?;
    let inputs = CellHeadTrainingInputsV1 {
        owner_budget: owners().budget,
        request,
        parent: parent.clone(),
        binding: numerical.binding.clone(),
        supervision: numerical.supervision.clone(),
        dataset_observations: observations,
    };
    let digest = codec::use_digest(&owners(), &inputs)?;
    if !temp.0.join("fixture-authority-policy").exists() {
        temp.write(
            "fixture-authority-policy",
            &serde_json::to_vec(&TestPolicy {
                complete_use: digest.into_array(),
                history: history_digest(&history).into_array(),
                source_revision: 1,
                update_revision: 1,
            })?,
        )?;
    }
    drop(learner);
    Ok((
        numerical,
        FixtureAuthority {
            root: temp.0.clone(),
            source,
            queries,
            reads: (0, 0),
        },
    ))
}

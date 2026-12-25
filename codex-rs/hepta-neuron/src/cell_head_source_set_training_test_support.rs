use super::*;
use crate::cell_head_training::tests::support::Numerical;
use crate::cell_head_training::tests::support::Q;
use crate::cell_head_training::tests::support::Temp;
use crate::cell_head_training::tests::support::TestResult;
use crate::cell_head_training::tests::support::numerical;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
use crate::cell_test_support::scope;
use codex_hepta_types::Generation;
use serde::Deserialize;
use serde::Serialize;
use std::path::PathBuf;

pub(super) struct Sources {
    pub(super) set: CellHeadActionOnlySourceSetV1,
    pub(super) groups: Vec<CellHeadSourceRetentionGroupV1>,
    pub(super) contexts: Vec<Digest32>,
}

impl Sources {
    // These are distinct declared fixture contexts, not independently verified
    // users. They all consume actual owner-produced private feature batches.
    pub(super) fn new(n: &Numerical, count: usize, sharded: bool) -> TestResult<Self> {
        let width = n.data.training.len() / count;
        let holdout = n.data.retention.len() / count;
        let mut contributions = Vec::new();
        let mut contexts = Vec::new();
        for index in 0..count {
            let mut spec = n.supervision.clone();
            spec.source_scope.run_id = id(&format!("declared-context-{index}"));
            let rows = &n.data.training[index * width..(index + 1) * width];
            let whole = CellHeadActionOnlyStatisticsV1::from_samples(
                &n.binding,
                &spec,
                &n.data.scope,
                &n.parent,
                rows,
            )?;
            contexts.push(whole.context_digest());
            if sharded {
                for row in rows.iter().rev() {
                    contributions.push(CellHeadActionOnlyStatisticsV1::from_samples(
                        &n.binding,
                        &spec,
                        &n.data.scope,
                        &n.parent,
                        std::slice::from_ref(row),
                    )?);
                }
            } else {
                contributions.push(whole);
            }
        }
        contributions.reverse();
        let set = CellHeadActionOnlySourceSetV1::from_contributions(&contributions)?;
        let mut groups = Vec::new();
        for (index, context) in contexts.iter().enumerate() {
            let source = set
                .contributions()
                .iter()
                .find(|s| s.context_digest() == *context)
                .ok_or("missing normalized contribution")?;
            groups.push(CellHeadSourceRetentionGroupV1::from_rows(
                source,
                &n.data.retention[index * holdout..(index + 1) * holdout],
            )?);
        }
        Ok(Self {
            set,
            groups,
            contexts,
        })
    }
    pub(super) fn learner<'a>(
        &'a self,
        n: &'a Numerical,
    ) -> TestResult<CellHeadUpdateLearnerV1<'a>> {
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
    pub(super) fn owners(
        &self,
        n: &Numerical,
    ) -> TestResult<CellHeadSourceSetTrainingOwnerBindingV1> {
        let mut assignments = Vec::new();
        let width = n.data.training.len() / self.contexts.len();
        let holdout = n.data.retention.len() / self.contexts.len();
        for (index, row) in n.data.training.iter().enumerate() {
            assignments.push(CellHeadSourceGrantRowV1 {
                kind: CellHeadSourceGrantRowKindV1::Training,
                row_id: row.row_id,
                context_digest: self.contexts[index / width],
            });
        }
        for (index, row) in n.data.retention.iter().enumerate() {
            assignments.push(CellHeadSourceGrantRowV1 {
                kind: CellHeadSourceGrantRowKindV1::Retention,
                row_id: row.row_id,
                context_digest: self.contexts[index / holdout],
            });
        }
        // The first original grant spans all contexts. Two additional distinct
        // coauthorizing grants cover subsets: number of grants != contexts.
        let grants = (0..3)
            .map(|index| CellHeadSourceGrantBindingV1 {
                owner_id: id(&format!("fixture-source-owner-{index}")),
                authorization_id: id(&format!("fixture-original-grant-{index}")),
                frozen_frontier: d(&format!("fixture-source-frontier-{index}")),
                rows: assignments
                    .iter()
                    .enumerate()
                    .filter(|(row, _)| index == 0 || row % 2 == index - 1)
                    .map(|(_, row)| row.clone())
                    .collect(),
            })
            .collect();
        Ok(CellHeadSourceSetTrainingOwnerBindingV1 {
            budget: CellHeadSourceSetTrainingBudgetV1 {
                maximum_material_bytes: 16 * 1_048_576,
                maximum_frame_payload_bytes: 64 * 1_048_576,
            },
            training_owner_id: id("original-strict-source-set-owner"),
            attempt_id: crate::cell_head_training::tests::support::owners().attempt_id,
            sources: grants,
            update_owner_id: id("fixture-strict-model-owner"),
            update_authorization_id: id("fixture-strict-model-grant"),
        }
        .canonicalize()?)
    }
}

pub(super) fn open(
    temp: &Temp,
    owners: CellHeadSourceSetTrainingOwnerBindingV1,
) -> TestResult<CellHeadSourceSetTrainingJournalV1<FileAnchorWitnessStore>> {
    let owners = owners.canonicalize()?;
    let witness = FileAnchorWitnessStore::open(
        temp.file("strict-witness")?,
        JournalScope {
            scope_digest: Digest32::of_bytes(&codec::owners_bytes(&owners)?),
            objective_digest: d("strict-source-set-original-attempt-fixture"),
        },
        Generation::new(/*value*/ 1)?,
        /*max_records*/ 2,
    )?;
    Ok(CellHeadSourceSetTrainingJournalV1::open(
        temp.file("strict-training")?,
        witness,
        owners,
    )?)
}

#[derive(Serialize, Deserialize)]
struct Policy {
    complete_use: [u8; 32],
    owners: [u8; 32],
    revision: u64,
}

/// Dependency-injected file-backed fixture authority, never a production
/// Memory/ModelUpdate adapter. Its trusted administrator pins the complete use
/// and required grant set before a caller may ask to consume any one grant.
pub(super) struct Authority {
    root: PathBuf,
    pub(super) reads: [u32; 4],
    pub(super) consumer_entries: u32,
}
impl Authority {
    pub(super) fn install(
        temp: &Temp,
        preview: &CellHeadSourceSetTrainingPreviewV1,
    ) -> TestResult<Self> {
        let policy = Policy {
            complete_use: preview.digest().into_array(),
            owners: Digest32::of_bytes(&codec::owners_bytes(preview.owners())?).into_array(),
            revision: 1,
        };
        for index in 0..4 {
            temp.write(
                &format!("strict-policy-{index}"),
                &serde_json::to_vec(&policy)?,
            )?;
        }
        temp.write("strict-consumer-state", b"active")?;
        Ok(Self {
            root: temp.0.clone(),
            reads: [0; 4],
            consumer_entries: 0,
        })
    }
    fn observe(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        index: usize,
        grant: Option<&CellHeadSourceGrantBindingV1>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.reads[index] += 1;
        let bytes = std::fs::read(self.root.join(format!("strict-policy-{index}")))
            .map_err(|_| E::AuthorizationUnavailable)?;
        let p: Policy = serde_json::from_slice(&bytes).map_err(|_| E::AuthorizationUnavailable)?;
        if p.revision == 0 {
            return Err(if grant.is_some() {
                E::SourceUseDenied
            } else {
                E::ModelUpdateDenied
            });
        }
        if p.complete_use != usage.digest().into_array()
            || p.owners != Digest32::of_bytes(&codec::owners_bytes(usage.owners())?).into_array()
        {
            return Err(E::AuthorizationChanged);
        }
        let (owner, authorization, frontier) = grant
            .map(|g| {
                (
                    g.owner_id.clone(),
                    g.authorization_id.clone(),
                    g.frozen_frontier,
                )
            })
            .unwrap_or_else(|| {
                (
                    usage.owners().update_owner_id.clone(),
                    usage.owners().update_authorization_id.clone(),
                    d("strict-model-frontier"),
                )
            });
        Ok(CellHeadTrainingAuthorizationReadbackV1 {
            owner_id: owner,
            authorization_id: authorization,
            revision: p.revision,
            current_frontier: frontier,
            authorization_digest: Digest32::of_parts(&[
                b"strict-fixture-grant-v1",
                &(index as u64).to_be_bytes(),
                &p.complete_use,
                &p.owners,
                &p.revision.to_be_bytes(),
            ]),
            use_digest: usage.digest(),
        })
    }
}
impl CellHeadSourceSetTrainingAuthorizationOwnerV1 for Authority {
    fn read_source_use(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        grant: &CellHeadSourceGrantBindingV1,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        let index = usage
            .owners()
            .sources
            .iter()
            .position(|original| original == grant)
            .ok_or(E::AuthorizationChanged)?;
        if index >= 3 {
            return Err(E::SourceUseDenied);
        }
        self.observe(usage, index, Some(grant))
    }
    fn read_model_update(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
    ) -> Result<CellHeadTrainingAuthorizationReadbackV1, E> {
        self.observe(usage, /*index*/ 3, /*grant*/ None)
    }
    fn with_model_update<T>(
        &mut self,
        usage: &CellHeadSourceSetTrainingUseV1<'_>,
        consume: impl FnOnce(CellHeadTrainingAuthorizationReadbackV1) -> Result<T, E>,
    ) -> Result<T, E> {
        let current = self.read_model_update(usage)?;
        // This separate original fixture consumer fence can close even when
        // ordinary model readback still matches its admission observation.
        let state = std::fs::read(self.root.join("strict-consumer-state"))
            .map_err(|_| E::AuthorizationUnavailable)?;
        if state != b"active" {
            return Err(E::ModelUpdateDenied);
        }
        self.consumer_entries += 1;
        consume(current)
    }
}

pub(super) fn change_policy(temp: &Temp, index: usize, revision: u64) -> TestResult {
    let name = format!("strict-policy-{index}");
    let mut p: Policy = serde_json::from_slice(&std::fs::read(temp.0.join(&name))?)?;
    p.revision = revision;
    temp.write(&name, &serde_json::to_vec(&p)?)
}

pub(super) fn setup(temp: &Temp, mode: &str) -> TestResult<(Numerical, Sources)> {
    let (n, original_source) = numerical(temp, mode)?;
    let sources = Sources::new(&n, /*count*/ 2, /*sharded*/ false)?;
    drop(original_source);
    Ok((n, sources))
}

struct SignedOffset;
impl SharedEncoderDriver for SignedOffset {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let values: Vec<_> = r
            .input_features_q24
            .iter()
            .map(|v| v - MAX_CELL_HEAD_Q24_V1)
            .collect();
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&values),
            feature_vector_q24: values,
        })
    }
}

/// Actual owner-produced batches, not fabricated persisted feature capabilities.
/// These controlled rows are only a byte-budget witness, without source grants.

pub(in crate::cell_head_training) fn large_numerical_for_shape(
    input_width: usize,
    action_width: usize,
) -> TestResult<Numerical> {
    let generation = Generation::new(/*value*/ 1)?;
    let cell = id("large-budget-head");
    let space = d("bounded-signed-offset-feature-recipe");
    let weights = vec![0; (action_width + 2) * input_width];
    let mut bias = vec![0; action_width + 2];
    bias[action_width + 1] = Q / 2;
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        space,
        input_width,
        action_width,
        &weights,
        &bias,
        Q,
    );
    let parent = CellHeadArtifactV1::from_head(CellHeadV1::new(
        cell.clone(),
        generation,
        space,
        digest,
        input_width,
        action_width,
        weights,
        bias,
        Q,
    )?);
    let bytes = parent.to_bytes()?;
    let head = FrozenCellActionHeadV1::from_bytes(
        &bytes,
        CellActionHeadSpecV1 {
            artifact_digest: Digest32::of_bytes(&bytes),
            source_profile_digest: d("controlled-large-source"),
            source_input_width: input_width,
            candidate_ids: (0..action_width)
                .map(|i| id(&format!("action-{i}")))
                .collect(),
        },
        SharedEncoderOwnerV1::new(space, generation, SignedOffset)?,
    )?;
    let binding = head.binding().clone();
    let mut before = SharedEncoderOwnerV1::new(space, generation, SignedOffset)?;
    let mut after = SharedEncoderOwnerV1::new(space, generation.next()?, SignedOffset)?;
    let mut training = Vec::new();
    let mut retention = Vec::new();
    for index in 0..512 {
        let mut values = vec![0; input_width];
        values[0] = index;
        let mut request = SharedEncoderRequestV1 {
            request_id: id(&format!("large-feature-{index}")),
            generation,
            encoder_digest: space,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        };
        let features = before.encode_for_cells(&request, std::slice::from_ref(&cell))?;
        let mut targets = vec![0; action_width];
        targets[index as usize % action_width] = Q;
        let row_id = d(&format!("large-row-{index}"));
        if index < 256 {
            training.push(CellHeadFitSampleV1 {
                row_id,
                source_digest: d("controlled-budget-observation"),
                features,
                targets_q24: targets,
            });
        } else {
            request.generation = generation.next()?;
            retention.push(CellHeadRetentionSampleV1 {
                row_id,
                source_digest: d("controlled-budget-holdout"),
                parent_features: features,
                candidate_features: after
                    .encode_for_cells(&request, std::slice::from_ref(&cell))?,
                targets_q24: targets,
            });
        }
    }
    let mut head_scope = scope("large-budget-run");
    head_scope.cell_id = cell;
    Ok(Numerical {
        parent,
        binding,
        supervision: CellActionHeadTrainingSpecV1 {
            source_scope: scope("large-budget-source"),
            route_policy_digest: d("large-budget-route"),
            action_semantics_digest: d("ordered-sixteen-actions"),
            target_recipe_digest: d("explicit-budget-only-onehot"),
        },
        data: CellHeadUpdateDatasetV1 {
            scope: head_scope,
            source_frontier: d("frontier"),
            source_receipt_digest: d("controlled-budget-data-no-live-grant"),
            credit_profile_digest: d("budget-test-no-credit"),
            training,
            retention,
        },
        plan: CellHeadUpdatePlanV1 {
            ridge: CellHeadRidgePlanV1 {
                ridge: 4.0,
                maximum_parameter_delta_q24: 8 * Q,
                maximum_solver_payload_bytes: 1_048_576,
                maximum_solver_multiply_adds: 100_000_000,
            },
            maximum_retention_error_increase_q48: 0,
            maximum_retention_output_delta_q24: 8 * Q as u64,
        },
    })
}

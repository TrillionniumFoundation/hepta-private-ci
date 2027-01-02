use super::*;
use crate::cell_head_training::tests::support::Numerical;
use crate::cell_head_training::tests::support::Temp;
use crate::cell_head_training::tests::support::TestResult;
use crate::cell_head_training::tests::support::numerical;
use crate::cell_test_support::d;
use crate::cell_test_support::id;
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
        Generation::new(1)?,
        2,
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
        self.observe(usage, 3, None)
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
    let sources = Sources::new(&n, 2, false)?;
    drop(original_source);
    Ok((n, sources))
}

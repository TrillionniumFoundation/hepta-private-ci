//! Complete independent payloads and original Memory policy-use commitments.

use super::*;

/// An exact descriptive destination for existing Replay parameter_scope. This
/// does not issue a policy. It binds an artifact/generation and head scope, not
/// the final dataset, outer Memory grant IDs or a circular document digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualMemoryReplayTargetV1 {
    scope: CellScopeV1,
    parent_artifact: Digest32,
    parent_head: Digest32,
    encoder: Digest32,
    action_binding: Digest32,
    generations: [u64; 2],
}

impl CellHeadDualMemoryReplayTargetV1 {
    pub fn new(
        parent: &CellHeadArtifactV1,
        action: &CellHeadDualFeatureBindingV1,
        scope: &CellScopeV1,
    ) -> Result<Self, E> {
        let artifact = Digest32::of_bytes(&parent.to_bytes().map_err(|_| E::InvalidInput)?);
        let head = parent.head();
        if *action != CellHeadDualFeatureBindingV1::for_parent(action.spec.clone(), parent)?
            || artifact != action.spec.artifact_digest
            || action.binding_digest.is_zero()
            || scope.cell_id != *head.cell_id()
            || scope.principal_digest.is_zero()
        {
            return Err(E::ContextMismatch);
        }
        Ok(Self {
            scope: scope.clone(),
            parent_artifact: artifact,
            parent_head: head.head_digest(),
            encoder: head.encoder_digest(),
            action_binding: action.binding_digest,
            generations: [
                head.generation().get(),
                head.generation().next().map_err(|_| E::InvalidInput)?.get(),
            ],
        })
    }

    fn digest(&self) -> Result<Digest32, E> {
        digest(&(
            "hepta.cell-head-dual-source-memory.target.v1",
            self.scope.digest().into_array(),
            [
                self.parent_artifact.into_array(),
                self.parent_head.into_array(),
                self.encoder.into_array(),
                self.action_binding.into_array(),
            ],
            self.generations,
        ))
    }

    pub fn purpose(
        &self,
        consumer: &FederationConsumerAccess,
    ) -> Result<SharedExperiencePurposeV1, E> {
        if consumer.agent_id().as_str() != self.scope.agent_id.as_str() {
            return Err(E::SourceUseDenied);
        }
        Ok(SharedExperiencePurposeV1::Replay {
            parameter_scope: format!("hepta.cell-dual-source-rows.target.v1:{}", self.digest()?),
            artifact_consumer: consumer.agent_id().clone(),
        })
    }

    pub(super) fn matches(&self, usage: &CellHeadDualTrainingUseV1<'_>) -> Result<bool, E> {
        let inputs = usage.inputs();
        Ok(
            Self::new(&inputs.parent, &inputs.binding, inputs.request.scope())? == *self
                && [
                    inputs.request.from_generation().get(),
                    inputs.request.candidate_generation().get(),
                ] == self.generations,
        )
    }
}

// These private serializers receive only owner-bounded Memory records (64 KiB),
// fixed-width digests and at most 16 grants / 512 rows. Their temporary JSON and
// comparison/decoding work are host preprocessing costs, not numerical-fit RSS.
fn digest<T: serde::Serialize>(value: &T) -> Result<Digest32, E> {
    Ok(Digest32::of_bytes(
        &serde_json::to_vec(value).map_err(|_| E::InvalidInput)?,
    ))
}

fn evidence_digest(source: &SharedReplaySourceEvidenceV1) -> Result<Digest32, E> {
    let usage = source.usage();
    let SharedExperiencePurposeV1::Replay {
        parameter_scope,
        artifact_consumer,
    } = usage.purpose()
    else {
        return Err(E::SourceUseDenied);
    };
    digest(&(
        "hepta.cell-head-dual-source-memory.current-policy.v1",
        usage.owner_id().as_str(),
        usage.policy_id().as_str(),
        usage.policy_revision(),
        usage.consumer().agent_id().as_str(),
        usage.consumer().workspace_sha256().as_str(),
        parameter_scope,
        artifact_consumer.as_str(),
        usage.expires_at_unix_seconds(),
        // Includes full authorized Memory text, scope, current revision, times,
        // lifecycle and citation IDs. The separate owner-checked commitment
        // includes citation metadata, never extra citation body disclosure.
        usage.memory(),
        source.citations_digest().as_str(),
    ))
}

pub(crate) fn bind<'a>(
    memory: &'a SharedReplayConsumerEntryV1,
    target: &'a CellHeadDualMemoryReplayTargetV1,
    actual_rows: &'a CellHeadDualSourceRowsViewV1,
    groups: &[CellHeadMemoryPayloadGroupV1],
    budget: SharedReplayConsumerBudgetV1,
) -> Result<CellHeadDualMemoryReplayEntryV1<'a>, E> {
    memory.check_current().map_err(|_| E::SourceUseDenied)?;
    if groups.is_empty() || groups.len() > 16 {
        return Err(E::CapacityExceeded);
    }
    let expected_rows: BTreeSet<_> = actual_rows.row_bindings().into_iter().collect();
    let mut covered_rows = BTreeSet::new();
    let mut used = BTreeSet::new();
    let mut bound = BTreeMap::new();
    for group in groups {
        if group.policy_ids.is_empty() || group.policy_ids.len() > 16 {
            return Err(E::CapacityExceeded);
        }
        let mut indices = Vec::with_capacity(group.policy_ids.len());
        for id in &group.policy_ids {
            let index = memory
                .sources()
                .iter()
                .position(|source| {
                    source.usage().owner_id() == &group.owner_id && source.usage().policy_id() == id
                })
                .ok_or(E::SourceUseDenied)?;
            if !used.insert(index) {
                return Err(E::SourceUseDenied);
            }
            indices.push(index);
        }
        indices.sort_by_key(|&index| memory.sources()[index].usage().policy_id().as_str());
        let documents: Vec<_> = indices
            .iter()
            .map(|&index| memory.sources()[index].usage().memory().content.as_str())
            .collect();
        let decoded = DecodedCellHeadDualSourceRowsV1::from_memory_shards(&documents, 1_048_576)?;
        let rows: Vec<_> = decoded
            .rows()
            .iter()
            .map(|row| {
                Ok(CellHeadSourceGrantRowV1 {
                    kind: row.kind().ok_or(E::SourceUseDenied)?,
                    row_id: row.row_id(),
                    context_digest: row.context_digest(),
                })
            })
            .collect::<Result<_, E>>()?;
        decoded.require_actual_rows(actual_rows, &rows)?;
        covered_rows.extend(rows.iter().cloned());
        let evidence: Vec<_> = indices
            .iter()
            .map(|&index| evidence_digest(&memory.sources()[index]))
            .collect::<Result<_, _>>()?;
        let group_digest = digest(&(
            "hepta.cell-head-dual-source-memory.complete-group.v1",
            target.digest()?.into_array(),
            decoded.payload_digest().into_array(),
            [budget.maximum_content_bytes, budget.maximum_elapsed_micros],
            evidence
                .iter()
                .map(|value| value.into_array())
                .collect::<Vec<_>>(),
        ))?;
        for (&index, evidence) in indices.iter().zip(&evidence) {
            let source = &memory.sources()[index];
            let usage = source.usage();
            let frontier = digest(&(
                "hepta.cell-head-dual-source-memory.use-frontier.v1",
                group_digest.into_array(),
                evidence.into_array(),
            ))?;
            let authorization = digest(&(
                "hepta.cell-head-dual-source-memory.authorization.v1",
                frontier.into_array(),
                usage.policy_revision(),
            ))?;
            let owner_id = StableId::new(usage.owner_id().as_str()).map_err(|_| E::InvalidInput)?;
            let authorization_id =
                StableId::new(usage.policy_id().as_str()).map_err(|_| E::InvalidInput)?;
            let grant = CellHeadSourceGrantBindingV1 {
                owner_id: owner_id.clone(),
                authorization_id: authorization_id.clone(),
                frozen_frontier: frontier,
                rows: rows.clone(),
            };
            if bound
                .insert(
                    (owner_id, authorization_id),
                    (grant, usage.policy_revision(), authorization),
                )
                .is_some()
            {
                return Err(E::SourceUseDenied);
            }
        }
    }
    if used.len() != memory.sources().len() || covered_rows != expected_rows {
        return Err(E::SourceUseDenied);
    }
    let (grants, authorizations) = bound
        .into_values()
        .map(|(grant, revision, digest)| (grant, (revision, digest)))
        .unzip();
    Ok(CellHeadDualMemoryReplayEntryV1 {
        memory,
        target,
        actual_rows,
        grants,
        authorizations,
        additional_current: None,
    })
}

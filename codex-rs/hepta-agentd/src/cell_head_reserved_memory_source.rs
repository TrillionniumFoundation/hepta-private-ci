//! Consume signed reserved-decision relations inside the original Memory lock.

use super::*;
use crate::SignedReservedDecisionReplayBindingV1;
use crate::reserved_terminal_source_binding::ReservedDecisionReplayViewV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::ReservedDatasetSnapshotReceiptV1;

/// A complete payload group, its original Ledger owner and all Generator
/// attestations for every policy shard. No member grants additional authority.
pub struct CellHeadReservedMemoryGroupV1<'a> {
    pub payload: CellHeadMemoryPayloadGroupV1,
    pub ledger: &'a LedgerWriter,
    pub dataset: &'a ReservedDatasetSnapshotReceiptV1,
    pub relations: &'a [SignedReservedDecisionReplayBindingV1],
}

/// The same destination, rows, live Memory owners and budget as the existing
/// consumer, with explicit reservation-aware source groups. The host supplies
/// its actual authority clock in Unix milliseconds; an untrusted source cannot
/// select it. Memory retains its separate native seconds clock.
pub struct CellHeadReservedMemoryRequestV1<'a> {
    pub consumer: &'a FederationConsumerAccess,
    pub target: &'a CellHeadMemoryReplayTargetV1,
    pub actual_rows: &'a CellHeadSourceRowsViewV1,
    pub groups: &'a [CellHeadReservedMemoryGroupV1<'a>],
    pub owners: &'a [SharedReplayOwnerV1<'a>],
    pub budget: SharedReplayConsumerBudgetV1,
    pub clock: &'a dyn AuthorityClock,
}

fn relation_set(
    request: &CellHeadReservedMemoryRequestV1<'_>,
    memory: &SharedReplayConsumerEntryV1,
    now: u64,
    current_time: &impl Fn() -> Result<u64, E>,
) -> Result<Digest32, E> {
    let mut authenticated = BTreeMap::new();
    // Deduplicate only within this check and this exact immutable owner borrow.
    // Every nested boundary constructs fresh views at its own current time.
    let mut datasets: Vec<(
        &LedgerWriter,
        &ReservedDatasetSnapshotReceiptV1,
        ReservedDecisionReplayViewV1<'_>,
    )> = Vec::new();
    for group in request.groups {
        if group.relations.is_empty() || group.relations.len() > 4096 {
            return Err(E::CapacityExceeded);
        }
        let dataset_index = match datasets.iter().position(|(owner, dataset, _)| {
            std::ptr::eq(*owner, group.ledger) && std::ptr::eq(*dataset, group.dataset)
        }) {
            Some(index) => index,
            None => {
                let view = ReservedDecisionReplayViewV1::read(group.ledger, group.dataset, now)
                    .map_err(|_| E::SourceUseDenied)?;
                datasets.push((group.ledger, group.dataset, view));
                datasets.len() - 1
            }
        };
        let mut indices = Vec::new();
        for policy in &group.payload.policy_ids {
            let index = memory
                .sources()
                .iter()
                .position(|source| {
                    source.usage().owner_id() == &group.payload.owner_id
                        && source.usage().policy_id() == policy
                })
                .ok_or(E::SourceUseDenied)?;
            indices.push(index);
        }
        indices.sort_by_key(|&index| memory.sources()[index].usage().policy_id().as_str());
        let documents: Vec<_> = indices
            .iter()
            .map(|&index| memory.sources()[index].usage().memory().content.as_str())
            .collect();
        let decoded = DecodedCellHeadSourceRowsV1::from_memory_shards(&documents, 1_048_576)?;
        let row_bindings = decoded
            .rows()
            .iter()
            .map(|row| {
                Ok(CellHeadSourceGrantRowV1 {
                    kind: row.kind().ok_or(E::SourceUseDenied)?,
                    row_id: row.row_id(),
                    context_digest: row.context_digest(),
                })
            })
            .collect::<Result<Vec<_>, E>>()?;
        decoded.require_actual_rows(request.actual_rows, &row_bindings)?;
        let selected = request.actual_rows.select(&row_bindings)?;
        let mut consumed_relations = 0;
        for index in indices {
            let source = memory.sources()[index].usage();
            let relations = group
                .relations
                .iter()
                .filter(|signed| {
                    signed.binding.source.source_owner == *source.owner_id()
                        && signed.binding.source.source_policy_id.to_string()
                            == source.policy_id().as_str()
                })
                .cloned()
                .collect::<Vec<_>>();
            consumed_relations += relations.len();
            let identity = datasets[dataset_index]
                .2
                .verify(source, &selected, &relations, now)
                .map_err(|_| E::SourceUseDenied)?;
            if authenticated
                .insert(
                    (source.owner_id().as_str(), source.policy_id().as_str()),
                    identity,
                )
                .is_some()
            {
                return Err(E::SourceUseDenied);
            }
        }
        if consumed_relations != group.relations.len() {
            return Err(E::SourceUseDenied);
        }
    }
    if authenticated.len() != memory.sources().len() {
        return Err(E::SourceUseDenied);
    }
    let mut bytes = b"hepta.cell-head-source-memory.reserved-relations.v1\0".to_vec();
    bytes.extend_from_slice(&(authenticated.len() as u64).to_be_bytes());
    for identity in authenticated.values() {
        bytes.extend_from_slice(identity.as_array());
    }
    // Historical projection and cryptography can themselves take time. Check
    // opaque admitted authority windows again at the end without replaying.
    let completed_at = current_time()?;
    for (_, _, view) in &datasets {
        view.verify_windows_at(completed_at)
            .map_err(|_| E::SourceUseDenied)?;
    }
    Ok(Digest32::of_bytes(&bytes))
}

/// Preview and execute through the original Memory/ModelUpdate consumer.
///
/// The relation identity becomes part of each grant frontier and complete use,
/// so a preview cannot later swap its Ledger dataset or signatures. The actual
/// owner dependency and activated-trust checks repeat at source read, model
/// read and immediately before the original synchronous fit/persist callback.
/// The original Memory outcome retains a completed result if its postcheck
/// fails; no post-effect relation error is used to erase a durable completion.
pub async fn with_cell_head_reserved_memory_replay_v1<T>(
    request: CellHeadReservedMemoryRequestV1<'_>,
    consume: impl FnOnce(&CellHeadMemoryReplayEntryV1<'_>) -> Result<T, E>,
) -> Result<SharedReplayConsumerOutcomeV1<Result<T, E>>, CognitiveStoreError> {
    validate_group_sizes(
        request
            .groups
            .iter()
            .map(|group| (group.payload.policy_ids.len(), group.relations.len())),
    )?;
    let purpose = request.target.purpose(request.consumer).map_err(|error| {
        CognitiveStoreError::Invalid(format!("reserved Replay target: {error}"))
    })?;
    with_shared_replay_sources_v1(
        request.consumer,
        &purpose,
        request.owners,
        request.budget,
        |memory| consume_reserved_entry(&request, memory, consume),
    )
    .await
}

pub(super) fn validate_group_sizes(
    sizes: impl Iterator<Item = (usize, usize)>,
) -> Result<(), CognitiveStoreError> {
    let mut groups = 0;
    let mut policies = 0;
    for (policy_count, relation_count) in sizes {
        groups += 1;
        if groups > 16 || !(1..=16).contains(&policy_count) || !(1..=4096).contains(&relation_count)
        {
            return Err(CognitiveStoreError::Invalid(
                "reserved Replay group capacity".into(),
            ));
        }
        policies += policy_count;
        if policies > 16 {
            return Err(CognitiveStoreError::Invalid(
                "reserved Replay group capacity".into(),
            ));
        }
    }
    if groups == 0 {
        return Err(CognitiveStoreError::Invalid(
            "reserved Replay group capacity".into(),
        ));
    }
    Ok(())
}

// Only an original live Memory callback may invoke this synchronous binder.
// Its Ledger references stay inside the caller's actual scoped writer borrow.
pub(super) fn consume_reserved_entry<T>(
    request: &CellHeadReservedMemoryRequestV1<'_>,
    memory: &SharedReplayConsumerEntryV1,
    consume: impl FnOnce(&CellHeadMemoryReplayEntryV1<'_>) -> Result<T, E>,
) -> Result<T, E> {
    let latest = std::cell::Cell::new(0);
    let current_time = || {
        let now = request
            .clock
            .now_unix_ms()
            .map_err(|_| E::SourceUseDenied)?;
        if now < latest.get() {
            return Err(E::SourceUseDenied);
        }
        latest.set(now);
        Ok(now)
    };
    let groups = request
        .groups
        .iter()
        .map(|g| g.payload.clone())
        .collect::<Vec<_>>();
    // Original binding enforces complete groups, no repeated policies,
    // exact rows, complete coverage and the original 16-source bound.
    let identity = relation_set(request, memory, current_time()?, &current_time)?;
    let check = || {
        if relation_set(request, memory, current_time()?, &current_time)? != identity {
            return Err(E::SourceUseDenied);
        }
        Ok(())
    };
    let mut entry = binding::bind(
        memory,
        request.target,
        request.actual_rows,
        &groups,
        request.budget,
    )?;
    for (grant, (_, authorization)) in entry.grants.iter_mut().zip(&mut entry.authorizations) {
        let mut bytes = b"hepta.cell-head-source-memory.reserved-frontier.v1\0".to_vec();
        bytes.extend_from_slice(grant.frozen_frontier.as_array());
        bytes.extend_from_slice(identity.as_array());
        grant.frozen_frontier = Digest32::of_bytes(&bytes);
        bytes.extend_from_slice(authorization.as_array());
        *authorization = Digest32::of_bytes(&bytes);
    }
    entry.additional_current = Some(&check);
    entry.check_current()?;
    consume(&entry)
}

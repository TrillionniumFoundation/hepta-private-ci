//! Three actual Current owners composed with M1's mixed SQLite writer guard.
use super::*;
use crate::cell_head_memory_source::bind_current_memory;
use codex_hepta_memory::CurrentSharedOriginMetadataV1;
use codex_hepta_memory::SharedOriginOwnerV1;
use codex_hepta_memory::SharedReplayConsumerEntryV1;
use codex_hepta_memory::with_shared_origins_replay_v1;
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use std::time::Duration;
use std::time::Instant;

pub(super) fn with_fresh<T>(
    request: &CellHeadCurrentReplayRequestV1<'_>,
    memory: &SharedReplayConsumerEntryV1,
    budget: SharedReplayConsumerBudgetV1,
    check: impl Fn() -> Result<()>,
    consume: impl FnOnce(&CellHeadMemoryReplayEntryV1<'_>) -> T,
) -> Result<T> {
    let groups = [CellHeadMemoryPayloadGroupV1 {
        owner_id: request.owner.owner_agent_id().clone(),
        policy_ids: request
            .expected
            .iter()
            .map(|usage| usage.policy_id().clone())
            .collect(),
    }];
    let entry = bind_current_memory(memory, request.target, request.rows, &groups, budget)?;
    entry
        .with_additional_current(
            &|| check().map_err(|_| CellHeadTrainingErrorV1::SourceUseDenied),
            |entry| Ok(consume(entry)),
        )
        .map_err(Into::into)
}

/// Private composition only. Purpose-specific wrappers create all typed entries.
pub(super) async fn with_current<T>(
    owners: [&HostCurrentCutMemoryV1; 2],
    origin: &CellHeadSourceAuthorityOriginV1,
    consumer: &FederationConsumerAccess,
    fresh: &CellHeadCurrentReplayRequestV1<'_>,
    budget: SharedReplayConsumerBudgetV1,
    deadline: Instant,
    consume: impl FnOnce(
        &[CurrentSharedOriginMetadataV1<'_>],
        &dyn Fn() -> [Result<()>; 2],
        &SharedReplayConsumerEntryV1,
        &dyn Fn() -> Result<()>,
    ) -> Result<T>,
) -> Result<CellHeadSourceAuthorityReplayOutcomeV1<T>> {
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("aggregate/Replay owner bounds"));
    }
    let domains = origin.domains();
    for i in 0..2 {
        if owners[i].parent_use_owner()? != *domains[i].0 {
            return Err(E::Invalid("aggregate/Replay exact original owner"));
        }
    }
    let purpose = fresh.target.purpose(consumer)?;
    fresh.owner.check_purpose(consumer, &purpose)?;
    let all = [owners[0], owners[1], fresh.owner];
    let mut identities = BTreeSet::new();
    let mut paths = BTreeSet::new();
    let mut order = Vec::with_capacity(3);
    for (i, owner) in all.iter().enumerate() {
        let path = owner.database_path();
        let canonical = path.canonicalize()?;
        let metadata = std::fs::symlink_metadata(path)?;
        if canonical != path
            || !metadata.is_file()
            || metadata.nlink() != 1
            || !paths.insert(canonical.clone())
            || !identities.insert((metadata.dev(), metadata.ino()))
        {
            return Err(E::Invalid("aggregate/Replay distinct canonical database"));
        }
        order.push((owner.owner_agent_id().clone(), canonical, i));
    }
    order.sort();
    let locks = async {
        let mut guards = Vec::with_capacity(3);
        for (_, _, i) in &order {
            guards.push((*i, all[*i].current.lock().await));
        }
        guards
    };
    let mut guards = tokio::time::timeout_at(deadline.into(), locks)
        .await
        .map_err(|_| E::Fenced("aggregate/Replay Current mutex deadline"))?;
    for (i, guard) in &mut guards {
        all[*i].require_current(guard)?;
    }
    let states: Vec<_> = guards
        .iter_mut()
        .map(|(i, guard)| (*i, RefCell::new(&mut **guard)))
        .collect();
    let check = |i: usize| {
        if Instant::now() >= deadline {
            return Err(E::Fenced("aggregate/Replay total Current deadline"));
        }
        let state = states
            .iter()
            .find(|(index, _)| *index == i)
            .ok_or(E::Fenced("aggregate/Replay Current owner missing"))?;
        all[i].require_current(&mut state.1.borrow_mut())
    };
    let check_old = || [check(0), check(1)];
    let check_fresh = || check(2);
    let access = [
        CognitiveAccess::agent_private(owners[0].owner_agent_id().clone()),
        CognitiveAccess::agent_private(owners[1].owner_agent_id().clone()),
    ];
    let sources = [
        SharedOriginOwnerV1 {
            store: &owners[0].store,
            access: &access[0],
            origin: domains[0].1,
        },
        SharedOriginOwnerV1 {
            store: &owners[1].store,
            access: &access[1],
            origin: domains[1].1,
        },
    ];
    let remaining = u64::try_from(
        deadline
            .saturating_duration_since(Instant::now())
            .as_micros(),
    )
    .map_err(|_| E::Invalid("aggregate/Replay remaining budget"))?;
    if remaining == 0 {
        return Err(E::Fenced(
            "aggregate/Replay Current acquisition exhausted budget",
        ));
    }
    let mut posts = None;
    let result = with_shared_origins_replay_v1(
        consumer,
        &purpose,
        &sources,
        SharedReplayOwnerV1 {
            store: &fresh.owner.store,
            expected: fresh.expected,
        },
        SharedReplayConsumerBudgetV1 {
            maximum_content_bytes: budget.maximum_content_bytes,
            maximum_elapsed_micros: remaining,
        },
        |metadata, replay| {
            let outcome = consume(metadata, &check_old, replay, &check_fresh);
            posts = Some([check(0), check(1), check(2)]);
            outcome
        },
    )
    .await?;
    Ok(CellHeadSourceAuthorityReplayOutcomeV1 {
        outcome: result.outcome,
        callback_entered: false,
        authority_postchecks: None,
        owner_current_postchecks: posts.ok_or(E::Fenced("aggregate/Replay callback absent"))?,
        origin_metadata_postchecks: result.origin_postchecks,
        replay_postcheck: result.replay_postcheck,
        release_postcheck: result.release_postcheck,
    })
}

/// One deadline starts at the public purpose wrapper, including preflight.
pub(super) fn deadline(budget: SharedReplayConsumerBudgetV1) -> Result<Instant> {
    let started = Instant::now();
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("aggregate/Replay total owner bounds"));
    }
    Ok(started + Duration::from_micros(budget.maximum_elapsed_micros))
}

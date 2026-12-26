//! Two exact Replay purposes under two distinct original SQLite writers.
use super::*;
use std::os::unix::fs::MetadataExt;

/// Join two original owner databases without changing either Replay purpose.
/// Same-agent databases are distinct by their canonical path and inode; aliases
/// are refused. Locks follow (actual owner ID, canonical database path), extending
/// the existing unique-owner order. The callback receives entries in input order.
///
/// One content/elapsed budget covers both databases together, with at most 16
/// grants total. No callback may await, reenter either writer, or retain a live
/// entry. This issues no ModelUpdate or host CurrentCut authority. The host must
/// bind and recheck each independent recovery frontier around actual use.
pub async fn with_shared_replay_pair_v1<T>(
    consumer: &FederationConsumerAccess,
    purposes: [&SharedExperiencePurposeV1; 2],
    owners: [SharedReplayOwnerV1<'_>; 2],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&SharedReplayConsumerEntryV1, &SharedReplayConsumerEntryV1) -> T,
) -> Result<SharedReplayConsumerOutcomeV1<T>, E> {
    let started = Instant::now();
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
        || owners.iter().any(|owner| owner.expected.is_empty())
        || owners
            .iter()
            .map(|owner| owner.expected.len())
            .sum::<usize>()
            > 16
    {
        return Err(E::Invalid("paired Replay bounds".into()));
    }
    for (owner, purpose) in owners.iter().zip(purposes) {
        owner.store.commit_gate.require_open()?;
        if !matches!(purpose, SharedExperiencePurposeV1::Replay { .. }) {
            return Err(E::Invalid("paired Replay purpose".into()));
        }
        purpose.parts()?;
        let mut policies = BTreeSet::new();
        for expected in owner.expected {
            if expected.owner_id() != owner.store.owner_agent_id()
                || expected.consumer() != consumer
                || expected.purpose() != purpose
                || !policies.insert(expected.policy_id().as_str())
            {
                return Err(E::AccessDenied("paired Replay expected binding".into()));
            }
        }
    }
    let mut identities = Vec::with_capacity(2);
    let mut canonical_paths = Vec::with_capacity(2);
    for owner in &owners {
        let path = owner.store.path();
        let canonical = path.canonicalize().map_err(unavailable)?;
        let metadata = std::fs::symlink_metadata(path).map_err(unavailable)?;
        if !path.is_absolute() || !metadata.is_file() || metadata.nlink() != 1 {
            return Err(E::Invalid(
                "paired Replay canonical single-link database".into(),
            ));
        }
        identities.push((metadata.dev(), metadata.ino()));
        canonical_paths.push(canonical);
    }
    if canonical_paths[0] == canonical_paths[1] || identities[0] == identities[1] {
        return Err(E::Invalid("paired Replay database alias".into()));
    }
    let key = |index: usize| {
        (
            owners[index].store.owner_agent_id().as_str(),
            canonical_paths[index].as_path(),
        )
    };
    let order = if key(0) < key(1) { [0, 1] } else { [1, 0] };
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let mut transactions = Vec::with_capacity(2);
    let prepared = tokio::time::timeout_at(deadline.into(), async {
        let mut sources = [Vec::new(), Vec::new()];
        let mut remaining = budget.maximum_content_bytes;
        for index in order {
            let owner = &owners[index];
            transactions.push(owner.store.begin_checkpoint_barrier().await?);
            let tx = transactions
                .last_mut()
                .ok_or_else(|| E::Unavailable("paired Replay transaction missing".into()))?;
            let mut expected: Vec<_> = owner.expected.iter().collect();
            expected.sort_by_key(|usage| usage.policy_id().as_str());
            for usage in expected {
                sources[index].push(
                    read_evidence(
                        owner.store,
                        tx,
                        consumer,
                        purposes[index],
                        usage,
                        &mut remaining,
                    )
                    .await?,
                );
            }
        }
        let [first, second] = sources;
        let entries = [
            SharedReplayConsumerEntryV1 {
                sources: first,
                owner_gates: vec![owners[0].store.commit_gate.clone()],
                deadline,
            },
            SharedReplayConsumerEntryV1 {
                sources: second,
                owner_gates: vec![owners[1].store.commit_gate.clone()],
                deadline,
            },
        ];
        entries[0].check_current()?;
        entries[1].check_current()?;
        Ok::<_, E>(entries)
    })
    .await
    .unwrap_or_else(|_| Err(E::Unavailable("paired Replay acquisition deadline".into())));
    let entries = match prepared.and_then(|entries| {
        entries[0].check_current()?;
        entries[1].check_current()?;
        Ok(entries)
    }) {
        Ok(entries) => entries,
        Err(error) => {
            for tx in transactions.into_iter().rev() {
                let _ = tx.rollback().await;
            }
            return Err(error);
        }
    };
    // No await after the last current check until the synchronous callback ends.
    let outcome = consume(&entries[0], &entries[1]);
    let first = entries[0].check_current();
    let second = entries[1].check_current();
    let mut source_postcheck = first.and(second);
    for tx in transactions.into_iter().rev() {
        if let Err(error) = tx.rollback().await
            && source_postcheck.is_ok()
        {
            source_postcheck = Err(unavailable(error));
        }
    }
    Ok(SharedReplayConsumerOutcomeV1 {
        outcome,
        source_postcheck,
    })
}

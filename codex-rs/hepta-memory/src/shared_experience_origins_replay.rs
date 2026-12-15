//! Current inherited metadata and one independent fresh Replay in one lock order.
use super::super::origin::CurrentSharedOriginMetadataV1;
use super::super::origin::read_current_metadata;
use super::*;
use std::os::unix::fs::MetadataExt;

/// Entered outcomes survive independent original-source, fresh and release checks.
pub struct SharedOriginsReplayOutcomeV1<T> {
    pub outcome: T,
    pub origin_postchecks: Vec<Result<(), E>>,
    pub replay_postcheck: Result<(), E>,
    pub release_postcheck: Result<(), E>,
}

/// Metadata is not a renewed Replay grant or a derived-purpose authorization.
/// The host must separately hold every original owner's current derived purpose.
/// All writers use actual (agent,path) order and share one total resource budget.
pub async fn with_shared_origins_replay_v1<T>(
    consumer: &FederationConsumerAccess,
    purpose: &SharedExperiencePurposeV1,
    origins: &[SharedOriginOwnerV1<'_>],
    replay: SharedReplayOwnerV1<'_>,
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&[CurrentSharedOriginMetadataV1<'_>], &SharedReplayConsumerEntryV1) -> T,
) -> Result<SharedOriginsReplayOutcomeV1<T>, E> {
    let started = Instant::now();
    if origins.is_empty()
        || origins.len() > 16
        || replay.expected.is_empty()
        || origins
            .iter()
            .fold(0usize, |n, v| n.saturating_add(v.origin.source_count()))
            .saturating_add(replay.expected.len())
            > 16
        || !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
        || !matches!(purpose, SharedExperiencePurposeV1::Replay { .. })
    {
        return Err(E::Invalid("origins/Replay bounds/purpose".into()));
    }
    purpose.parts()?;
    for origin in origins {
        origin
            .origin
            .require_owner_consumer(origin.store.owner_agent_id(), consumer)?;
        if origin.access.agent_id() != origin.store.owner_agent_id() {
            return Err(E::AccessDenied(
                "origins/Replay original owner access".into(),
            ));
        }
    }
    let mut policies = BTreeSet::new();
    for expected in replay.expected {
        if expected.owner_id() != replay.store.owner_agent_id()
            || expected.consumer() != consumer
            || expected.purpose() != purpose
            || !policies.insert(expected.policy_id().as_str())
        {
            return Err(E::AccessDenied(
                "origins/Replay expected fresh binding".into(),
            ));
        }
    }
    let stores: Vec<_> = origins
        .iter()
        .map(|v| v.store)
        .chain(std::iter::once(replay.store))
        .collect();
    let mut paths = BTreeSet::new();
    let mut identities = BTreeSet::new();
    let mut order = Vec::with_capacity(stores.len());
    for (i, store) in stores.iter().enumerate() {
        let path = store.path();
        let metadata = std::fs::symlink_metadata(path).map_err(unavailable)?;
        let canonical = path.canonicalize().map_err(unavailable)?;
        if !path.is_absolute()
            || canonical != path
            || !metadata.is_file()
            || metadata.nlink() != 1
            || !paths.insert(canonical.clone())
            || !identities.insert((metadata.dev(), metadata.ino()))
        {
            return Err(E::Invalid(
                "origins/Replay canonical distinct database".into(),
            ));
        }
        order.push((store.owner_agent_id().clone(), canonical, i));
    }
    order.sort();
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let mut transactions = Vec::with_capacity(stores.len());
    let prepared = tokio::time::timeout_at(deadline.into(), async {
        let mut remaining = budget.maximum_content_bytes;
        let mut metadata: Vec<_> = (0..origins.len()).map(|_| None).collect();
        let mut sources = Vec::new();
        for (_, _, i) in order {
            transactions.push(
                stores[i]
                    .pool
                    .begin_with("BEGIN IMMEDIATE")
                    .await
                    .map_err(unavailable)?,
            );
            let tx = transactions
                .last_mut()
                .ok_or_else(|| E::Unavailable("origins/Replay transaction missing".into()))?;
            if i < origins.len() {
                let origin = &origins[i];
                metadata[i] = Some(
                    read_current_metadata(
                        origin.store,
                        tx,
                        origin.access,
                        origin.origin,
                        &mut remaining,
                        deadline,
                    )
                    .await?,
                );
            } else {
                let mut expected: Vec<_> = replay.expected.iter().collect();
                expected.sort_by_key(|usage| usage.policy_id().as_str());
                for usage in expected {
                    sources.push(
                        read_evidence(replay.store, tx, consumer, purpose, usage, &mut remaining)
                            .await?,
                    );
                }
            }
        }
        let metadata = metadata
            .into_iter()
            .map(|entry| {
                entry.ok_or_else(|| E::Unavailable("origins/Replay metadata missing".into()))
            })
            .collect::<Result<Vec<_>, E>>()?;
        let replay = SharedReplayConsumerEntryV1 { sources, deadline };
        for entry in &metadata {
            entry.check_current()?;
        }
        replay.check_current()?;
        Ok::<_, E>((metadata, replay))
    })
    .await
    .unwrap_or_else(|_| Err(E::Unavailable("origins/Replay acquisition deadline".into())));
    let (metadata, replay) = match prepared {
        Ok(entries) => entries,
        Err(error) => {
            for tx in transactions.into_iter().rev() {
                let _ = tx.rollback().await;
            }
            return Err(error);
        }
    };
    let current = metadata
        .iter()
        .try_for_each(CurrentSharedOriginMetadataV1::check_current)
        .and_then(|()| replay.check_current());
    if let Err(error) = current {
        for tx in transactions.into_iter().rev() {
            let _ = tx.rollback().await;
        }
        return Err(error);
    }
    // No await, grant issue or writer reentry before the synchronous callback ends.
    let outcome = consume(&metadata, &replay);
    let origin_postchecks = metadata
        .iter()
        .map(CurrentSharedOriginMetadataV1::check_current)
        .collect();
    let replay_postcheck = replay.check_current();
    let mut release_postcheck = Ok(());
    for tx in transactions.into_iter().rev() {
        if let Err(error) = tx.rollback().await
            && release_postcheck.is_ok()
        {
            release_postcheck = Err(unavailable(error));
        }
    }
    Ok(SharedOriginsReplayOutcomeV1 {
        outcome,
        origin_postchecks,
        replay_postcheck,
        release_postcheck,
    })
}

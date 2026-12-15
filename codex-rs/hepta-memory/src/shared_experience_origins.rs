//! Bounded simultaneous original-source metadata. This supplies no purpose right.
use super::*;
use crate::FederationConsumerAccess;
use crate::SharedOriginOwnerV1;
use std::os::unix::fs::MetadataExt;

pub struct SharedOriginsMetadataOutcomeV1<T> {
    pub outcome: T,
    pub metadata_postchecks: Vec<Result<(), E>>,
    pub release_postcheck: Result<(), E>,
}

/// Hold every selected original SQL writer in one actual (agent,path) order.
/// The caller must independently supply current purpose rights for all sources.
/// Original expiry remains historical; policy/revision/content/citation changes
/// still refuse. No raw source body or authority is returned. Do not await in the
/// callback. Alias, source-count, content and elapsed bounds cover the whole set.
pub async fn with_current_shared_origins_metadata_v1<T>(
    consumer: &FederationConsumerAccess,
    origins: &[SharedOriginOwnerV1<'_>],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&[CurrentSharedOriginMetadataV1<'_>]) -> T,
) -> Result<SharedOriginsMetadataOutcomeV1<T>, E> {
    let started = Instant::now();
    if origins.is_empty()
        || origins.len() > 16
        || origins
            .iter()
            .map(|v| v.origin.source_count())
            .sum::<usize>()
            > 16
        || !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("aggregate metadata bounds".into()));
    }
    let mut identities = BTreeSet::new();
    let mut paths = BTreeSet::new();
    let mut order = Vec::with_capacity(origins.len());
    for (i, origin) in origins.iter().enumerate() {
        origin
            .origin
            .require_owner_consumer(origin.store.owner_agent_id(), consumer)?;
        if origin.access.agent_id() != origin.store.owner_agent_id() {
            return Err(E::AccessDenied("aggregate metadata owner access".into()));
        }
        let path = origin.store.path();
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
                "aggregate metadata canonical distinct database".into(),
            ));
        }
        order.push((origin.store.owner_agent_id().clone(), canonical, i));
    }
    order.sort();
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let mut transactions = Vec::with_capacity(origins.len());
    let prepared = tokio::time::timeout_at(deadline.into(), async {
        let mut entries: Vec<_> = (0..origins.len()).map(|_| None).collect();
        let mut remaining = budget.maximum_content_bytes;
        for (_, _, i) in order {
            let origin = &origins[i];
            transactions.push(
                origin
                    .store
                    .pool
                    .begin_with("BEGIN IMMEDIATE")
                    .await
                    .map_err(unavailable)?,
            );
            let tx = transactions
                .last_mut()
                .ok_or_else(|| E::Unavailable("aggregate metadata transaction missing".into()))?;
            entries[i] = Some(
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
        }
        entries
            .into_iter()
            .map(|entry| {
                entry.ok_or_else(|| E::Unavailable("aggregate metadata source missing".into()))
            })
            .collect::<Result<Vec<_>, E>>()
    })
    .await
    .unwrap_or_else(|_| {
        Err(E::Unavailable(
            "aggregate metadata acquisition deadline".into(),
        ))
    });
    let entries = match prepared {
        Ok(entries) => entries,
        Err(error) => {
            for tx in transactions.into_iter().rev() {
                let _ = tx.rollback().await;
            }
            return Err(error);
        }
    };
    if let Err(error) = entries
        .iter()
        .try_for_each(CurrentSharedOriginMetadataV1::check_current)
    {
        for tx in transactions.into_iter().rev() {
            let _ = tx.rollback().await;
        }
        return Err(error);
    }
    let outcome = consume(&entries);
    let metadata_postchecks = entries
        .iter()
        .map(CurrentSharedOriginMetadataV1::check_current)
        .collect();
    let mut release_postcheck = Ok(());
    for tx in transactions.into_iter().rev() {
        if let Err(error) = tx.rollback().await
            && release_postcheck.is_ok()
        {
            release_postcheck = Err(unavailable(error));
        }
    }
    Ok(SharedOriginsMetadataOutcomeV1 {
        outcome,
        metadata_postchecks,
        release_postcheck,
    })
}

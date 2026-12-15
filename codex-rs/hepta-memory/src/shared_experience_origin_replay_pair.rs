//! Exact original-source metadata plus an independent fresh Replay writer.
use super::super::origin::CurrentSharedOriginMetadataV1;
use super::super::origin::SharedReplayOriginV1;
use super::super::origin::read_current_metadata;
use super::*;
use std::os::unix::fs::MetadataExt;

pub struct SharedOriginOwnerV1<'a> {
    pub store: &'a CognitiveStore,
    pub access: &'a CognitiveAccess,
    pub origin: &'a SharedReplayOriginV1,
}

/// All entered results and every independent final boundary are retained.
pub struct SharedOriginReplayOutcomeV1<T> {
    pub outcome: T,
    pub origin_postcheck: Result<(), E>,
    pub replay_postcheck: Result<(), E>,
    pub release_postcheck: Result<(), E>,
}

/// This joins identity metadata and a new current Replay, not two Replay grants.
/// The caller still needs a separate current derived-purpose lease for the old
/// origin. Old expiry is not recreated as Replay. Same-agent distinct databases
/// are supported; aliases are refused. Both writers follow actual (agent,path)
/// order, with one content/time budget and at most sixteen source grants total.
pub async fn with_shared_origin_replay_pair_v1<T>(
    consumer: &FederationConsumerAccess,
    purpose: &SharedExperiencePurposeV1,
    origin: SharedOriginOwnerV1<'_>,
    replay: SharedReplayOwnerV1<'_>,
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CurrentSharedOriginMetadataV1<'_>, &SharedReplayConsumerEntryV1) -> T,
) -> Result<SharedOriginReplayOutcomeV1<T>, E> {
    let started = Instant::now();
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
        || replay.expected.is_empty()
        || origin.origin.source_count() + replay.expected.len() > 16
        || !matches!(purpose, SharedExperiencePurposeV1::Replay { .. })
    {
        return Err(E::Invalid("origin/Replay pair bounds/purpose".into()));
    }
    purpose.parts()?;
    origin
        .origin
        .require_owner_consumer(origin.store.owner_agent_id(), consumer)?;
    if origin.access.agent_id() != origin.store.owner_agent_id() {
        return Err(E::AccessDenied(
            "origin/Replay original owner access".into(),
        ));
    }
    let mut policies = BTreeSet::new();
    for expected in replay.expected {
        if expected.owner_id() != replay.store.owner_agent_id()
            || expected.consumer() != consumer
            || expected.purpose() != purpose
            || !policies.insert(expected.policy_id().as_str())
        {
            return Err(E::AccessDenied(
                "origin/Replay expected fresh binding".into(),
            ));
        }
    }
    let stores = [origin.store, replay.store];
    let mut paths = Vec::with_capacity(2);
    let mut ids = Vec::with_capacity(2);
    for store in stores {
        let path = store.path();
        let metadata = std::fs::symlink_metadata(path).map_err(unavailable)?;
        if !path.is_absolute() || !metadata.is_file() || metadata.nlink() != 1 {
            return Err(E::Invalid(
                "origin/Replay canonical single-link database".into(),
            ));
        }
        paths.push(path.canonicalize().map_err(unavailable)?);
        ids.push((metadata.dev(), metadata.ino()));
    }
    if paths[0] == paths[1] || ids[0] == ids[1] {
        return Err(E::Invalid("origin/Replay database alias".into()));
    }
    let key = |i: usize| (stores[i].owner_agent_id().as_str(), paths[i].as_path());
    let order = if key(0) < key(1) { [0, 1] } else { [1, 0] };
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let mut transactions = Vec::with_capacity(2);
    let prepared = tokio::time::timeout_at(deadline.into(), async {
        let mut remaining = budget.maximum_content_bytes;
        let mut metadata = None;
        let mut sources = Vec::new();
        for i in order {
            transactions.push(
                stores[i]
                    .pool
                    .begin_with("BEGIN IMMEDIATE")
                    .await
                    .map_err(unavailable)?,
            );
            let tx = transactions
                .last_mut()
                .ok_or_else(|| E::Unavailable("origin/Replay transaction missing".into()))?;
            if i == 0 {
                metadata = Some(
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
        let metadata = metadata.ok_or_else(|| E::Unavailable("origin metadata missing".into()))?;
        let replay = SharedReplayConsumerEntryV1 { sources, deadline };
        metadata.check_current()?;
        replay.check_current()?;
        Ok::<_, E>((metadata, replay))
    })
    .await
    .unwrap_or_else(|_| Err(E::Unavailable("origin/Replay acquisition deadline".into())));
    let (metadata, replay) = match prepared {
        Ok(entries) => entries,
        Err(error) => {
            for tx in transactions.into_iter().rev() {
                let _ = tx.rollback().await;
            }
            return Err(error);
        }
    };
    if let Err(error) = metadata
        .check_current()
        .and_then(|()| replay.check_current())
    {
        for tx in transactions.into_iter().rev() {
            let _ = tx.rollback().await;
        }
        return Err(error);
    }
    // No await, grant issue or writer reentry before the synchronous callback ends.
    let outcome = consume(&metadata, &replay);
    let origin_postcheck = metadata.check_current();
    let replay_postcheck = replay.check_current();
    let mut release_postcheck = Ok(());
    for tx in transactions.into_iter().rev() {
        if let Err(error) = tx.rollback().await
            && release_postcheck.is_ok()
        {
            release_postcheck = Err(unavailable(error));
        }
    }
    Ok(SharedOriginReplayOutcomeV1 {
        outcome,
        origin_postcheck,
        replay_postcheck,
        release_postcheck,
    })
}

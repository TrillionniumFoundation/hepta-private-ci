//! Current derived source + fresh Replay, retaining each original purpose.
use super::*;
use crate::cell_head_memory_source::bind_current_memory;
use codex_hepta_memory::SharedOriginOwnerV1;
use codex_hepta_memory::SharedReplayConsumerEntryV1;
use codex_hepta_memory::with_shared_origin_replay_pair_v1;
use std::os::unix::fs::MetadataExt;
use std::time::Duration;

/// Only the actual ordered pair constructor can create this joint live borrow.
pub struct CellHeadParentReplayEntryV1<'a> {
    fresh_owner: ParentUseSourceOwner,
    parent: &'a CellHeadParentUseEntryV1<'a>,
    fresh: &'a CellHeadMemoryReplayEntryV1<'a>,
}
impl CellHeadParentReplayEntryV1<'_> {
    pub(crate) fn fresh_source_owner(&self) -> Result<ParentUseSourceOwner> {
        self.check_current()?;
        Ok(self.fresh_owner.clone())
    }
    pub fn parent(&self) -> &CellHeadParentUseEntryV1<'_> {
        self.parent
    }
    pub fn fresh(&self) -> &CellHeadMemoryReplayEntryV1<'_> {
        self.fresh
    }
    pub fn check_current(&self) -> Result<()> {
        self.parent.check_current()?;
        self.fresh.check_current()?;
        Ok(())
    }
}
pub struct CellHeadPreparationReplayEntryV1<'a> {
    preparation: &'a CellHeadParentPreparationEntryV1<'a>,
    fresh: &'a CellHeadMemoryReplayEntryV1<'a>,
}
impl CellHeadPreparationReplayEntryV1<'_> {
    pub fn preparation(&self) -> &CellHeadParentPreparationEntryV1<'_> {
        self.preparation
    }
    pub fn fresh(&self) -> &CellHeadMemoryReplayEntryV1<'_> {
        self.fresh
    }
    pub fn check_current(&self) -> Result<()> {
        self.preparation.check_current()?;
        self.fresh.check_current()?;
        Ok(())
    }
}

pub struct CellHeadDerivedReplayPairOutcomeV1<T> {
    pub outcome: Result<T>,
    pub callback_entered: bool,
    pub authority_postcheck: Option<Result<()>>,
    pub derived_current_postcheck: Option<Result<()>>,
    pub owner_current_postchecks: [Result<()>; 2],
    pub origin_metadata_postcheck: std::result::Result<(), CognitiveStoreError>,
    pub replay_postcheck: std::result::Result<(), CognitiveStoreError>,
    pub release_postcheck: std::result::Result<(), CognitiveStoreError>,
}

/// One actual old ParentUse and a separate current fresh Replay. The fresh
/// entry's nested source/ModelUpdate checks also recheck the old actual lease.
pub async fn with_current_cell_head_parent_replay_v1<T>(
    owner: &HostCurrentCutMemoryV1,
    origin: &CellHeadParentUseOriginV1,
    request: &CellHeadParentUseRequestV1,
    lease: &CellHeadParentUseLeaseV1,
    fresh: CellHeadCurrentReplayRequestV1<'_>,
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CellHeadParentReplayEntryV1<'_>) -> T,
) -> Result<CellHeadDerivedReplayPairOutcomeV1<T>> {
    binding(origin, request)?;
    let fresh_owner = fresh.owner.parent_use_owner()?;
    let verifier = owner.authority.original_registry_verifier();
    lease.check_current(&verifier, origin, request)?;
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let mut entered = false;
    let mut result = with_origin_replay_current(
        owner,
        origin,
        &consumer,
        &fresh,
        budget,
        |metadata, check_old, raw_fresh, check_new| {
            let token = lease.token(&verifier, origin, request)?;
            let lease_digest = Digest32::of_bytes(&serde_json::to_vec(&(
                "hepta.cell-head.derived-parent-use.actual-lease.v1",
                verifier.owner_id(),
                token.lease(),
            ))?);
            let entry = CellHeadParentUseEntryV1 {
                metadata,
                origin,
                request,
                lease,
                verifier: &verifier,
                lease_digest,
                current: check_old,
            };
            entry.check_current()?;
            let outcome = verifier
                .with_verified_use(token, &binding(origin, request)?, || {
                    with_bound_fresh(
                        &fresh,
                        raw_fresh,
                        budget,
                        || {
                            entry.check_current()?;
                            check_new()
                        },
                        |new| {
                            entered = true;
                            consume(&CellHeadParentReplayEntryV1 {
                                fresh_owner,
                                parent: &entry,
                                fresh: new,
                            })
                        },
                    )
                })
                .map_err(|error| E::Authority(error.to_string()))?;
            Ok((
                outcome,
                lease.check_current(&verifier, origin, request),
                check_old(),
            ))
        },
    )
    .await?;
    result.callback_entered = entered;
    Ok(result)
}

/// Same lock order and fresh grant checks, but the old side is explicitly
/// Prepare. It does not manufacture ParentUse or ModelUpdate from this borrow.
pub async fn with_current_cell_head_preparation_replay_v1<T>(
    owner: &HostCurrentCutMemoryV1,
    origin: &CellHeadParentUseOriginV1,
    request: &CellHeadParentPreparationRequestV1,
    lease: &CellHeadParentPreparationLeaseV1,
    fresh: CellHeadCurrentReplayRequestV1<'_>,
    consume: impl FnOnce(&CellHeadPreparationReplayEntryV1<'_>) -> T,
) -> Result<CellHeadDerivedReplayPairOutcomeV1<T>> {
    preparation_binding(origin, request)?;
    let verifier = owner.authority.original_registry_verifier();
    lease.check_current(&verifier, origin, request)?;
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let mut entered = false;
    let mut result = with_origin_replay_current(
        owner,
        origin,
        &consumer,
        &fresh,
        request.budget,
        |metadata, check_old, raw_fresh, check_new| {
            run_preparation(
                origin,
                request,
                lease,
                &verifier,
                metadata,
                check_old,
                |entry| {
                    with_bound_fresh(
                        &fresh,
                        raw_fresh,
                        request.budget,
                        || {
                            entry.check_current()?;
                            check_new()
                        },
                        |new| {
                            entered = true;
                            consume(&CellHeadPreparationReplayEntryV1 {
                                preparation: entry,
                                fresh: new,
                            })
                        },
                    )
                },
            )
        },
    )
    .await?;
    result.callback_entered = entered;
    Ok(result)
}

fn with_bound_fresh<T>(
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

/// Private owner composition; a raw metadata entry never reaches callers
/// without the separate exact derived-purpose verifier in one of the wrappers.
async fn with_origin_replay_current<T>(
    owner: &HostCurrentCutMemoryV1,
    origin: &CellHeadParentUseOriginV1,
    consumer: &FederationConsumerAccess,
    fresh: &CellHeadCurrentReplayRequestV1<'_>,
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(
        &CurrentSharedOriginMetadataV1<'_>,
        &dyn Fn() -> Result<()>,
        &SharedReplayConsumerEntryV1,
        &dyn Fn() -> Result<()>,
    ) -> Result<(Result<T>, Result<()>, Result<()>)>,
) -> Result<CellHeadDerivedReplayPairOutcomeV1<T>> {
    if origin.owner != owner.parent_use_owner()?
        || !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("derived/Replay original owner/bounds"));
    }
    let purpose = fresh.target.purpose(consumer)?;
    fresh.owner.check_purpose(consumer, &purpose)?;
    let owners = [owner, fresh.owner];
    let paths = [
        owner.database_path().canonicalize()?,
        fresh.owner.database_path().canonicalize()?,
    ];
    let metadata = [
        std::fs::symlink_metadata(owner.database_path())?,
        std::fs::symlink_metadata(fresh.owner.database_path())?,
    ];
    if paths[0] == paths[1]
        || (metadata[0].dev(), metadata[0].ino()) == (metadata[1].dev(), metadata[1].ino())
        || metadata.iter().any(|m| !m.is_file() || m.nlink() != 1)
    {
        return Err(E::Invalid("derived/Replay duplicate or aliased database"));
    }
    let key = |i: usize| (owners[i].owner_agent_id().as_str(), paths[i].as_path());
    let locks = async {
        if key(0) < key(1) {
            let old = owner.begin_operation().await?;
            let new = fresh.owner.begin_operation().await?;
            Ok::<_, E>((old, new))
        } else {
            let new = fresh.owner.begin_operation().await?;
            let old = owner.begin_operation().await?;
            Ok::<_, E>((old, new))
        }
    };
    let _permits =
        tokio::time::timeout(Duration::from_micros(budget.maximum_elapsed_micros), locks)
            .await
            .map_err(|_| E::Fenced("derived/Replay Current mutex acquisition deadline"))??;
    owner.with_current(|current| owner.require_current(current))?;
    fresh
        .owner
        .with_current(|current| fresh.owner.require_current(current))?;
    let check_old = || owner.with_current(|current| owner.require_current(current));
    let check_new = || {
        fresh
            .owner
            .with_current(|current| fresh.owner.require_current(current))
    };
    let access = CognitiveAccess::agent_private(owner.owner_agent_id().clone());
    let mut current_postchecks = None;
    let result = with_shared_origin_replay_pair_v1(
        consumer,
        &purpose,
        SharedOriginOwnerV1 {
            store: &owner.store,
            access: &access,
            origin: &origin.sources,
        },
        SharedReplayOwnerV1 {
            store: &fresh.owner.store,
            expected: fresh.expected,
        },
        budget,
        |metadata, replay| {
            let outcome = consume(metadata, &check_old, replay, &check_new);
            // Preserve both checks even when the callback refused or failed.
            current_postchecks = Some([check_old(), check_new()]);
            outcome
        },
    )
    .await?;
    let (outcome, authority_postcheck, derived_current_postcheck) = match result.outcome {
        Ok((outcome, authority, current)) => (outcome, Some(authority), Some(current)),
        Err(error) => (Err(error), None, None),
    };
    Ok(CellHeadDerivedReplayPairOutcomeV1 {
        outcome,
        callback_entered: false,
        authority_postcheck,
        derived_current_postcheck,
        owner_current_postchecks: current_postchecks
            .ok_or(E::Fenced("derived/Replay callback did not return"))?,
        origin_metadata_postcheck: result.origin_postcheck,
        replay_postcheck: result.replay_postcheck,
        release_postcheck: result.release_postcheck,
    })
}

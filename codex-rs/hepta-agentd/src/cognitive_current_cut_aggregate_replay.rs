//! Two inherited current purposes and an independent actual fresh Replay.
use super::*;

pub struct CellHeadSourceAuthorityParentReplayEntryV1<'a> {
    fresh_owner: ParentUseSourceOwner,
    parent: &'a CellHeadSourceAuthorityEntryV1<'a>,
    fresh: &'a CellHeadMemoryReplayEntryV1<'a>,
}
impl CellHeadSourceAuthorityParentReplayEntryV1<'_> {
    pub fn parent(&self) -> &CellHeadSourceAuthorityEntryV1<'_> {
        self.parent
    }
    pub fn fresh(&self) -> &CellHeadMemoryReplayEntryV1<'_> {
        self.fresh
    }
    pub(crate) fn fresh_source_owner(&self) -> Result<ParentUseSourceOwner> {
        self.check_current()?;
        Ok(self.fresh_owner.clone())
    }
    pub fn check_current(&self) -> Result<()> {
        self.parent.check_current()?;
        self.fresh.check_current()?;
        Ok(())
    }
}
pub struct CellHeadSourceAuthorityPreparationReplayEntryV1<'a> {
    preparation: &'a CellHeadSourceAuthorityPreparationEntryV1<'a>,
    fresh: &'a CellHeadMemoryReplayEntryV1<'a>,
}
impl CellHeadSourceAuthorityPreparationReplayEntryV1<'_> {
    pub fn preparation(&self) -> &CellHeadSourceAuthorityPreparationEntryV1<'_> {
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
pub struct CellHeadSourceAuthorityReplayOutcomeV1<T> {
    pub outcome: Result<T>,
    pub callback_entered: bool,
    pub authority_postchecks: Option<[Result<()>; 2]>,
    pub owner_current_postchecks: [Result<()>; 3],
    pub origin_metadata_postchecks: Vec<std::result::Result<(), CognitiveStoreError>>,
    pub replay_postcheck: std::result::Result<(), CognitiveStoreError>,
    pub release_postcheck: std::result::Result<(), CognitiveStoreError>,
}
#[path = "cognitive_current_cut_aggregate_replay_current.rs"]
mod current;
#[path = "cognitive_current_cut_aggregate_replay_preparation.rs"]
mod preparation;
pub use preparation::with_current_cell_head_source_authority_preparation_replay_v1;

pub async fn with_current_cell_head_source_authority_parent_replay_v1<T>(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
    owners: [CellHeadSourceAuthorityOwnerV1<'_>; 2],
    fresh: CellHeadCurrentReplayRequestV1<'_>,
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CellHeadSourceAuthorityParentReplayEntryV1<'_>) -> T,
) -> Result<CellHeadSourceAuthorityReplayOutcomeV1<T>> {
    let deadline = current::deadline(budget)?;
    let bindings = aggregate_bindings(origin, request)?;
    let domains = origin.domains();
    let verifiers = [
        owners[0].owner.authority.original_registry_verifier(),
        owners[1].owner.authority.original_registry_verifier(),
    ];
    for i in 0..2 {
        owners[i]
            .lease
            .check(&verifiers[i], domains[i].0, &bindings[i])?;
    }
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let fresh_owner = fresh.owner.parent_use_owner()?;
    let mut entered = false;
    let mut posts = None;
    let mut result = current::with_current(
        [owners[0].owner, owners[1].owner],
        origin,
        &consumer,
        &fresh,
        budget,
        deadline,
        |metadata, check_old, raw_fresh, check_new| {
            let outcome = (|| {
                let tokens = [
                    owners[0]
                        .lease
                        .token(&verifiers[0], domains[0].0, &bindings[0])?,
                    owners[1]
                        .lease
                        .token(&verifiers[1], domains[1].0, &bindings[1])?,
                ];
                let digest = |i: usize| -> Result<Digest32> {
                    Ok(Digest32::of_bytes(&serde_json::to_vec(&(
                        "hepta.cell-head.aggregate-parent-use.actual-lease.v1",
                        i,
                        domains[i].0,
                        verifiers[i].owner_id(),
                        tokens[i].lease(),
                    ))?))
                };
                let entry = CellHeadSourceAuthorityEntryV1 {
                    metadata,
                    origin,
                    request,
                    leases: [owners[0].lease, owners[1].lease],
                    verifiers: &verifiers,
                    bindings: &bindings,
                    lease_digests: [digest(0)?, digest(1)?],
                    current: check_old,
                };
                entry.check_current()?;
                let [t0, t1] = tokens;
                verifiers[0]
                    .with_verified_use(t0, &bindings[0], || {
                        verifiers[1]
                            .with_verified_use(t1, &bindings[1], || {
                                current::with_fresh(
                                    &fresh,
                                    raw_fresh,
                                    budget,
                                    || {
                                        entry.check_current()?;
                                        check_new()
                                    },
                                    |fresh| {
                                        entered = true;
                                        consume(&CellHeadSourceAuthorityParentReplayEntryV1 {
                                            fresh_owner,
                                            parent: &entry,
                                            fresh,
                                        })
                                    },
                                )
                            })
                            .map_err(|error| E::Authority(error.to_string()))?
                    })
                    .map_err(|error| E::Authority(error.to_string()))?
            })();
            posts = Some([
                owners[0]
                    .lease
                    .check(&verifiers[0], domains[0].0, &bindings[0]),
                owners[1]
                    .lease
                    .check(&verifiers[1], domains[1].0, &bindings[1]),
            ]);
            outcome
        },
    )
    .await?;
    result.callback_entered = entered;
    result.authority_postchecks = posts;
    Ok(result)
}

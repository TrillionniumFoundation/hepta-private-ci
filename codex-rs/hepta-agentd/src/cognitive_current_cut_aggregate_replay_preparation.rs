//! Both inherited Prepare grants and current fresh Replay.
use super::*;

pub async fn with_current_cell_head_source_authority_preparation_replay_v1<T>(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadParentPreparationRequestV1,
    owners: [CellHeadSourceAuthorityPreparationOwnerV1<'_>; 2],
    fresh: CellHeadCurrentReplayRequestV1<'_>,
    consume: impl FnOnce(&CellHeadSourceAuthorityPreparationReplayEntryV1<'_>) -> T,
) -> Result<CellHeadSourceAuthorityReplayOutcomeV1<T>> {
    let budget = request.budget;
    let deadline = current::deadline(budget)?;
    let bindings = aggregate_preparation_bindings(origin, request)?;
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

    let mut entered = false;
    let mut posts = None;
    let mut result =
        current::with_current(
            [owners[0].owner, owners[1].owner],
            origin,
            &consumer,
            &fresh,
            budget,
            deadline,
            |metadata, check_old, raw_fresh, check_new| {
                let outcome =
                    (|| {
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
                                "hepta.cell-head.aggregate-prepare-successor.actual-lease.v1",
                                i,
                                domains[i].0,
                                verifiers[i].owner_id(),
                                tokens[i].lease(),
                            ))?))
                        };
                        let entry = CellHeadSourceAuthorityPreparationEntryV1 {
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
                                verifiers[1].with_verified_use(t1, &bindings[1], || {
                        current::with_fresh(&fresh, raw_fresh, budget,
                            || { entry.check_current()?; check_new() },
                            |fresh| {
                                entered = true;
                                consume(&CellHeadSourceAuthorityPreparationReplayEntryV1 {
                                    preparation: &entry, fresh
                                })
                            },
                        )
                    }).map_err(|error| E::Authority(error.to_string()))?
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

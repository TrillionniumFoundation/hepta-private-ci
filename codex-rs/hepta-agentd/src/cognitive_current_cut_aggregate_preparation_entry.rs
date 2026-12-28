//! Actual simultaneous metadata/Current owners, then separate original leases.
use super::*;
use codex_hepta_memory::SharedOriginOwnerV1;
use codex_hepta_memory::with_current_shared_origins_metadata_v1;
use std::os::unix::fs::MetadataExt;
use std::time::Duration;
use std::time::Instant;

/// No owner is inferred from serialized IDs. The actual selected host owner
/// must match the complete committed original domain, including recovery root.
pub async fn with_current_cell_head_source_authority_preparation_v1<T>(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadParentPreparationRequestV1,
    owners: [CellHeadSourceAuthorityPreparationOwnerV1<'_>; 2],
    consume: impl FnOnce(&CellHeadSourceAuthorityPreparationEntryV1<'_>) -> T,
) -> Result<CellHeadSourceAuthorityOutcomeV1<T>> {
    let started = Instant::now();
    let budget = request.budget;
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("aggregate owner bounds"));
    }
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let bindings = aggregate_preparation_bindings(origin, request)?;
    let domains = origin.domains();
    for (i, selected) in owners.iter().enumerate() {
        if selected.owner.parent_use_owner()? != *domains[i].0 {
            return Err(E::Invalid("aggregate original owner/domain/recovery"));
        }
    }
    let verifiers = [
        owners[0].owner.authority.original_registry_verifier(),
        owners[1].owner.authority.original_registry_verifier(),
    ];
    for i in 0..2 {
        owners[i]
            .lease
            .check(&verifiers[i], domains[i].0, &bindings[i])?;
    }
    let paths = [
        owners[0].owner.database_path().canonicalize()?,
        owners[1].owner.database_path().canonicalize()?,
    ];
    let metadata = [
        std::fs::symlink_metadata(owners[0].owner.database_path())?,
        std::fs::symlink_metadata(owners[1].owner.database_path())?,
    ];
    if paths[0] == paths[1]
        || (metadata[0].dev(), metadata[0].ino()) == (metadata[1].dev(), metadata[1].ino())
        || metadata.iter().any(|v| !v.is_file() || v.nlink() != 1)
        || paths
            .iter()
            .zip(owners.iter())
            .any(|(p, o)| p != o.owner.database_path())
    {
        return Err(E::Invalid("aggregate distinct canonical database"));
    }
    let key = |i: usize| {
        (
            owners[i].owner.owner_agent_id().as_str(),
            paths[i].as_path(),
        )
    };
    let locks = async {
        if key(0) < key(1) {
            let a = owners[0].owner.begin_operation().await?;
            let b = owners[1].owner.begin_operation().await?;
            Ok::<_, E>((a, b))
        } else {
            let b = owners[1].owner.begin_operation().await?;
            let a = owners[0].owner.begin_operation().await?;
            Ok::<_, E>((a, b))
        }
    };
    let _permits = tokio::time::timeout_at(deadline.into(), locks)
        .await
        .map_err(|_| E::Fenced("aggregate Current mutex deadline"))??;
    owners[0]
        .owner
        .with_current(|current| owners[0].owner.require_current(current))?;
    owners[1]
        .owner
        .with_current(|current| owners[1].owner.require_current(current))?;
    let check = || {
        if Instant::now() >= deadline {
            return [
                Err(E::Fenced("aggregate total current deadline")),
                Err(E::Fenced("aggregate total current deadline")),
            ];
        }
        [
            owners[0]
                .owner
                .with_current(|current| owners[0].owner.require_current(current)),
            owners[1]
                .owner
                .with_current(|current| owners[1].owner.require_current(current)),
        ]
    };
    let access = [
        CognitiveAccess::agent_private(owners[0].owner.owner_agent_id().clone()),
        CognitiveAccess::agent_private(owners[1].owner.owner_agent_id().clone()),
    ];
    let sources = [
        SharedOriginOwnerV1 {
            store: &owners[0].owner.store,
            access: &access[0],
            origin: domains[0].1,
        },
        SharedOriginOwnerV1 {
            store: &owners[1].owner.store,
            access: &access[1],
            origin: domains[1].1,
        },
    ];
    let remaining = u64::try_from(
        deadline
            .saturating_duration_since(Instant::now())
            .as_micros(),
    )
    .map_err(|_| E::Invalid("aggregate remaining budget"))?;
    if remaining == 0 {
        return Err(E::Fenced("aggregate Current acquisition exhausted budget"));
    }
    let consumer = FederationConsumerAccess::new(
        request.consumer_agent.clone(),
        request.consumer_workspace.clone(),
    );
    let mut entered = false;
    let mut posts = None;
    let result = with_current_shared_origins_metadata_v1(
        &consumer,
        &sources,
        SharedReplayConsumerBudgetV1 {
            maximum_content_bytes: budget.maximum_content_bytes,
            maximum_elapsed_micros: remaining,
        },
        |metadata| {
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
                    current: &check,
                };
                entry.check_current()?;
                let [t0, t1] = tokens;
                verifiers[0]
                    .with_verified_use(t0, &bindings[0], || {
                        verifiers[1]
                            .with_verified_use(t1, &bindings[1], || {
                                entered = true;
                                consume(&entry)
                            })
                            .map_err(|error| E::Authority(error.to_string()))
                    })
                    .map_err(|error| E::Authority(error.to_string()))?
            })();
            // No postcheck overwrites an already entered callback's outcome.
            posts = Some((
                [
                    owners[0]
                        .lease
                        .check(&verifiers[0], domains[0].0, &bindings[0]),
                    owners[1]
                        .lease
                        .check(&verifiers[1], domains[1].0, &bindings[1]),
                ],
                check(),
            ));
            outcome
        },
    )
    .await?;
    let (authority_postchecks, current_postchecks) =
        posts.ok_or(E::Fenced("aggregate callback did not return"))?;
    Ok(CellHeadSourceAuthorityOutcomeV1 {
        outcome: result.outcome,
        callback_entered: entered,
        authority_postchecks,
        current_postchecks,
        metadata_postchecks: result.metadata_postchecks,
        release_postcheck: result.release_postcheck,
    })
}

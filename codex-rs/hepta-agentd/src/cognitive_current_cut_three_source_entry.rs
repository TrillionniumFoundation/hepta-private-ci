//! Three real Current owners and metadata writers in one global lock order.
use super::*;
use codex_hepta_memory::SharedOriginOwnerV1;
use codex_hepta_memory::with_current_shared_origins_metadata_v1;
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::os::unix::fs::MetadataExt;
use std::time::Duration;
use std::time::Instant;

pub async fn with_current_cell_head_three_source_authority_v1<T>(
    origin: &CellHeadThreeSourceAuthorityOriginV1,
    request: &CellHeadSourceAuthorityUseRequestV1,
    owners: [CellHeadThreeSourceAuthorityOwnerV1<'_>; 3],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CellHeadThreeSourceAuthorityEntryV1<'_>) -> T,
) -> Result<CellHeadThreeSourceAuthorityOutcomeV1<T>> {
    let started = Instant::now();
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("three-source owner bounds"));
    }
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let bindings = three_source_bindings(origin, request)?;
    let domains = origin.domains();
    let verifiers = [
        owners[0].owner.authority.original_registry_verifier(),
        owners[1].owner.authority.original_registry_verifier(),
        owners[2].owner.authority.original_registry_verifier(),
    ];
    for i in 0..3 {
        if owners[i].owner.parent_use_owner()? != *domains[i].0 {
            return Err(E::Invalid(
                "three-source exact original owner/domain/recovery",
            ));
        }
        owners[i]
            .lease
            .check(&verifiers[i], domains[i].0, &bindings[i])?;
    }
    let mut identities = BTreeSet::new();
    let mut paths = BTreeSet::new();
    let mut order = Vec::with_capacity(3);
    for (i, selected) in owners.iter().enumerate() {
        let path = selected.owner.database_path();
        let canonical = path.canonicalize()?;
        let metadata = std::fs::symlink_metadata(path)?;
        if canonical != path
            || !metadata.is_file()
            || metadata.nlink() != 1
            || !paths.insert(canonical.clone())
            || !identities.insert((metadata.dev(), metadata.ino()))
        {
            return Err(E::Invalid("three-source distinct canonical database"));
        }
        order.push((selected.owner.owner_agent_id().clone(), canonical, i));
    }
    order.sort();
    let locks = async {
        let mut guards = Vec::with_capacity(3);
        for (_, _, i) in &order {
            guards.push((*i, owners[*i].owner.current.lock().await));
        }
        guards
    };
    let mut guards = tokio::time::timeout_at(deadline.into(), locks)
        .await
        .map_err(|_| E::Fenced("three-source Current mutex deadline"))?;
    for (i, guard) in &mut guards {
        owners[*i].owner.require_current(guard)?;
    }
    let states: Vec<_> = guards
        .iter_mut()
        .map(|(i, guard)| (*i, RefCell::new(&mut **guard)))
        .collect();
    let check_one = |i: usize| {
        if Instant::now() >= deadline {
            return Err(E::Fenced("three-source total Current deadline"));
        }
        let state = states
            .iter()
            .find(|(index, _)| *index == i)
            .ok_or(E::Fenced("three-source Current owner missing"))?;
        owners[i].owner.require_current(&mut state.1.borrow_mut())
    };
    let check = || [check_one(0), check_one(1), check_one(2)];
    let access: Vec<_> = owners
        .iter()
        .map(|o| CognitiveAccess::agent_private(o.owner.owner_agent_id().clone()))
        .collect();
    let sources: Vec<_> = owners
        .iter()
        .enumerate()
        .map(|(i, o)| SharedOriginOwnerV1 {
            store: &o.owner.store,
            access: &access[i],
            origin: domains[i].1,
        })
        .collect();
    let remaining = u64::try_from(
        deadline
            .saturating_duration_since(Instant::now())
            .as_micros(),
    )
    .map_err(|_| E::Invalid("three-source remaining budget"))?;
    if remaining == 0 {
        return Err(E::Fenced(
            "three-source Current acquisition exhausted budget",
        ));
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
                    owners[2]
                        .lease
                        .token(&verifiers[2], domains[2].0, &bindings[2])?,
                ];
                let digest = |i: usize| -> Result<Digest32> {
                    Ok(Digest32::of_bytes(&serde_json::to_vec(&(
                        "hepta.cell-head.three-source-parent-use.actual-lease.v1",
                        i,
                        domains[i].0,
                        verifiers[i].owner_id(),
                        tokens[i].lease(),
                    ))?))
                };
                let entry = CellHeadThreeSourceAuthorityEntryV1 {
                    metadata,
                    origin,
                    request,
                    leases: [owners[0].lease, owners[1].lease, owners[2].lease],
                    verifiers: &verifiers,
                    bindings: &bindings,
                    lease_digests: [digest(0)?, digest(1)?, digest(2)?],
                    current: &check,
                };
                entry.check_current()?;
                let [t0, t1, t2] = tokens;
                verifiers[0]
                    .with_verified_use(t0, &bindings[0], || {
                        verifiers[1]
                            .with_verified_use(t1, &bindings[1], || {
                                verifiers[2]
                                    .with_verified_use(t2, &bindings[2], || {
                                        entered = true;
                                        consume(&entry)
                                    })
                                    .map_err(|error| E::Authority(error.to_string()))
                            })
                            .map_err(|error| E::Authority(error.to_string()))?
                    })
                    .map_err(|error| E::Authority(error.to_string()))?
            })();
            posts = Some((
                [
                    owners[0]
                        .lease
                        .check(&verifiers[0], domains[0].0, &bindings[0]),
                    owners[1]
                        .lease
                        .check(&verifiers[1], domains[1].0, &bindings[1]),
                    owners[2]
                        .lease
                        .check(&verifiers[2], domains[2].0, &bindings[2]),
                ],
                check(),
            ));
            outcome
        },
    )
    .await?;
    let (authority_postchecks, current_postchecks) =
        posts.ok_or(E::Fenced("three-source callback absent"))?;
    Ok(CellHeadThreeSourceAuthorityOutcomeV1 {
        outcome: result.outcome,
        callback_entered: entered,
        authority_postchecks,
        current_postchecks,
        metadata_postchecks: result.metadata_postchecks,
        release_postcheck: result.release_postcheck,
    })
}

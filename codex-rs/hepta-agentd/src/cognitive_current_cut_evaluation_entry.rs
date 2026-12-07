//! Actual simultaneous metadata/Current owners, then separate original leases.
use super::*;
use codex_hepta_memory::SharedOriginOwnerV1;
use codex_hepta_memory::with_current_shared_origins_metadata_v1;
use std::cell::RefCell;
use std::os::unix::fs::MetadataExt;
use std::time::Duration;
use std::time::Instant;

/// No owner is inferred from serialized IDs. The actual selected host owner
/// must match the complete committed original domain, including recovery root.
pub async fn with_current_cell_head_evaluation_v1<T>(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadEvaluationUseRequestV1,
    owners: [CellHeadEvaluationOwnerV1<'_>; 2],
    consume: impl FnOnce(&CellHeadEvaluationEntryV1<'_>) -> T,
) -> Result<CellHeadEvaluationOutcomeV1<T>> {
    let started = Instant::now();
    let additional_purpose = || Ok(());
    let (outcome, _) = with_current_evaluation_guarded(
        origin,
        request,
        owners,
        started,
        &additional_purpose,
        consume,
    )
    .await?;
    Ok(outcome)
}

/// Private extension: the public paired entry supplies its earliest start and
/// a real extra purpose check, never another Current/metadata owner acquisition.
pub(super) async fn with_current_evaluation_guarded<T>(
    origin: &CellHeadSourceAuthorityOriginV1,
    request: &CellHeadEvaluationUseRequestV1,
    owners: [CellHeadEvaluationOwnerV1<'_>; 2],
    started: Instant,
    additional_purpose: &dyn Fn() -> Result<()>,
    consume: impl FnOnce(&CellHeadEvaluationEntryV1<'_>) -> T,
) -> Result<(CellHeadEvaluationOutcomeV1<T>, Result<()>)> {
    let budget = request.budget;
    if !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("derived Evaluation owner bounds"));
    }
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let bindings = evaluation_bindings(origin, request)?;
    let domains = origin.domains();
    for (i, selected) in owners.iter().enumerate() {
        if selected.owner.parent_use_owner()? != *domains[i].0 {
            return Err(E::Invalid(
                "derived Evaluation original owner/domain/recovery",
            ));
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
    additional_purpose()?;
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
        return Err(E::Invalid("derived Evaluation distinct canonical database"));
    }
    let key = |i: usize| {
        (
            owners[i].owner.owner_agent_id().as_str(),
            paths[i].as_path(),
        )
    };
    let locks = async {
        if key(0) < key(1) {
            let a = owners[0].owner.current.lock().await;
            let b = owners[1].owner.current.lock().await;
            (a, b)
        } else {
            let b = owners[1].owner.current.lock().await;
            let a = owners[0].owner.current.lock().await;
            (a, b)
        }
    };
    let (mut a, mut b) = tokio::time::timeout_at(deadline.into(), locks)
        .await
        .map_err(|_| E::Fenced("derived Evaluation Current mutex deadline"))?;
    owners[0].owner.require_current(&mut a)?;
    owners[1].owner.require_current(&mut b)?;
    let a = RefCell::new(&mut *a);
    let b = RefCell::new(&mut *b);
    let check = || {
        if Instant::now() >= deadline {
            return [
                Err(E::Fenced("derived Evaluation total current deadline")),
                Err(E::Fenced("derived Evaluation total current deadline")),
            ];
        }
        let checks = [
            owners[0].owner.require_current(&mut a.borrow_mut()),
            owners[1].owner.require_current(&mut b.borrow_mut()),
        ];
        if Instant::now() >= deadline {
            checks
                .map(|check| check.and(Err(E::Fenced("derived Evaluation total current deadline"))))
        } else {
            checks
        }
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
    .map_err(|_| E::Invalid("derived Evaluation remaining budget"))?;
    if remaining == 0 {
        return Err(E::Fenced(
            "derived Evaluation Current acquisition exhausted budget",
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
                ];
                let digest = |i: usize| -> Result<Digest32> {
                    Ok(Digest32::of_bytes(&serde_json::to_vec(&(
                        "hepta.cell-head.derived-evaluation.actual-lease.v1",
                        i,
                        domains[i].0,
                        verifiers[i].owner_id(),
                        tokens[i].lease(),
                    ))?))
                };
                let entry = CellHeadEvaluationEntryV1 {
                    metadata,
                    origin,
                    request,
                    leases: [owners[0].lease, owners[1].lease],
                    verifiers: &verifiers,
                    bindings: &bindings,
                    lease_digests: [digest(0)?, digest(1)?],
                    current: &check,
                    additional_purpose,
                };
                entry.check_current()?;
                let [t0, t1] = tokens;
                verifiers[0]
                    .with_verified_use(t0, &bindings[0], || {
                        verifiers[1]
                            .with_verified_use(t1, &bindings[1], || {
                                entry.check_current()?;
                                entered = true;
                                Ok(consume(&entry))
                            })
                            .map_err(|error| E::Authority(error.to_string()))?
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
                additional_purpose(),
            ));
            outcome
        },
    )
    .await?;
    let ([authority_a, authority_b], [current_a, current_b], additional_before_release) =
        posts.ok_or(E::Fenced("derived Evaluation callback did not return"))?;
    // SQL release is asynchronous. It cannot extend the whole-entry deadline
    // or hide a revocation that occurred after the synchronous callback posts.
    // Preserve both the original outcome and every earlier failed postcheck.
    let authority_postchecks = [
        authority_a.and(
            owners[0]
                .lease
                .check(&verifiers[0], domains[0].0, &bindings[0]),
        ),
        authority_b.and(
            owners[1]
                .lease
                .check(&verifiers[1], domains[1].0, &bindings[1]),
        ),
    ];
    let [released_a, released_b] = check();
    // Still inside both original Current guards after SQL release. In the pair
    // profile this is the independent baseline A permission, not another lock.
    let additional_postcheck = additional_before_release.and(additional_purpose());
    let elapsed_nanos = started.elapsed().as_nanos();
    let current_postchecks = [current_a.and(released_a), current_b.and(released_b)].map(|check| {
        if elapsed_nanos >= u128::from(budget.maximum_elapsed_micros) * 1000 {
            check.and(Err(E::Fenced(
                "derived Evaluation whole-entry release deadline",
            )))
        } else {
            check
        }
    });
    Ok((
        CellHeadEvaluationOutcomeV1 {
            outcome: result.outcome,
            callback_entered: entered,
            elapsed_nanos,
            authority_postchecks,
            current_postchecks,
            metadata_postchecks: result.metadata_postchecks,
            release_postcheck: result.release_postcheck,
        },
        additional_postcheck,
    ))
}

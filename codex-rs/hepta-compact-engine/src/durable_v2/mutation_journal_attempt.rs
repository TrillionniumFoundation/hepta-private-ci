use super::*;
use crate::durable_v2::durable::verify_publication_fence;

pub(in crate::durable_v2) async fn prepare(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
    fence: &PublicationFenceV2,
    operation_manifest: Digest32,
    effect: EffectStateV4,
) -> Result<MutationAttemptV4, DurableCompactionError> {
    identity.validate()?;
    verify_publication_fence(connection, &identity.owner, fence).await?;
    let known_manifest: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM compaction_manifest_log_v2
         WHERE owner_id = ? AND manifest_digest = ? AND root_key_digest = ?)",
    )
    .bind(&identity.owner)
    .bind(operation_manifest.to_string())
    .bind(fence.root_key_digest.to_string())
    .fetch_one(&mut *connection)
    .await?;
    if !known_manifest {
        return Err(conflict("mutation original manifest lost its owner root"));
    }
    let management = read_registry(connection, identity).await?;
    let mut historical_completion = None;
    match management {
        None => {
            if !matches!(effect, EffectStateV4::Absent) {
                return Err(corrupt("existing effect lost its mutation key"));
            }
            sqlx::query(
                "INSERT INTO compaction_mutation_keys_v4
                 (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
                  origin_version, management, legacy_terminal_at_unix_seconds,
                  journal_owner_id, journal_operation_id)
                 VALUES (?, ?, ?, ?, ?, 4, 'managed', NULL, ?, ?)",
            )
            .bind(&identity.owner)
            .bind(&identity.operation)
            .bind(identity.kind.label())
            .bind(identity.target.to_string())
            .bind(identity.auxiliary.to_string())
            .bind(&identity.owner)
            .bind(&identity.operation)
            .execute(&mut *connection)
            .await?;
            insert_attempt(connection, identity, fence, operation_manifest).await?;
        }
        Some(Management::Legacy(Some(original_time))) => {
            if !matches!(effect, EffectStateV4::Committed(time) if time == original_time) {
                return Err(corrupt(
                    "legacy terminal operation differs from its actual effect",
                ));
            }
            return Ok(MutationAttemptV4 {
                identity: identity.clone(),
                management: Management::Legacy(Some(original_time)),
                attempt: None,
                historical_completion: None,
            });
        }
        Some(Management::Legacy(None)) => {
            if identity.kind != Kind::Publish || !matches!(effect, EffectStateV4::Pending) {
                return Err(corrupt(
                    "only a verified pending publication may adopt its legacy key",
                ));
            }
            let changed = sqlx::query(
                "UPDATE compaction_mutation_keys_v4
                 SET management = 'managed', journal_owner_id = ?, journal_operation_id = ?
                 WHERE owner_id = ? AND operation_id = ? AND operation_kind = ?
                   AND target_digest = ? AND auxiliary_digest = ? AND origin_version = 2
                   AND management = 'legacy' AND legacy_terminal_at_unix_seconds IS NULL
                   AND journal_owner_id IS NULL AND journal_operation_id IS NULL",
            )
            .bind(&identity.owner)
            .bind(&identity.operation)
            .bind(&identity.owner)
            .bind(&identity.operation)
            .bind(identity.kind.label())
            .bind(identity.target.to_string())
            .bind(identity.auxiliary.to_string())
            .execute(&mut *connection)
            .await?
            .rows_affected();
            if changed != 1 {
                return Err(conflict(
                    "legacy operation adoption lost its exact identity",
                ));
            }
            insert_attempt(connection, identity, fence, operation_manifest).await?;
        }
        Some(Management::Managed) => {
            let old = read_attempt(connection, identity).await?;
            if old.root != fence.root_key_digest
                || (old.state == State::Prepared && old.manifest != operation_manifest)
            {
                return Err(conflict("mutation original root or manifest changed"));
            }
            let original_known: bool = sqlx::query_scalar(
                "SELECT EXISTS(SELECT 1 FROM compaction_manifest_log_v2
                 WHERE owner_id = ? AND manifest_digest = ? AND root_key_digest = ?)",
            )
            .bind(&identity.owner)
            .bind(old.manifest.to_string())
            .bind(old.root.to_string())
            .fetch_one(&mut *connection)
            .await?;
            if !original_known {
                return Err(corrupt("mutation lost its original signed manifest"));
            }
            match old.state {
                State::Quarantined => return Err(conflict("quarantined mutation cannot continue")),
                State::Committed(committed_at) => {
                    let EffectStateV4::Committed(effect_time) = effect else {
                        return Err(corrupt("terminal mutation lacks its actual effect"));
                    };
                    if identity.kind != Kind::Revoke
                        && committed_at != effect_time
                        && !original::original_terminal_is_unchanged(connection, &old).await?
                    {
                        return Err(corrupt(
                            "terminal mutation differs from its original effect time",
                        ));
                    }
                    return Ok(MutationAttemptV4 {
                        identity: identity.clone(),
                        management: Management::Managed,
                        attempt: Some(old),
                        historical_completion: None,
                    });
                }
                State::Prepared => {
                    let imported = original::is_imported(connection, identity).await?;
                    historical_completion = match effect {
                        EffectStateV4::Committed(time) if imported => Some(time),
                        _ => None,
                    };
                    // The original V3 API committed preparation separately from
                    // business writes and completion. Only exact imported rows
                    // retain these two legitimate crash windows. No new managed
                    // row can use this rule to repair missing business evidence.
                    let effect_matches = matches!(effect, EffectStateV4::Pending)
                        || (imported && matches!(effect, EffectStateV4::Absent))
                        || historical_completion.is_some();
                    if !effect_matches
                        || old.epoch > fence.lease_epoch
                        || (old.epoch == fence.lease_epoch && old.token != fence.lease_token_digest)
                        || old.execution_now > fence.now_unix_seconds
                    {
                        return Err(conflict("prepared mutation effect, lease or time changed"));
                    }
                    refresh_attempt(connection, &old, fence).await?;
                }
            }
        }
    }
    Ok(MutationAttemptV4 {
        identity: identity.clone(),
        management: Management::Managed,
        attempt: Some(read_attempt(connection, identity).await?),
        historical_completion,
    })
}

async fn insert_attempt(
    connection: &mut SqliteConnection,
    identity: &OperationIdentityV4,
    fence: &PublicationFenceV2,
    manifest: Digest32,
) -> Result<(), DurableCompactionError> {
    sqlx::query(
        "INSERT INTO compaction_mutation_fences_v4
         (owner_id, operation_id, operation_kind, target_digest, auxiliary_digest,
          root_key_digest, manifest_digest, lease_token_digest, lease_epoch,
          execution_now_unix_seconds, guard_revision, state, committed_at_unix_seconds)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'prepared', NULL)",
    )
    .bind(&identity.owner)
    .bind(&identity.operation)
    .bind(identity.kind.label())
    .bind(identity.target.to_string())
    .bind(identity.auxiliary.to_string())
    .bind(fence.root_key_digest.to_string())
    .bind(manifest.to_string())
    .bind(fence.lease_token_digest.to_string())
    .bind(integer(fence.lease_epoch)?)
    .bind(integer(fence.now_unix_seconds)?)
    .execute(&mut *connection)
    .await?;
    Ok(())
}

async fn refresh_attempt(
    connection: &mut SqliteConnection,
    old: &Attempt,
    fence: &PublicationFenceV2,
) -> Result<(), DurableCompactionError> {
    let revision = old
        .revision
        .checked_add(1)
        .ok_or_else(|| conflict("mutation revision exhausted"))?;
    let changed = sqlx::query(
        "UPDATE compaction_mutation_fences_v4 SET lease_token_digest = ?, lease_epoch = ?,
                execution_now_unix_seconds = ?, guard_revision = ?
         WHERE owner_id = ? AND operation_id = ? AND operation_kind = ?
           AND target_digest = ? AND auxiliary_digest = ? AND root_key_digest = ?
           AND manifest_digest = ? AND lease_token_digest = ? AND lease_epoch = ?
           AND execution_now_unix_seconds = ? AND guard_revision = ?
           AND state = 'prepared' AND committed_at_unix_seconds IS NULL",
    )
    .bind(fence.lease_token_digest.to_string())
    .bind(integer(fence.lease_epoch)?)
    .bind(integer(fence.now_unix_seconds)?)
    .bind(integer(revision)?)
    .bind(&old.identity.owner)
    .bind(&old.identity.operation)
    .bind(old.identity.kind.label())
    .bind(old.identity.target.to_string())
    .bind(old.identity.auxiliary.to_string())
    .bind(old.root.to_string())
    .bind(old.manifest.to_string())
    .bind(old.token.to_string())
    .bind(integer(old.epoch)?)
    .bind(integer(old.execution_now)?)
    .bind(integer(old.revision)?)
    .execute(&mut *connection)
    .await?
    .rows_affected();
    if changed != 1 {
        return Err(conflict("mutation refresh lost its full expected attempt"));
    }
    Ok(())
}

pub(in crate::durable_v2) async fn verify(
    connection: &mut SqliteConnection,
    expected: &MutationAttemptV4,
    fence: &PublicationFenceV2,
) -> Result<(), DurableCompactionError> {
    verify_publication_fence(connection, &expected.identity.owner, fence).await?;
    if read_registry(connection, &expected.identity)
        .await?
        .as_ref()
        != Some(&expected.management)
    {
        return Err(corrupt("mutation management changed after preparation"));
    }
    if let Some(old) = &expected.attempt {
        let actual = read_attempt(connection, &expected.identity).await?;
        if actual != *old || actual.root != fence.root_key_digest {
            return Err(conflict("mutation lost its complete prepared attempt"));
        }
        if actual.state == State::Quarantined {
            return Err(conflict("quarantined mutation cannot continue"));
        }
        if actual.state == State::Prepared
            && (actual.token != fence.lease_token_digest
                || actual.epoch != fence.lease_epoch
                || actual.execution_now > fence.now_unix_seconds)
        {
            return Err(conflict("mutation prepared lease or clock changed"));
        }
    } else if !matches!(expected.management, Management::Legacy(Some(_))) {
        return Err(corrupt(
            "mutation preparation has no exact journal or legacy fact",
        ));
    }
    Ok(())
}

pub(in crate::durable_v2) async fn complete(
    connection: &mut SqliteConnection,
    expected: &MutationAttemptV4,
    fence: &PublicationFenceV2,
    committed_at: u64,
) -> Result<(), DurableCompactionError> {
    verify(connection, expected, fence).await?;
    let Some(old) = &expected.attempt else {
        if expected.management != Management::Legacy(Some(committed_at)) {
            return Err(corrupt(
                "legacy terminal observation changed its original time",
            ));
        }
        return Ok(());
    };
    match old.state {
        State::Committed(original) if original == committed_at => return Ok(()),
        State::Prepared => {}
        _ => return Err(conflict("terminal mutation cannot be rewritten")),
    }
    if expected
        .historical_completion
        .is_some_and(|time| time != committed_at)
        || (committed_at < old.execution_now
            && expected.historical_completion != Some(committed_at))
    {
        return Err(conflict(
            "mutation commit precedes its prepared observation",
        ));
    }
    let revision = old
        .revision
        .checked_add(1)
        .ok_or_else(|| conflict("mutation revision exhausted"))?;
    let changed = sqlx::query(
        "UPDATE compaction_mutation_fences_v4
         SET state = 'committed', committed_at_unix_seconds = ?, guard_revision = ?
         WHERE owner_id = ? AND operation_id = ? AND operation_kind = ?
           AND target_digest = ? AND auxiliary_digest = ? AND root_key_digest = ?
           AND manifest_digest = ? AND lease_token_digest = ? AND lease_epoch = ?
           AND execution_now_unix_seconds = ? AND guard_revision = ?
           AND state = 'prepared' AND committed_at_unix_seconds IS NULL",
    )
    .bind(integer(committed_at)?)
    .bind(integer(revision)?)
    .bind(&old.identity.owner)
    .bind(&old.identity.operation)
    .bind(old.identity.kind.label())
    .bind(old.identity.target.to_string())
    .bind(old.identity.auxiliary.to_string())
    .bind(old.root.to_string())
    .bind(old.manifest.to_string())
    .bind(old.token.to_string())
    .bind(integer(old.epoch)?)
    .bind(integer(old.execution_now)?)
    .bind(integer(old.revision)?)
    .execute(&mut *connection)
    .await?
    .rows_affected();
    if changed != 1 {
        return Err(conflict(
            "mutation completion lost its full expected attempt",
        ));
    }
    Ok(())
}

pub(in crate::durable_v2) async fn complete_observed(
    connection: &mut SqliteConnection,
    expected: &MutationAttemptV4,
    fence: &PublicationFenceV2,
    effect_time: u64,
) -> Result<(), DurableCompactionError> {
    // Preparation already checked the actual effect in the same transaction.
    // An original V3 completion timestamp is retained even when its historical
    // replay changed it; it is not rewritten to the business commit timestamp.
    let completion = match expected.attempt.as_ref().map(|row| row.state) {
        Some(State::Committed(original)) => original,
        Some(State::Prepared) if expected.historical_completion == Some(effect_time) => effect_time,
        None if expected.management == Management::Legacy(Some(effect_time)) => effect_time,
        _ => {
            return Err(corrupt(
                "observed terminal fact has no verified completion provenance",
            ));
        }
    };
    complete(connection, expected, fence, completion).await
}

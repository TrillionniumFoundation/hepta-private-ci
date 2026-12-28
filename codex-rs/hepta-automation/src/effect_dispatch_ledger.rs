//! Append-only provider-contact evidence for final-use-authorized TaskFlow effects.
//!
//! These rows do not execute effects and grant no authority. The attempt row
//! only records that a verified final-use claim crossed the durable dispatch
//! boundary; the observation row records exactly one provider-owned recovery
//! fact. Keeping both immutable lets recovery repair the TaskFlow step without
//! ever inferring terminality from process-local control flow.

use std::collections::HashSet;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::ProviderEffectAck;
use codex_hepta_contracts::ProviderEffectAckSource;
use codex_hepta_contracts::ProviderEffectAckStatus;
use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use sqlx::QueryBuilder;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqliteConnection;

use crate::AutomationStore;
use crate::TaskFlowError;
use crate::TaskFlowFence;
use crate::effect_dispatch_identity::validate_effect_dispatch_history;
use crate::effect_dispatch_identity::validate_effect_dispatch_identity_tx;
use crate::effect_dispatch_provider_receipt::ProviderReceiptV1;
use crate::effect_dispatch_provider_receipt::bind_provider_receipt;
use crate::effect_dispatch_provider_receipt::validate_provider_projection;
use crate::taskflow::load_taskflow_run_tx;

const MAX_EFFECT_DISPATCH_WIRE_BYTES: usize = 64 * 1024;

pub(crate) const EFFECT_DISPATCH_SELECT: &str =
    "SELECT a.*,
            COALESCE(r.observation, o.observation) AS observation,
            COALESCE(r.evidence_digest, o.evidence_digest) AS evidence_digest,
            COALESCE(r.observed_at_ms, o.observed_at_ms) AS observed_at_ms,
            CASE WHEN r.run_id IS NOT NULL THEN CAST(substr(CAST(r.provider_receipt_json AS BLOB),1,1025) AS TEXT)
                 ELSE CAST(substr(CAST(o.provider_receipt_json AS BLOB),1,1025) AS TEXT) END AS provider_receipt_json,
            CAST(substr(CAST(o.provider_receipt_json AS BLOB),1,1025) AS TEXT) AS initial_provider_receipt_json,
            o.evidence_digest AS initial_evidence_digest, o.observation AS initial_observation,
            CAST(substr(CAST(r.provider_receipt_json AS BLOB),1,1025) AS TEXT) AS reconciled_provider_receipt_json,
            r.evidence_digest AS reconciled_evidence_digest, r.observation AS reconciled_observation,
            CAST(substr(CAST(b.receipt_json AS BLOB),1,1025) AS TEXT) AS binding_receipt_json,
            b.receipt_digest AS binding_receipt_digest, b.attempt AS binding_attempt
     FROM taskflow_effect_dispatch_attempts a
     LEFT JOIN taskflow_effect_dispatch_observations o
       ON o.owner_agent_id=a.owner_agent_id AND o.run_id=a.run_id
      AND o.step_id=a.step_id AND o.attempt=a.attempt
     LEFT JOIN taskflow_effect_dispatch_reconciliations r
       ON r.owner_agent_id=a.owner_agent_id AND r.run_id=a.run_id
      AND r.step_id=a.step_id AND r.attempt=a.attempt
     LEFT JOIN taskflow_effect_provider_bindings b
       ON b.owner_agent_id=a.owner_agent_id AND b.run_id=a.run_id AND b.step_id=a.step_id
      AND b.attempt <= a.attempt";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum EffectDispatchObservationKind {
    ProvenAbsent,
    Succeeded,
    Failed,
    Indeterminate,
}

impl EffectDispatchObservationKind {
    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::ProvenAbsent => "proven_absent",
            Self::Succeeded => "succeeded",
            Self::Failed => "failed",
            Self::Indeterminate => "indeterminate",
        }
    }

    fn parse(value: &str) -> Result<Self, TaskFlowError> {
        match value {
            "proven_absent" => Ok(Self::ProvenAbsent),
            "succeeded" => Ok(Self::Succeeded),
            "failed" => Ok(Self::Failed),
            "indeterminate" => Ok(Self::Indeterminate),
            _ => Err(TaskFlowError::Corrupt(
                "unknown effect dispatch observation".to_string(),
            )),
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct EffectDispatchObservation {
    pub(crate) kind: EffectDispatchObservationKind,
    pub(crate) evidence_digest: Sha256Digest,
    pub(crate) observed_at_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct EffectDispatchAttempt {
    pub(crate) owner_agent_id: AgentId,
    pub(crate) run_id: String,
    pub(crate) step_id: String,
    pub(crate) attempt: u32,
    pub(crate) intent_digest: Sha256Digest,
    pub(crate) payload_digest: Sha256Digest,
    /// Exact provider occurrence key frozen before physical contact. Legacy
    /// pre-v20 rows retain `None` and remain recovery-only.
    pub(crate) provider_effect_key: Option<ProviderEffectKey>,
    /// Exact immutable provider bytes frozen with the attempt. Legacy pre-v20
    /// rows retain `None`; their digest-only recovery semantics are unchanged.
    pub(crate) wire_payload: Option<Vec<u8>>,
    pub(crate) binding_digest: Sha256Digest,
    pub(crate) destination_id: String,
    pub(crate) authority_epoch: u64,
    pub(crate) grant_id: String,
    pub(crate) grant_nonce_digest: Sha256Digest,
    pub(crate) record_command_id: String,
    pub(crate) started_at_ms: u64,
    /// Zero identifies a pre-v22 attempt; missing typed history stays unknown.
    pub(crate) append_profile_version: u32,
    /// Zero preserves the current digest-only API; one is original exact recovery.
    pub(crate) recovery_material_profile: u32,
    pub(crate) observation: Option<EffectDispatchObservation>,
    pub(crate) provider_binding: Option<ProviderReceiptV1>,
    pub(crate) provider_binding_attempt: Option<u32>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum EffectDispatchStart {
    Inserted(EffectDispatchAttempt),
    Existing(EffectDispatchAttempt),
}

impl AutomationStore {
    #[allow(clippy::too_many_arguments)]
    #[cfg(test)]
    pub(crate) async fn begin_effect_dispatch_attempt(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        intent_digest: &Sha256Digest,
        payload_digest: &Sha256Digest,
        provider_effect_key: Option<&ProviderEffectKey>,
        binding_digest: &Sha256Digest,
        destination_id: &str,
        authority_epoch: u64,
        grant_id: &str,
        grant_nonce_digest: &Sha256Digest,
        record_command_id: &str,
        fence: &TaskFlowFence,
        started_at_ms: u64,
        retained_wire_payload: Option<&[u8]>,
    ) -> Result<EffectDispatchStart, TaskFlowError> {
        self.begin_effect_dispatch_attempt_with_time(
            run_id,
            step_id,
            attempt,
            intent_digest,
            payload_digest,
            provider_effect_key,
            binding_digest,
            destination_id,
            authority_epoch,
            grant_id,
            grant_nonce_digest,
            record_command_id,
            fence,
            crate::taskflow_clock_effect::EffectDispatchTime::Caller(started_at_ms),
            retained_wire_payload,
        )
        .await
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn begin_effect_dispatch_attempt_with_time(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        intent_digest: &Sha256Digest,
        payload_digest: &Sha256Digest,
        provider_effect_key: Option<&ProviderEffectKey>,
        binding_digest: &Sha256Digest,
        destination_id: &str,
        authority_epoch: u64,
        grant_id: &str,
        grant_nonce_digest: &Sha256Digest,
        record_command_id: &str,
        fence: &TaskFlowFence,
        time: crate::taskflow_clock_effect::EffectDispatchTime<'_>,
        retained_wire_payload: Option<&[u8]>,
    ) -> Result<EffectDispatchStart, TaskFlowError> {
        if let Some(wire_payload) = retained_wire_payload {
            crate::effect_dispatch_wire::validate_retained_wire(payload_digest, wire_payload)?;
        }
        let mut transaction = self.begin_taskflow_write().await?;
        let strict_history: bool = sqlx::query_scalar(
            "SELECT EXISTS(SELECT 1 FROM taskflow_effect_dispatch_attempts
             WHERE owner_agent_id=? AND run_id=? AND step_id=?
               AND recovery_material_profile=1)",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(step_id)
        .fetch_one(&mut *transaction)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        if strict_history {
            return Err(TaskFlowError::Conflict(
                "an original exact-recovery effect cannot downgrade its writer".to_string(),
            ));
        }
        let started_at_ms = crate::taskflow_step::validate_effect_step_admission(
            self,
            &mut transaction,
            &crate::taskflow_step::EffectStepAdmission {
                run_id,
                step_id,
                attempt,
                intent_digest,
                payload_digest,
                fence,
                time,
            },
        )
        .await?;
        let inserted = sqlx::query(
            "INSERT INTO taskflow_effect_dispatch_attempts (
                owner_agent_id, run_id, step_id, attempt, intent_digest,
                payload_digest, binding_digest, destination_id, authority_epoch,
                grant_id, grant_nonce_digest, record_command_id, started_at_ms,
                provider_effect_key, recovery_material_profile,
                append_profile_version, writer_profile_version
             ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, 1)",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(step_id)
        .bind(i64::from(attempt))
        .bind(intent_digest.as_str())
        .bind(payload_digest.as_str())
        .bind(binding_digest.as_str())
        .bind(destination_id)
        .bind(to_i64(authority_epoch)?)
        .bind(grant_id)
        .bind(grant_nonce_digest.as_str())
        .bind(record_command_id)
        .bind(to_i64(started_at_ms)?)
        .bind(provider_effect_key.map(ProviderEffectKey::as_str))
        .execute(&mut *transaction)
        .await;

        match inserted {
            Ok(_) => {
                if let Some(wire_payload) = retained_wire_payload {
                    self.retain_effect_wire_payload_tx(
                        &mut transaction,
                        run_id,
                        step_id,
                        attempt,
                        payload_digest,
                        wire_payload,
                    )
                    .await?;
                }
                let attempt = read_effect_attempt(
                    &mut transaction,
                    self.taskflow_owner_agent_id().as_str(),
                    run_id,
                    step_id,
                    attempt,
                )
                .await?
                .ok_or_else(|| {
                    TaskFlowError::Corrupt(
                        "effect dispatch attempt vanished after insert".to_string(),
                    )
                })?;
                transaction
                    .commit()
                    .await
                    .map_err(|_| TaskFlowError::Unavailable)?;
                Ok(EffectDispatchStart::Inserted(attempt))
            }
            Err(error) if is_constraint(&error) => {
                transaction
                    .rollback()
                    .await
                    .map_err(|_| TaskFlowError::Unavailable)?;
                let existing = self
                    .effect_dispatch_attempt(run_id, step_id, attempt)
                    .await?
                    .ok_or_else(|| {
                        TaskFlowError::Conflict(
                            "effect dispatch identity conflicts with durable evidence".to_string(),
                        )
                    })?;
                if existing.recovery_material_profile != 0
                    || existing.intent_digest != *intent_digest
                    || existing.payload_digest != *payload_digest
                    || existing.provider_effect_key.as_ref() != provider_effect_key
                    || existing.binding_digest != *binding_digest
                    || existing.destination_id != destination_id
                    || existing.record_command_id != record_command_id
                {
                    return Err(TaskFlowError::Conflict(
                        "effect dispatch attempt is bound to different bytes".to_string(),
                    ));
                }
                Ok(EffectDispatchStart::Existing(existing))
            }
            Err(_) => Err(TaskFlowError::Unavailable),
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn begin_original_effect_dispatch_attempt(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        fence: &TaskFlowFence,
        intent_digest: &Sha256Digest,
        payload_digest: &Sha256Digest,
        provider_effect_key: &ProviderEffectKey,
        wire_payload: &[u8],
        binding_digest: &Sha256Digest,
        destination_id: &str,
        authority_epoch: u64,
        grant_id: &str,
        grant_nonce_digest: &Sha256Digest,
        record_command_id: &str,
        started_at_ms: u64,
    ) -> Result<EffectDispatchStart, TaskFlowError> {
        self.begin_original_effect_dispatch_attempt_with_time(
            run_id,
            step_id,
            attempt,
            fence,
            intent_digest,
            payload_digest,
            provider_effect_key,
            wire_payload,
            binding_digest,
            destination_id,
            authority_epoch,
            grant_id,
            grant_nonce_digest,
            record_command_id,
            crate::taskflow_clock_effect::EffectDispatchTime::Caller(started_at_ms),
        )
        .await
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn begin_original_effect_dispatch_attempt_with_time(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        fence: &TaskFlowFence,
        intent_digest: &Sha256Digest,
        payload_digest: &Sha256Digest,
        provider_effect_key: &ProviderEffectKey,
        wire_payload: &[u8],
        binding_digest: &Sha256Digest,
        destination_id: &str,
        authority_epoch: u64,
        grant_id: &str,
        grant_nonce_digest: &Sha256Digest,
        record_command_id: &str,
        time: crate::taskflow_clock_effect::EffectDispatchTime<'_>,
    ) -> Result<EffectDispatchStart, TaskFlowError> {
        if wire_payload.is_empty()
            || wire_payload.len() > MAX_EFFECT_DISPATCH_WIRE_BYTES
            || Sha256Digest::for_bytes(wire_payload) != *payload_digest
            || ProviderEffectKey::parse(provider_effect_key.as_str().to_owned()).is_err()
        {
            return Err(TaskFlowError::Invalid(
                "effect dispatch recovery material".to_string(),
            ));
        }
        time.validate_request(run_id, fence)?;
        let started_at_ms = time.observe()?;
        let owner = self.taskflow_owner_agent_id().as_str();
        let mut transaction = self.begin_taskflow_write().await?;
        if let Some(existing) =
            read_effect_attempt(&mut transaction, owner, run_id, step_id, attempt).await?
        {
            if existing.recovery_material_profile != 1
                || existing.intent_digest != *intent_digest
                || existing.payload_digest != *payload_digest
                || existing.provider_effect_key.as_ref() != Some(provider_effect_key)
                || existing.wire_payload.as_deref() != Some(wire_payload)
                || existing.binding_digest != *binding_digest
                || existing.destination_id != destination_id
                || existing.record_command_id != record_command_id
            {
                return Err(TaskFlowError::Conflict(
                    "effect dispatch attempt is bound to different bytes".to_string(),
                ));
            }
            transaction
                .commit()
                .await
                .map_err(|_| TaskFlowError::Unavailable)?;
            return Ok(EffectDispatchStart::Existing(existing));
        }
        // Retain the current run-wide cancellation, live-lease and unfinished
        // projection barrier in this same write transaction.
        self.verify_taskflow_effect_dispatch_tx(
            &mut transaction,
            run_id,
            step_id,
            attempt,
            fence,
            started_at_ms,
        )
        .await?;
        // Historical step reads permit reconciliation after lease expiry or
        // cancellation. Only the original run owner's current live lease can
        // authorize insertion of a new physical dispatch barrier.
        let run = load_taskflow_run_tx(&mut transaction, self.taskflow_owner_agent_id(), run_id)
            .await?
            .ok_or_else(|| TaskFlowError::Conflict("effect TaskFlow run is missing".to_string()))?;
        // A fresh attempt cannot bypass uncertainty by using another attempt
        // number. Serialize this check with insertion and decode so concurrent
        // preclaimed attempts cannot both cross the provider boundary, and a
        // failed decode cannot leave a committed invalid barrier.
        let blocked: bool = sqlx::query_scalar(
            "SELECT EXISTS (
                SELECT 1 FROM taskflow_effect_dispatch_attempts a
                LEFT JOIN taskflow_effect_dispatch_observations o
                  ON o.owner_agent_id=a.owner_agent_id AND o.run_id=a.run_id
                 AND o.step_id=a.step_id AND o.attempt=a.attempt
                LEFT JOIN taskflow_effect_dispatch_reconciliations r
                  ON r.owner_agent_id=a.owner_agent_id AND r.run_id=a.run_id
                 AND r.step_id=a.step_id AND r.attempt=a.attempt
                WHERE a.owner_agent_id=? AND a.run_id=? AND a.step_id=?
                  AND (a.attempt >= ?
                       OR COALESCE(r.observation, o.observation, 'unobserved') != 'proven_absent')
             )",
        )
        .bind(owner)
        .bind(run_id)
        .bind(step_id)
        .bind(i64::from(attempt))
        .fetch_one(&mut *transaction)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        if blocked {
            return Err(TaskFlowError::Conflict(
                "a new effect attempt requires proved absence of every prior attempt".to_string(),
            ));
        }
        let mut prior_query = QueryBuilder::<Sqlite>::new(EFFECT_DISPATCH_SELECT);
        prior_query
            .push(" WHERE a.owner_agent_id=")
            .push_bind(owner)
            .push(" AND a.run_id=")
            .push_bind(run_id)
            .push(" AND a.step_id=")
            .push_bind(step_id)
            .push(" ORDER BY a.attempt DESC LIMIT 1");
        let previous = prior_query
            .build()
            .fetch_optional(&mut *transaction)
            .await
            .map_err(|_| TaskFlowError::Unavailable)?
            .map(effect_attempt_from_row)
            .transpose()?;
        if let Some(previous) = &previous {
            validate_effect_dispatch_identity_tx(
                &mut transaction,
                previous,
                provider_effect_key,
                payload_digest,
                wire_payload,
                destination_id,
            )
            .await?;
        }
        let previous_absence = previous
            .as_ref()
            .map(|previous| {
                let observation = previous.observation.as_ref().ok_or_else(|| {
                    TaskFlowError::Corrupt("prior effect absence is missing".to_string())
                })?;
                Ok::<_, TaskFlowError>((previous.attempt, &observation.evidence_digest))
            })
            .transpose()?;
        self.validate_effect_dispatch_step_tx(
            &mut transaction,
            &run,
            step_id,
            attempt,
            fence,
            intent_digest,
            payload_digest,
            previous_absence,
            started_at_ms,
        )
        .await?;
        let started_at_ms = crate::taskflow_step::validate_effect_step_admission(
            self,
            &mut transaction,
            &crate::taskflow_step::EffectStepAdmission {
                run_id,
                step_id,
                attempt,
                intent_digest,
                payload_digest,
                fence,
                time,
            },
        )
        .await?;
        sqlx::query(
            "INSERT INTO taskflow_effect_dispatch_attempts (
                owner_agent_id, run_id, step_id, attempt, intent_digest,
                payload_digest, provider_effect_key, wire_payload, binding_digest,
                destination_id, authority_epoch, grant_id, grant_nonce_digest,
                record_command_id, started_at_ms, append_profile_version,
                recovery_material_profile, writer_profile_version
             ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 1, 1)",
        )
        .bind(owner)
        .bind(run_id)
        .bind(step_id)
        .bind(i64::from(attempt))
        .bind(intent_digest.as_str())
        .bind(payload_digest.as_str())
        .bind(provider_effect_key.as_str())
        .bind(wire_payload)
        .bind(binding_digest.as_str())
        .bind(destination_id)
        .bind(to_i64(authority_epoch)?)
        .bind(grant_id)
        .bind(grant_nonce_digest.as_str())
        .bind(record_command_id)
        .bind(to_i64(started_at_ms)?)
        .execute(&mut *transaction)
        .await
        .map_err(|error| {
            if is_constraint(&error) {
                TaskFlowError::Conflict(
                    "effect dispatch identity conflicts with durable evidence".to_string(),
                )
            } else {
                TaskFlowError::Unavailable
            }
        })?;
        let inserted = read_effect_attempt(&mut transaction, owner, run_id, step_id, attempt)
            .await?
            .ok_or_else(|| {
                TaskFlowError::Corrupt("effect dispatch attempt vanished after insert".to_string())
            })?;
        transaction
            .commit()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(EffectDispatchStart::Inserted(inserted))
    }

    pub(crate) async fn effect_dispatch_attempt(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
    ) -> Result<Option<EffectDispatchAttempt>, TaskFlowError> {
        let mut transaction = self
            .taskflow_pool()
            .begin()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let result = read_effect_attempt(
            &mut transaction,
            self.taskflow_owner_agent_id().as_str(),
            run_id,
            step_id,
            attempt,
        )
        .await?;
        transaction
            .rollback()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(result)
    }

    pub(crate) async fn first_effect_dispatch_attempt(
        &self,
        run_id: &str,
        step_id: &str,
        destination_id: &str,
    ) -> Result<Option<EffectDispatchAttempt>, TaskFlowError> {
        let attempt: Option<i64> = sqlx::query_scalar(
            "SELECT attempt FROM taskflow_effect_dispatch_attempts
             WHERE owner_agent_id = ? AND run_id = ? AND step_id = ? AND destination_id = ?
             ORDER BY attempt LIMIT 1",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(step_id)
        .bind(destination_id)
        .fetch_optional(self.taskflow_pool())
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        let Some(attempt) = attempt else {
            return Ok(None);
        };
        let attempt = u32::try_from(attempt)
            .map_err(|_| TaskFlowError::Corrupt("effect attempt".to_string()))?;
        self.effect_dispatch_attempt(run_id, step_id, attempt)
            .await?
            .map(Some)
            .ok_or_else(|| TaskFlowError::Corrupt("first effect attempt vanished".to_string()))
    }

    pub(crate) async fn pending_effect_dispatch_attempts(
        &self,
        limit: usize,
    ) -> Result<Vec<EffectDispatchAttempt>, TaskFlowError> {
        if limit == 0 || limit > 1_024 {
            return Err(TaskFlowError::Invalid(
                "effect recovery scan limit".to_string(),
            ));
        }
        // A provider fact can precede either TaskFlow projection at a crash
        // boundary. Keep such terminal observations discoverable until their
        // exact step and run commands prove completion in this read snapshot.
        let mut transaction = self
            .taskflow_pool()
            .begin()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let mut pending = Vec::with_capacity(limit);
        let mut verified_histories = HashSet::new();
        let mut after = (-1_i64, String::new(), String::new(), 0_i64);
        loop {
            let mut query = QueryBuilder::<Sqlite>::new(EFFECT_DISPATCH_SELECT);
            query
                .push(" WHERE a.owner_agent_id = ")
                .push_bind(self.taskflow_owner_agent_id().as_str())
                .push(" AND (a.started_at_ms, a.run_id, a.step_id, a.attempt) > (")
                .push_bind(after.0)
                .push(", ")
                .push_bind(&after.1)
                .push(", ")
                .push_bind(&after.2)
                .push(", ")
                .push_bind(after.3)
                .push(") ORDER BY a.started_at_ms, a.run_id, a.step_id, a.attempt LIMIT 256");
            let rows = query
                .build()
                .fetch_all(&mut *transaction)
                .await
                .map_err(|_| TaskFlowError::Unavailable)?;
            if rows.is_empty() {
                break;
            }
            for row in rows {
                let durable = effect_attempt_from_row(row)?;
                if durable.recovery_material_profile == 1
                    && verified_histories.insert((durable.run_id.clone(), durable.step_id.clone()))
                {
                    // Validate this complete logical history in the same snapshot
                    // before returning any occurrence for external recovery.
                    validate_effect_dispatch_history(&mut transaction, &durable).await?;
                }
                after = (
                    to_i64(durable.started_at_ms)?,
                    durable.run_id.clone(),
                    durable.step_id.clone(),
                    i64::from(durable.attempt),
                );
                if crate::effect_projection::completed_projection_tx(
                    self,
                    &mut transaction,
                    &durable,
                )
                .await?
                .is_none()
                {
                    pending.push(durable);
                    if pending.len() == limit {
                        transaction
                            .commit()
                            .await
                            .map_err(|_| TaskFlowError::Unavailable)?;
                        return Ok(pending);
                    }
                }
            }
        }
        transaction
            .commit()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(pending)
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn record_effect_dispatch_observation_with_provider_receipt(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        fence: &TaskFlowFence,
        kind: EffectDispatchObservationKind,
        evidence_digest: &Sha256Digest,
        observed_at_ms: u64,
        provider_ack: Option<(&ProviderEffectAck, ProviderEffectAckSource)>,
    ) -> Result<EffectDispatchAttempt, TaskFlowError> {
        let owner = self.taskflow_owner_agent_id().as_str();
        let mut transaction = self.begin_taskflow_write().await?;
        let current = read_effect_attempt(&mut transaction, owner, run_id, step_id, attempt)
            .await?
            .ok_or_else(|| {
                TaskFlowError::Conflict("effect dispatch attempt is missing".to_string())
            })?;
        let step = self
            .read_taskflow_step_for_projection_tx(&mut transaction, run_id, step_id, attempt)
            .await?
            .ok_or_else(|| {
                TaskFlowError::Conflict("effect observation has no durable step".to_string())
            })?;
        // Recovery can outlive a lease, but it cannot replace the immutable
        // authoring fence. Keep this check and the append in one transaction.
        if step.fence != *fence {
            return Err(TaskFlowError::StaleFence);
        }
        if current.intent_digest != step.intent_digest
            || current.payload_digest != step.payload_digest
        {
            return Err(TaskFlowError::Conflict(
                "effect observation differs from the durable step".to_string(),
            ));
        }
        let provider_json = if current.recovery_material_profile == 1 {
            bind_provider_receipt(
                &mut transaction,
                owner,
                &current,
                (kind, evidence_digest, observed_at_ms),
                provider_ack,
            )
            .await?
        } else {
            if provider_ack.is_some() {
                return Err(TaskFlowError::Conflict(
                    "digest-only history cannot acquire a typed provider binding".to_string(),
                ));
            }
            None
        };
        let statement = if let Some(observation) = &current.observation {
            let exact = observation.kind == kind && observation.evidence_digest == *evidence_digest;
            let accepted_lookup = observation.kind == EffectDispatchObservationKind::Indeterminate
                && kind == EffectDispatchObservationKind::Indeterminate
                && provider_ack.is_some_and(|(ack, source)| {
                    ack.status == ProviderEffectAckStatus::Accepted
                        && source == ProviderEffectAckSource::StatusLookup
                });
            if exact || accepted_lookup {
                // Persist the first observed provider identity even when the
                // TaskFlow projection remains the original Unknown fact.
                let refreshed =
                    read_effect_attempt(&mut transaction, owner, run_id, step_id, attempt)
                        .await?
                        .ok_or_else(|| {
                            TaskFlowError::Corrupt("effect attempt vanished".to_string())
                        })?;
                transaction
                    .commit()
                    .await
                    .map_err(|_| TaskFlowError::Unavailable)?;
                return Ok(refreshed);
            }
            if observation.kind != EffectDispatchObservationKind::Indeterminate
                || kind == EffectDispatchObservationKind::Indeterminate
            {
                return Err(TaskFlowError::Conflict(
                    "effect observation is already terminal or bound to different bytes"
                        .to_string(),
                ));
            }
            "INSERT INTO taskflow_effect_dispatch_reconciliations
             (owner_agent_id, run_id, step_id, attempt, observation,
              evidence_digest, observed_at_ms, provider_receipt_json, append_profile_version, writer_profile_version)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 1)"
        } else {
            "INSERT INTO taskflow_effect_dispatch_observations
             (owner_agent_id, run_id, step_id, attempt, observation,
              evidence_digest, observed_at_ms, provider_receipt_json, append_profile_version, writer_profile_version)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 1)"
        };
        sqlx::query(statement)
            .bind(owner)
            .bind(run_id)
            .bind(step_id)
            .bind(i64::from(attempt))
            .bind(kind.as_str())
            .bind(evidence_digest.as_str())
            .bind(to_i64(observed_at_ms)?)
            .bind(provider_json)
            .execute(&mut *transaction)
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        let refreshed = read_effect_attempt(&mut transaction, owner, run_id, step_id, attempt)
            .await?
            .ok_or_else(|| TaskFlowError::Corrupt("effect attempt vanished".to_string()))?;
        transaction
            .commit()
            .await
            .map_err(|_| TaskFlowError::Unavailable)?;
        Ok(refreshed)
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn record_effect_dispatch_observation(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        kind: EffectDispatchObservationKind,
        evidence_digest: &Sha256Digest,
        observed_at_ms: u64,
    ) -> Result<EffectDispatchAttempt, TaskFlowError> {
        let current = self
            .effect_dispatch_attempt(run_id, step_id, attempt)
            .await?
            .ok_or_else(|| {
                TaskFlowError::Conflict("effect dispatch attempt is missing".to_string())
            })?;

        if current.recovery_material_profile != 0 {
            return Err(TaskFlowError::Conflict(
                "exact-recovery evidence requires its immutable fence and typed provider receipt"
                    .to_string(),
            ));
        }
        if let Some(observation) = &current.observation {
            if observation.kind == kind && observation.evidence_digest == *evidence_digest {
                return Ok(current);
            }
            if observation.kind != EffectDispatchObservationKind::Indeterminate
                || kind == EffectDispatchObservationKind::Indeterminate
            {
                return Err(TaskFlowError::Conflict(
                    "effect observation is already terminal or bound to different bytes"
                        .to_string(),
                ));
            }

            let inserted = sqlx::query(
                "INSERT INTO taskflow_effect_dispatch_reconciliations (
                    owner_agent_id, run_id, step_id, attempt, observation,
                    evidence_digest, observed_at_ms, append_profile_version, writer_profile_version
                 ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 1)",
            )
            .bind(self.taskflow_owner_agent_id().as_str())
            .bind(run_id)
            .bind(step_id)
            .bind(i64::from(attempt))
            .bind(kind.as_str())
            .bind(evidence_digest.as_str())
            .bind(to_i64(observed_at_ms)?)
            .execute(self.taskflow_pool())
            .await;

            let refreshed = self
                .effect_dispatch_attempt(run_id, step_id, attempt)
                .await?
                .ok_or_else(|| {
                    TaskFlowError::Corrupt(
                        "effect dispatch attempt vanished during reconciliation".to_string(),
                    )
                })?;
            return match inserted {
                Ok(_) => Ok(refreshed),
                Err(error) if is_constraint(&error) => {
                    let Some(observation) = &refreshed.observation else {
                        return Err(TaskFlowError::Conflict(
                            "effect reconciliation conflicts with durable evidence".to_string(),
                        ));
                    };
                    if observation.kind != kind || observation.evidence_digest != *evidence_digest {
                        return Err(TaskFlowError::Conflict(
                            "effect reconciliation is already bound to different bytes".to_string(),
                        ));
                    }
                    Ok(refreshed)
                }
                Err(_) => Err(TaskFlowError::Unavailable),
            };
        }

        let inserted = sqlx::query(
            "INSERT INTO taskflow_effect_dispatch_observations (
                owner_agent_id, run_id, step_id, attempt, observation,
                evidence_digest, observed_at_ms, append_profile_version, writer_profile_version
             ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 1)",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(step_id)
        .bind(i64::from(attempt))
        .bind(kind.as_str())
        .bind(evidence_digest.as_str())
        .bind(to_i64(observed_at_ms)?)
        .execute(self.taskflow_pool())
        .await;

        let refreshed = self
            .effect_dispatch_attempt(run_id, step_id, attempt)
            .await?
            .ok_or_else(|| {
                TaskFlowError::Corrupt(
                    "effect dispatch attempt vanished after observation".to_string(),
                )
            })?;
        match inserted {
            Ok(_) => Ok(refreshed),
            Err(error) if is_constraint(&error) => {
                let Some(observation) = &refreshed.observation else {
                    return Err(TaskFlowError::Conflict(
                        "effect observation conflicts with durable evidence".to_string(),
                    ));
                };
                if observation.kind != kind || observation.evidence_digest != *evidence_digest {
                    return Err(TaskFlowError::Conflict(
                        "effect observation is already bound to different bytes".to_string(),
                    ));
                }
                Ok(refreshed)
            }
            Err(_) => Err(TaskFlowError::Unavailable),
        }
    }
}

async fn read_effect_attempt(
    connection: &mut SqliteConnection,
    owner: &str,
    run_id: &str,
    step_id: &str,
    attempt: u32,
) -> Result<Option<EffectDispatchAttempt>, TaskFlowError> {
    let mut query = QueryBuilder::<Sqlite>::new(EFFECT_DISPATCH_SELECT);
    query
        .push(" WHERE a.owner_agent_id=")
        .push_bind(owner)
        .push(" AND a.run_id=")
        .push_bind(run_id)
        .push(" AND a.step_id=")
        .push_bind(step_id)
        .push(" AND a.attempt=")
        .push_bind(i64::from(attempt));
    let row = query
        .build()
        .fetch_optional(&mut *connection)
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
    let attempt = row.map(effect_attempt_from_row).transpose()?;
    if let Some(attempt) = attempt.as_ref()
        && attempt.recovery_material_profile == 1
    {
        validate_effect_dispatch_history(connection, attempt).await?;
    }
    Ok(attempt)
}

pub(crate) fn effect_attempt_from_row(
    row: sqlx::sqlite::SqliteRow,
) -> Result<EffectDispatchAttempt, TaskFlowError> {
    let recovery_material_profile = match row
        .try_get::<i64, _>("recovery_material_profile")
        .map_err(|_| TaskFlowError::Corrupt("effect recovery profile column".to_string()))?
    {
        0 => 0,
        1 => 1,
        _ => {
            return Err(TaskFlowError::Corrupt(
                "effect recovery profile".to_string(),
            ));
        }
    };
    let provider_effect_key: Option<String> = row
        .try_get("provider_effect_key")
        .map_err(|_| TaskFlowError::Corrupt("effect provider key column".to_string()))?;
    let wire_payload: Option<Vec<u8>> = row
        .try_get("wire_payload")
        .map_err(|_| TaskFlowError::Corrupt("effect wire payload column".to_string()))?;
    let payload_digest_text: String = row
        .try_get("payload_digest")
        .map_err(|_| TaskFlowError::Corrupt("effect payload digest".to_string()))?;
    let payload_digest = Sha256Digest::parse(payload_digest_text)
        .map_err(|_| TaskFlowError::Corrupt("effect payload digest".to_string()))?;
    let (provider_effect_key, wire_payload) = match (provider_effect_key, wire_payload) {
        (None, None) => (None, None),
        (Some(key), None) if recovery_material_profile == 0 => {
            let key = ProviderEffectKey::parse(key)
                .map_err(|_| TaskFlowError::Corrupt("effect provider key".to_string()))?;
            (Some(key), None)
        }
        (Some(key), Some(bytes)) if recovery_material_profile == 1 => {
            if bytes.is_empty()
                || bytes.len() > MAX_EFFECT_DISPATCH_WIRE_BYTES
                || Sha256Digest::for_bytes(&bytes) != payload_digest
            {
                return Err(TaskFlowError::Corrupt(
                    "effect recovery wire material".to_string(),
                ));
            }
            let key = ProviderEffectKey::parse(key)
                .map_err(|_| TaskFlowError::Corrupt("effect provider key".to_string()))?;
            (Some(key), Some(bytes))
        }
        _ => {
            return Err(TaskFlowError::Corrupt(
                "partial effect recovery material".to_string(),
            ));
        }
    };
    let observation_kind: Option<String> = row
        .try_get("observation")
        .map_err(|_| TaskFlowError::Corrupt("effect observation column".to_string()))?;
    let evidence_digest: Option<String> = row
        .try_get("evidence_digest")
        .map_err(|_| TaskFlowError::Corrupt("effect evidence digest column".to_string()))?;
    let observed_at_ms: Option<i64> = row
        .try_get("observed_at_ms")
        .map_err(|_| TaskFlowError::Corrupt("effect observation timestamp column".to_string()))?;
    let observation = match (observation_kind, evidence_digest, observed_at_ms) {
        (None, None, None) => None,
        (Some(kind), Some(digest), Some(observed_at_ms)) => Some(EffectDispatchObservation {
            kind: EffectDispatchObservationKind::parse(&kind)?,
            evidence_digest: Sha256Digest::parse(digest)
                .map_err(|_| TaskFlowError::Corrupt("effect evidence digest".to_string()))?,
            observed_at_ms: to_u64(observed_at_ms)?,
        }),
        _ => {
            return Err(TaskFlowError::Corrupt(
                "partial effect dispatch observation".to_string(),
            ));
        }
    };
    let mut attempt = EffectDispatchAttempt {
        owner_agent_id: AgentId::parse(
            row.try_get::<String, _>("owner_agent_id")
                .map_err(|_| TaskFlowError::Corrupt("effect owner column".to_string()))?,
        )
        .map_err(|_| TaskFlowError::Corrupt("effect owner identity".to_string()))?,
        run_id: row
            .try_get("run_id")
            .map_err(|_| TaskFlowError::Corrupt("effect run id".to_string()))?,
        step_id: row
            .try_get("step_id")
            .map_err(|_| TaskFlowError::Corrupt("effect step id".to_string()))?,
        attempt: u32::try_from(
            row.try_get::<i64, _>("attempt")
                .map_err(|_| TaskFlowError::Corrupt("effect attempt".to_string()))?,
        )
        .map_err(|_| TaskFlowError::Corrupt("effect attempt".to_string()))?,
        intent_digest: Sha256Digest::parse(
            row.try_get::<String, _>("intent_digest")
                .map_err(|_| TaskFlowError::Corrupt("effect intent digest".to_string()))?,
        )
        .map_err(|_| TaskFlowError::Corrupt("effect intent digest".to_string()))?,
        payload_digest,
        provider_effect_key,
        wire_payload,
        binding_digest: Sha256Digest::parse(
            row.try_get::<String, _>("binding_digest")
                .map_err(|_| TaskFlowError::Corrupt("effect binding digest".to_string()))?,
        )
        .map_err(|_| TaskFlowError::Corrupt("effect binding digest".to_string()))?,
        destination_id: row
            .try_get("destination_id")
            .map_err(|_| TaskFlowError::Corrupt("effect destination".to_string()))?,
        authority_epoch: to_u64(
            row.try_get("authority_epoch")
                .map_err(|_| TaskFlowError::Corrupt("effect authority epoch".to_string()))?,
        )?,
        grant_id: row
            .try_get("grant_id")
            .map_err(|_| TaskFlowError::Corrupt("effect grant id".to_string()))?,
        grant_nonce_digest: Sha256Digest::parse(
            row.try_get::<String, _>("grant_nonce_digest")
                .map_err(|_| TaskFlowError::Corrupt("effect grant nonce digest".to_string()))?,
        )
        .map_err(|_| TaskFlowError::Corrupt("effect grant nonce digest".to_string()))?,
        record_command_id: row
            .try_get("record_command_id")
            .map_err(|_| TaskFlowError::Corrupt("effect record command id".to_string()))?,
        started_at_ms: to_u64(
            row.try_get("started_at_ms")
                .map_err(|_| TaskFlowError::Corrupt("effect start timestamp".to_string()))?,
        )?,
        append_profile_version: match row
            .try_get::<i64, _>("append_profile_version")
            .map_err(|_| TaskFlowError::Corrupt("effect append profile column".to_string()))?
        {
            0 => 0,
            1 => 1,
            _ => return Err(TaskFlowError::Corrupt("effect append profile".to_string())),
        },
        recovery_material_profile,
        observation,
        provider_binding: None,
        provider_binding_attempt: row
            .try_get::<Option<i64>, _>("binding_attempt")
            .map_err(|_| TaskFlowError::Corrupt("provider binding attempt column".to_string()))?
            .map(|value| {
                u32::try_from(value)
                    .map_err(|_| TaskFlowError::Corrupt("provider binding attempt".to_string()))
            })
            .transpose()?,
    };
    let writer_profile: i64 = row
        .try_get("writer_profile_version")
        .map_err(|_| TaskFlowError::Corrupt("effect writer profile column".to_string()))?;
    if !matches!(writer_profile, 0 | 1)
        || (writer_profile == 1 && attempt.append_profile_version != 1)
        || (attempt.recovery_material_profile == 1
            && attempt.append_profile_version == 1
            && (attempt.provider_effect_key.is_none() || attempt.wire_payload.is_none()))
    {
        return Err(TaskFlowError::Corrupt(
            "effect writer material profile".to_string(),
        ));
    }
    if attempt.recovery_material_profile == 1 {
        attempt.provider_binding = validate_provider_projection(&row, &attempt)?;
    } else {
        for column in [
            "provider_receipt_json",
            "initial_provider_receipt_json",
            "reconciled_provider_receipt_json",
            "binding_receipt_json",
            "binding_receipt_digest",
        ] {
            if row
                .try_get::<Option<String>, _>(column)
                .map_err(|_| TaskFlowError::Corrupt("effect receipt column".to_string()))?
                .is_some()
            {
                return Err(TaskFlowError::Corrupt(
                    "digest-only history has a typed provider binding".to_string(),
                ));
            }
        }
        if attempt.provider_binding_attempt.is_some() {
            return Err(TaskFlowError::Corrupt(
                "digest-only provider binding attempt".to_string(),
            ));
        }
    }
    Ok(attempt)
}

fn to_u64(value: i64) -> Result<u64, TaskFlowError> {
    u64::try_from(value).map_err(|_| TaskFlowError::Corrupt("negative effect integer".to_string()))
}

fn to_i64(value: u64) -> Result<i64, TaskFlowError> {
    i64::try_from(value).map_err(|_| TaskFlowError::Invalid("effect integer overflow".to_string()))
}

fn is_constraint(error: &sqlx::Error) -> bool {
    matches!(error, sqlx::Error::Database(database) if database.is_unique_violation() || database.is_foreign_key_violation() || database.is_check_violation())
}

pub(crate) async fn load_effect_dispatch_attempt(
    connection: &mut SqliteConnection,
    owner_agent_id: &str,
    run_id: &str,
    step_id: &str,
    attempt: u32,
) -> Result<Option<EffectDispatchAttempt>, TaskFlowError> {
    read_effect_attempt(connection, owner_agent_id, run_id, step_id, attempt).await
}

#[cfg(test)]
mod tests {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_contracts::Sha256Digest;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;

    use super::*;
    use crate::TaskFlowCommand;
    use crate::TaskFlowDefinition;
    use crate::TaskFlowEdgeSpec;
    use crate::TaskFlowFence;
    use crate::TaskFlowNodeKind;
    use crate::TaskFlowNodeSpec;
    use crate::TaskFlowTransition;

    const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

    fn fixture() -> (tempfile::TempDir, codex_hepta_paths::HeptaAgentLayout) {
        let temp = tempfile::tempdir().expect("temp root");
        let root = temp.path().canonicalize().expect("canonical temp root");
        let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let workspace = workspace.canonicalize().expect("canonical workspace");
        let manifest = AgentManifest::new(
            AgentId::parse(AGENT_ID).expect("agent id"),
            WorkspaceBinding::new(workspace, &fleet_root).expect("workspace binding"),
            ResourceBudget::local_default(),
        )
        .expect("manifest");
        let layout = registry.register(manifest).expect("register agent").layout;
        (temp, layout)
    }

    pub(super) async fn prepared_store(
        intent: &Sha256Digest,
        payload: &Sha256Digest,
    ) -> (
        tempfile::TempDir,
        codex_hepta_paths::HeptaAgentLayout,
        AutomationStore,
        TaskFlowFence,
    ) {
        prepared_store_with_catalog(intent, payload, /*original_current_v25*/ false).await
    }

    pub(super) async fn prepared_current_v25_store(
        intent: &Sha256Digest,
        payload: &Sha256Digest,
    ) -> (
        tempfile::TempDir,
        codex_hepta_paths::HeptaAgentLayout,
        AutomationStore,
        TaskFlowFence,
    ) {
        prepared_store_with_catalog(intent, payload, /*original_current_v25*/ true).await
    }

    async fn prepared_store_with_catalog(
        intent: &Sha256Digest,
        payload: &Sha256Digest,
        original_current_v25: bool,
    ) -> (
        tempfile::TempDir,
        codex_hepta_paths::HeptaAgentLayout,
        AutomationStore,
        TaskFlowFence,
    ) {
        let (temp, layout) = fixture();
        let store = if original_current_v25 {
            AutomationStore::open_current_v25_fixture(&layout).await
        } else {
            AutomationStore::open(&layout).await.expect("open store")
        };
        let fence = TaskFlowFence::new(
            AgentId::parse(AGENT_ID).expect("agent id"),
            "effect-owner",
            /*owner_epoch*/ 1,
            /*generation*/ 1,
            "effect-fence-1",
        )
        .expect("fence");
        let definition = TaskFlowDefinition::new(
            "effect-recovery",
            /*version*/ 1,
            "work",
            vec![
                TaskFlowNodeSpec::new("work", TaskFlowNodeKind::Activity),
                TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
                TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
            ],
            vec![
                TaskFlowEdgeSpec::new("work", "success"),
                TaskFlowEdgeSpec::new("work", "failure"),
            ],
            Vec::new(),
            Sha256Digest::for_bytes(b"effect-policy"),
        )
        .expect("definition");
        store
            .register_taskflow_definition(&definition, &fence, /*registered_at_ms*/ 10)
            .await
            .expect("register definition");
        store
            .create_taskflow_run(
                "effect-run",
                &definition.workflow_id,
                definition.version,
                definition.definition_digest(),
                "effect-thread",
                /*created_at_ms*/ 10,
            )
            .await
            .expect("create run");
        let run = store
            .claim_taskflow_run(
                "effect-run",
                &fence,
                /*now_ms*/ 20,
                /*lease_duration_ms*/ 10_000,
            )
            .await
            .expect("claim run");
        store
            .apply_taskflow_command(
                &TaskFlowCommand::new(
                    "effect-run",
                    "start-effect-run",
                    fence.clone(),
                    run.revision,
                    TaskFlowTransition::Start,
                    /*now_ms*/ 20,
                )
                .expect("start command"),
            )
            .await
            .expect("start run");
        store
            .prepare_taskflow_step(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                intent,
                payload,
                "prepare-effect",
                /*now_ms*/ 20,
            )
            .await
            .expect("prepare step");
        store
            .claim_taskflow_step(
                "effect-run",
                "work",
                /*attempt*/ 1,
                &fence,
                intent,
                payload,
                "claim-effect",
                /*now_ms*/ 20,
            )
            .await
            .expect("claim step");
        (temp, layout, store, fence)
    }

    #[tokio::test]
    async fn reopened_legacy_attempt_keeps_its_provider_key_for_later_attempts() {
        for persisted_key in [false, true] {
            let mut intent = crate::AuthorizedEffectIntent {
                run_id: "effect-run".to_string(),
                step_id: "work".to_string(),
                attempt: 1,
                operation_id: "operation.send".to_string(),
                subject_id: "agent.1".to_string(),
                destination_id: "provider:test".to_string(),
                payload_digest: Sha256Digest::for_bytes(b"effect-payload"),
                final_use_scope_digest: Sha256Digest::for_bytes(b"effect-scope"),
                policy_generation: 7,
                expected_predecessor_digest: None,
                dependencies: Vec::new(),
                compensation_for: None,
            };
            let (_temp, layout, store, fence) = prepared_store(
                &intent.digest().expect("intent digest"),
                &intent.payload_digest,
            )
            .await;
            let legacy = ProviderEffectKey::for_logical_effect(
                &intent.destination_id,
                "taskflow:effect-run:work",
            )
            .expect("legacy key");
            let fresh = store
                .taskflow_provider_effect_intent(&intent, b"effect-payload")
                .await
                .expect("new logical effect");
            assert_ne!(fresh.key, legacy);
            store
                .begin_effect_dispatch_attempt(
                    &intent.run_id,
                    &intent.step_id,
                    intent.attempt,
                    &intent.digest().expect("intent digest"),
                    &intent.payload_digest,
                    persisted_key.then_some(&legacy),
                    &Sha256Digest::for_bytes(b"effect-binding"),
                    &intent.destination_id,
                    7,
                    "legacy-grant",
                    &Sha256Digest::for_bytes(b"effect-nonce"),
                    "legacy-record",
                    &fence,
                    21,
                    /*retained_wire_payload*/ None,
                )
                .await
                .expect("persist legacy dispatch");
            store.close().await;
            let reopened = AutomationStore::open(&layout).await.expect("reopen store");
            // Attempts need not be contiguous; retain the original provider
            // identity even after an upgrade and owner restart.
            intent.attempt = 9;
            assert_eq!(
                reopened
                    .taskflow_provider_effect_intent(&intent, b"effect-payload")
                    .await
                    .expect("retry identity"),
                codex_hepta_contracts::ProviderEffectIntent::new(
                    legacy,
                    intent.payload_digest.clone(),
                )
            );
            intent.destination_id = "provider:other".to_string();
            let other = reopened
                .taskflow_provider_effect_intent(&intent, b"effect-payload")
                .await
                .expect("different destination has no previous occurrence");
            assert_eq!(
                other.key,
                ProviderEffectKey::for_taskflow_step(
                    &intent.destination_id,
                    &intent.run_id,
                    &intent.step_id,
                )
                .expect("new destination key")
            );
        }
    }

    #[tokio::test]
    async fn indeterminate_provider_evidence_reconciles_after_reopen_without_redispatch() {
        let intent = Sha256Digest::for_bytes(b"effect-intent");
        let payload = Sha256Digest::for_bytes(b"effect-payload");
        let (_temp, layout, store, fence) = prepared_store(&intent, &payload).await;
        let binding = Sha256Digest::for_bytes(b"effect-binding");
        let nonce = Sha256Digest::for_bytes(b"effect-nonce");
        let provider_effect_key =
            ProviderEffectKey::for_operation("provider:test", "effect-run", "work").expect("key");
        let started = store
            .begin_effect_dispatch_attempt(
                "effect-run",
                "work",
                1,
                &intent,
                &payload,
                Some(&provider_effect_key),
                &binding,
                "provider:test",
                7,
                "grant-1",
                &nonce,
                "record-effect",
                &fence,
                21,
                /*retained_wire_payload*/ None,
            )
            .await
            .expect("begin attempt");
        let EffectDispatchStart::Inserted(attempt) = started else {
            panic!("expected a new effect attempt");
        };
        assert_eq!(
            attempt.provider_effect_key.as_ref(),
            Some(&provider_effect_key)
        );

        let unknown = Sha256Digest::for_bytes(b"provider-unknown");
        let first = store
            .record_effect_dispatch_observation(
                "effect-run",
                "work",
                1,
                EffectDispatchObservationKind::Indeterminate,
                &unknown,
                22,
            )
            .await
            .expect("record indeterminate");
        assert_eq!(
            first.observation.as_ref().map(|value| value.kind),
            Some(EffectDispatchObservationKind::Indeterminate)
        );
        assert_eq!(
            store
                .pending_effect_dispatch_attempts(10)
                .await
                .expect("pending")
                .len(),
            1
        );

        store.close().await;
        let reopened = AutomationStore::open(&layout).await.expect("reopen store");
        let pending = reopened
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("pending after reopen");
        assert_eq!(pending.len(), 1);
        assert_eq!(pending[0].grant_id, "grant-1");
        assert_eq!(
            pending[0].provider_effect_key.as_ref(),
            Some(&provider_effect_key)
        );

        let terminal = Sha256Digest::for_bytes(b"provider-terminal");
        let settled = reopened
            .record_effect_dispatch_observation(
                "effect-run",
                "work",
                1,
                EffectDispatchObservationKind::Succeeded,
                &terminal,
                30,
            )
            .await
            .expect("terminal reconciliation");
        assert_eq!(
            settled.observation.as_ref().map(|value| value.kind),
            Some(EffectDispatchObservationKind::Succeeded)
        );
        assert_eq!(
            settled
                .observation
                .as_ref()
                .map(|value| value.evidence_digest.clone()),
            Some(terminal.clone())
        );
        assert_eq!(
            reopened
                .pending_effect_dispatch_attempts(10)
                .await
                .expect("terminal fact still awaits step/run projection")
                .len(),
            1,
        );

        let replay = reopened
            .record_effect_dispatch_observation(
                "effect-run",
                "work",
                1,
                EffectDispatchObservationKind::Succeeded,
                &terminal,
                31,
            )
            .await
            .expect("terminal replay");
        assert_eq!(replay.observation, settled.observation);
        assert!(matches!(
            reopened
                .record_effect_dispatch_observation(
                    "effect-run",
                    "work",
                    1,
                    EffectDispatchObservationKind::Failed,
                    &Sha256Digest::for_bytes(b"different-terminal"),
                    32,
                )
                .await,
            Err(TaskFlowError::Conflict(_))
        ));
        reopened.close().await;
    }
}

#[cfg(test)]
#[path = "effect_dispatch_admission_tests.rs"]
mod admission_tests;

#[cfg(test)]
#[path = "effect_dispatch_original_tests.rs"]
mod original_tests;

//! Append-only provider-contact evidence for final-use-authorized TaskFlow effects.
//!
//! These rows do not execute effects and grant no authority. The attempt row
//! only records that a verified final-use claim crossed the durable dispatch
//! boundary; the observation row records exactly one provider-owned recovery
//! fact. Keeping both immutable lets recovery repair the TaskFlow step without
//! ever inferring terminality from process-local control flow.

use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;

use crate::AutomationStore;
use crate::TaskFlowError;

/// Maximum exact provider payload retained by the durable dispatch owner.
/// Packet transports use this same bound before allocating or accepting bytes.
pub const MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES: usize = 1024 * 1024;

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

#[derive(Clone, Eq, PartialEq)]
pub(crate) struct EffectDispatchAttempt {
    pub(crate) run_id: String,
    pub(crate) step_id: String,
    pub(crate) attempt: u32,
    pub(crate) intent_digest: Sha256Digest,
    pub(crate) payload_digest: Sha256Digest,
    pub(crate) provider_effect_key: Option<ProviderEffectKey>,
    pub(crate) wire_payload: Option<Vec<u8>>,
    pub(crate) binding_digest: Sha256Digest,
    pub(crate) destination_id: String,
    pub(crate) authority_epoch: u64,
    pub(crate) grant_id: String,
    pub(crate) grant_nonce_digest: Sha256Digest,
    pub(crate) record_command_id: String,
    pub(crate) started_at_ms: u64,
    pub(crate) observation: Option<EffectDispatchObservation>,
}

impl std::fmt::Debug for EffectDispatchAttempt {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("EffectDispatchAttempt")
            .field("run_id", &self.run_id)
            .field("step_id", &self.step_id)
            .field("attempt", &self.attempt)
            .field("provider_effect_key", &self.provider_effect_key)
            .field("payload_digest", &self.payload_digest)
            .field(
                "wire_payload_bytes",
                &self.wire_payload.as_ref().map(Vec::len),
            )
            .field("observation", &self.observation)
            .finish_non_exhaustive()
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum EffectDispatchStart {
    Inserted(EffectDispatchAttempt),
    Existing(EffectDispatchAttempt),
}

impl AutomationStore {
    #[allow(clippy::too_many_arguments)]
    pub(crate) async fn begin_effect_dispatch_attempt(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
        intent_digest: &Sha256Digest,
        payload_digest: &Sha256Digest,
        provider_effect_key: Option<&ProviderEffectKey>,
        wire_payload: Option<&[u8]>,
        binding_digest: &Sha256Digest,
        destination_id: &str,
        authority_epoch: u64,
        grant_id: &str,
        grant_nonce_digest: &Sha256Digest,
        record_command_id: &str,
        started_at_ms: u64,
    ) -> Result<EffectDispatchStart, TaskFlowError> {
        validate_reconciliation_payload(provider_effect_key, payload_digest, wire_payload)?;
        let inserted = sqlx::query(
            "INSERT INTO taskflow_effect_dispatch_attempts (
                owner_agent_id, run_id, step_id, attempt, intent_digest,
                payload_digest, binding_digest, destination_id, authority_epoch,
                grant_id, grant_nonce_digest, record_command_id, started_at_ms,
                provider_effect_key, wire_payload
             ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
        .bind(wire_payload)
        .execute(self.taskflow_pool())
        .await;

        match inserted {
            Ok(_) => {
                let attempt = self
                    .effect_dispatch_attempt(run_id, step_id, attempt)
                    .await?
                    .ok_or_else(|| {
                        TaskFlowError::Corrupt(
                            "effect dispatch attempt vanished after insert".to_string(),
                        )
                    })?;
                Ok(EffectDispatchStart::Inserted(attempt))
            }
            Err(error) if is_constraint(&error) => {
                let existing = self
                    .effect_dispatch_attempt(run_id, step_id, attempt)
                    .await?
                    .ok_or_else(|| {
                        TaskFlowError::Conflict(
                            "effect dispatch identity conflicts with durable evidence".to_string(),
                        )
                    })?;
                if existing.intent_digest != *intent_digest
                    || existing.payload_digest != *payload_digest
                    || existing.provider_effect_key.as_ref() != provider_effect_key
                    || existing.wire_payload.as_deref() != wire_payload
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

    pub(crate) async fn effect_dispatch_attempt(
        &self,
        run_id: &str,
        step_id: &str,
        attempt: u32,
    ) -> Result<Option<EffectDispatchAttempt>, TaskFlowError> {
        let row = sqlx::query(
            "SELECT a.*,
                    COALESCE(r.observation, o.observation) AS observation,
                    COALESCE(r.evidence_digest, o.evidence_digest) AS evidence_digest,
                    COALESCE(r.observed_at_ms, o.observed_at_ms) AS observed_at_ms
             FROM taskflow_effect_dispatch_attempts a
             LEFT JOIN taskflow_effect_dispatch_observations o
               ON o.owner_agent_id = a.owner_agent_id
              AND o.run_id = a.run_id
              AND o.step_id = a.step_id
              AND o.attempt = a.attempt
             LEFT JOIN taskflow_effect_dispatch_reconciliations r
               ON r.owner_agent_id = a.owner_agent_id
              AND r.run_id = a.run_id
              AND r.step_id = a.step_id
              AND r.attempt = a.attempt
             WHERE a.owner_agent_id = ? AND a.run_id = ? AND a.step_id = ?
               AND a.attempt = ?",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(run_id)
        .bind(step_id)
        .bind(i64::from(attempt))
        .fetch_optional(self.taskflow_pool())
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        row.map(effect_attempt_from_row).transpose()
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
        let rows = sqlx::query(
            "SELECT a.*,
                    COALESCE(r.observation, o.observation) AS observation,
                    COALESCE(r.evidence_digest, o.evidence_digest) AS evidence_digest,
                    COALESCE(r.observed_at_ms, o.observed_at_ms) AS observed_at_ms
             FROM taskflow_effect_dispatch_attempts a
             LEFT JOIN taskflow_effect_dispatch_observations o
               ON o.owner_agent_id = a.owner_agent_id
              AND o.run_id = a.run_id
              AND o.step_id = a.step_id
              AND o.attempt = a.attempt
             LEFT JOIN taskflow_effect_dispatch_reconciliations r
               ON r.owner_agent_id = a.owner_agent_id
              AND r.run_id = a.run_id
              AND r.step_id = a.step_id
              AND r.attempt = a.attempt
             WHERE a.owner_agent_id = ?
               AND r.run_id IS NULL
               AND (o.run_id IS NULL OR o.observation = 'indeterminate')
             ORDER BY a.started_at_ms, a.run_id, a.step_id, a.attempt
             LIMIT ?",
        )
        .bind(self.taskflow_owner_agent_id().as_str())
        .bind(
            i64::try_from(limit)
                .map_err(|_| TaskFlowError::Invalid("effect recovery scan limit".to_string()))?,
        )
        .fetch_all(self.taskflow_pool())
        .await
        .map_err(|_| TaskFlowError::Unavailable)?;
        rows.into_iter().map(effect_attempt_from_row).collect()
    }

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
                    evidence_digest, observed_at_ms
                 ) VALUES (?, ?, ?, ?, ?, ?, ?)",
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
                evidence_digest, observed_at_ms
             ) VALUES (?, ?, ?, ?, ?, ?, ?)",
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

fn effect_attempt_from_row(
    row: sqlx::sqlite::SqliteRow,
) -> Result<EffectDispatchAttempt, TaskFlowError> {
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
    let provider_effect_key = row
        .try_get::<Option<String>, _>("provider_effect_key")
        .map_err(|_| TaskFlowError::Corrupt("effect provider identity column".to_string()))?
        .map(ProviderEffectKey::parse)
        .transpose()
        .map_err(|_| TaskFlowError::Corrupt("effect provider identity".to_string()))?;
    let payload_digest = Sha256Digest::parse(
        row.try_get::<String, _>("payload_digest")
            .map_err(|_| TaskFlowError::Corrupt("effect payload digest".to_string()))?,
    )
    .map_err(|_| TaskFlowError::Corrupt("effect payload digest".to_string()))?;
    let wire_payload = row
        .try_get::<Option<Vec<u8>>, _>("wire_payload")
        .map_err(|_| TaskFlowError::Corrupt("effect recovery payload column".to_string()))?;
    validate_reconciliation_payload(
        provider_effect_key.as_ref(),
        &payload_digest,
        wire_payload.as_deref(),
    )
    .map_err(|_| TaskFlowError::Corrupt("effect recovery payload binding".to_string()))?;
    Ok(EffectDispatchAttempt {
        provider_effect_key,
        wire_payload,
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
        observation,
    })
}

pub(crate) fn validate_reconciliation_payload(
    provider_effect_key: Option<&ProviderEffectKey>,
    payload_digest: &Sha256Digest,
    wire_payload: Option<&[u8]>,
) -> Result<(), TaskFlowError> {
    // v20/v22 key-only rows are valid. Only newly opted-in payloads require
    // the durable identity, nonempty bound and exact signed payload digest.
    if let Some(bytes) = wire_payload
        && (provider_effect_key.is_none()
            || bytes.is_empty()
            || bytes.len() > MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES
            || Sha256Digest::for_bytes(bytes) != *payload_digest)
    {
        return Err(TaskFlowError::Invalid(
            "effect recovery payload is not bound to the provider identity/digest".to_string(),
        ));
    }
    Ok(())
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
    use crate::TaskFlowDefinition;
    use crate::TaskFlowEdgeSpec;
    use crate::TaskFlowFence;
    use crate::TaskFlowNodeKind;
    use crate::TaskFlowNodeSpec;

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

    async fn prepared_store() -> (
        tempfile::TempDir,
        codex_hepta_paths::HeptaAgentLayout,
        AutomationStore,
        TaskFlowFence,
    ) {
        let (temp, layout) = fixture();
        let store = AutomationStore::open(&layout).await.expect("open store");
        let fence = TaskFlowFence::new(
            AgentId::parse(AGENT_ID).expect("agent id"),
            "effect-owner",
            1,
            1,
            "effect-fence-1",
        )
        .expect("fence");
        let definition = TaskFlowDefinition::new(
            "effect-recovery",
            1,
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
            .register_taskflow_definition(&definition, &fence, 10)
            .await
            .expect("register definition");
        store
            .create_taskflow_run(
                "effect-run",
                &definition.workflow_id,
                definition.version,
                definition.definition_digest(),
                "effect-thread",
                10,
            )
            .await
            .expect("create run");
        store
            .claim_taskflow_run("effect-run", &fence, 20, 10_000)
            .await
            .expect("claim run");
        (temp, layout, store, fence)
    }

    #[tokio::test]
    async fn indeterminate_provider_evidence_reconciles_after_reopen_without_redispatch() {
        let (_temp, layout, store, _fence) = prepared_store().await;
        let intent = Sha256Digest::for_bytes(b"effect-intent");
        let payload = Sha256Digest::for_bytes(b"effect-payload");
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
                None,
                &binding,
                "provider:test",
                7,
                "grant-1",
                &nonce,
                "record-effect",
                21,
            )
            .await
            .expect("begin attempt");
        let EffectDispatchStart::Inserted(attempt) = started else {
            panic!("expected a new effect attempt");
        };
        assert_eq!(attempt.wire_payload, None);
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
        assert_eq!(pending[0].wire_payload, None);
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
        assert!(
            reopened
                .pending_effect_dispatch_attempts(10)
                .await
                .expect("no pending after terminal")
                .is_empty()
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
    async fn begin_recovery_payload(
        store: &AutomationStore,
        key: Option<&ProviderEffectKey>,
        digest: &Sha256Digest,
        payload: Option<&[u8]>,
    ) -> Result<EffectDispatchStart, TaskFlowError> {
        store
            .begin_effect_dispatch_attempt(
                "effect-run",
                "work",
                1,
                &Sha256Digest::for_bytes(b"effect-intent"),
                digest,
                key,
                payload,
                &Sha256Digest::for_bytes(b"effect-binding"),
                "provider:test",
                7,
                "grant-payload",
                &Sha256Digest::for_bytes(b"payload-nonce"),
                "payload-command",
                30,
            )
            .await
    }

    #[tokio::test]
    async fn exact_recovery_payload_survives_restart_without_mutating_legacy_key_only_rows() {
        const WIRE: &[u8] = b"private exact recovery packet";
        for stored in [None, Some(WIRE)] {
            let (_temp, layout, store, _fence) = prepared_store().await;
            let key = ProviderEffectKey::for_operation("provider:test", "effect-run", "work")
                .expect("key");
            let digest = Sha256Digest::for_bytes(WIRE);
            let first = begin_recovery_payload(&store, Some(&key), &digest, stored)
                .await
                .expect("first barrier");
            let EffectDispatchStart::Inserted(first) = first else {
                panic!("new barrier required")
            };
            assert_eq!(first.wire_payload.as_deref(), stored);
            assert!(!format!("{first:?}").contains("wire_payload:"));
            store.close().await;
            let reopened = AutomationStore::open(&layout).await.expect("reopen");
            let pending = reopened
                .authorized_taskflow_effect_attempt("effect-run", "work", 1)
                .await
                .expect("read pending")
                .expect("retained pending");
            assert_eq!(pending.provider_effect_key.as_ref(), Some(&key));
            assert_eq!(pending.wire_payload.as_deref(), stored);
            assert!(!format!("{pending:?}").contains("wire_payload:"));
            assert!(matches!(
                begin_recovery_payload(&reopened, Some(&key), &digest, stored)
                    .await
                    .expect("same barrier"),
                EffectDispatchStart::Existing(_)
            ));
            let changed = if stored.is_some() { None } else { Some(WIRE) };
            assert!(matches!(
                begin_recovery_payload(&reopened, Some(&key), &digest, changed).await,
                Err(TaskFlowError::Conflict(_))
            ));
            assert!(sqlx::query("UPDATE taskflow_effect_dispatch_attempts SET wire_payload = ? WHERE run_id = 'effect-run'")
                .bind(b"rewrite".as_slice()).execute(reopened.taskflow_pool()).await.is_err());
            let retained = reopened
                .authorized_taskflow_effect_attempt("effect-run", "work", 1)
                .await
                .expect("unchanged pending")
                .expect("present");
            assert_eq!(retained.wire_payload.as_deref(), stored);
            reopened.close().await;
        }
    }

    #[tokio::test]
    async fn invalid_recovery_bytes_cannot_cross_the_durable_dispatch_barrier() {
        const WIRE: &[u8] = b"exact packet";
        let (_temp, _layout, store, _fence) = prepared_store().await;
        let key =
            ProviderEffectKey::for_operation("provider:test", "effect-run", "work").expect("key");
        let digest = Sha256Digest::for_bytes(WIRE);
        let oversized = vec![0_u8; MAX_EFFECT_RECONCILIATION_PAYLOAD_BYTES + 1];
        for (identity, bytes) in [
            (Some(&key), b"".as_slice()),
            (Some(&key), b"other packet".as_slice()),
            (Some(&key), oversized.as_slice()),
            (None, WIRE),
        ] {
            assert!(matches!(
                begin_recovery_payload(&store, identity, &digest, Some(bytes)).await,
                Err(TaskFlowError::Invalid(_))
            ));
            assert!(
                store
                    .effect_dispatch_attempt("effect-run", "work", 1)
                    .await
                    .expect("barrier read")
                    .is_none()
            );
        }
        store.close().await;
    }

    #[tokio::test]
    async fn corrupt_durable_recovery_payload_is_not_returned_to_a_provider() {
        const WIRE: &[u8] = b"exact packet";
        let (_temp, _layout, store, _fence) = prepared_store().await;
        let key =
            ProviderEffectKey::for_operation("provider:test", "effect-run", "work").expect("key");
        begin_recovery_payload(
            &store,
            Some(&key),
            &Sha256Digest::for_bytes(WIRE),
            Some(WIRE),
        )
        .await
        .expect("barrier");
        // Explicit storage-corruption injection bypasses the immutable owner
        // trigger; the reader must still recheck the signed digest binding.
        sqlx::query("DROP TRIGGER taskflow_effect_dispatch_attempts_no_update")
            .execute(store.taskflow_pool())
            .await
            .expect("fault injection only");
        sqlx::query("UPDATE taskflow_effect_dispatch_attempts SET wire_payload = ?")
            .bind(b"corrupt packet".as_slice())
            .execute(store.taskflow_pool())
            .await
            .expect("corrupt storage");
        assert!(matches!(
            store
                .authorized_taskflow_effect_attempt("effect-run", "work", 1)
                .await,
            Err(crate::AuthorizedEffectError::TaskFlow(
                TaskFlowError::Corrupt(_)
            ))
        ));
        store.close().await;
    }
}

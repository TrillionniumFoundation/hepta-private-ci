use super::*;

// The registration is temporary and only this fixture owns its signing key.
#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn frozen_credit_over_signed_objective_socket() -> Result<()> {
    exercise_frozen_credit_socket(FrozenCreditHostProfile::Development).await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn frozen_credit_preserves_default_production_host_gate() -> Result<()> {
    exercise_frozen_credit_socket(FrozenCreditHostProfile::Production).await
}

enum FrozenCreditHostProfile {
    Development,
    Production,
}

async fn exercise_frozen_credit_socket(profile_mode: FrozenCreditHostProfile) -> Result<()> {
    use codex_hepta_agent_protocol::AuthBusObjectiveBody;
    use codex_hepta_agent_protocol::AuthBusObjectiveIngress;
    use codex_hepta_agent_protocol::ObjectiveStartOutcome;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditBatchV1;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditRow;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditSplit;
    use codex_hepta_authbus::SignedMessageClaims;
    use codex_hepta_objective::canonical_objective_intent_digest_v1;
    use codex_hepta_objective::decode_source_envelope_json_v1;
    use codex_hepta_supervisor::AgentCommand;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::Generation;
    use codex_hepta_types::StableId;
    use std::time::Instant;
    const Q: i64 = 1 << 24;
    let mut fleet = FleetHarness::new()?;
    let agent = fleet.register(AGENT_ID, "frozen-credit-test")?;
    let model = responses::start_mock_server().await;
    MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    let key = SigningKey::from_bytes(&[93; 32]);
    let home = agent.layout.home_root();
    std::fs::set_permissions(home, std::fs::Permissions::from_mode(0o700))?;
    let trust = home.join("objective-trust.json");
    write_trust(&trust, &agent.agent_id, &key, &[], false)?;
    let protected = tempfile::tempdir()?;
    std::fs::set_permissions(protected.path(), std::fs::Permissions::from_mode(0o700))?;
    let checkpoint = protected.path().join("checkpoint.json");
    let evidence = HeptaEvidenceStore::open(&SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::from_absolute_path(home)?,
    ))
    .await?;
    let frontier = evidence.authbus_replay_frontier_digest().await?;
    drop(evidence);
    write_checkpoint(&checkpoint, &agent.agent_id, 1, frontier)?;
    let profile = home.join("objective-profile.json");
    std::fs::write(&profile, FROZEN_TEST_PROFILE)?;
    std::fs::set_permissions(&profile, std::fs::Permissions::from_mode(0o600))?;
    let profile_env = match profile_mode {
        FrozenCreditHostProfile::Development => "HEPTA_INTUITION_PROFILE=development",
        FrozenCreditHostProfile::Production => "HEPTA_INTUITION_PROFILE=production",
    };
    let command = AgentCommand::new(
        "/usr/bin/env",
        vec![
            profile_env.into(),
            support::fleet::agentd_binary()?.into_os_string(),
            "--authbus-trust-file".into(),
            trust.into_os_string(),
            "--authbus-checkpoint-file".into(),
            checkpoint.into_os_string(),
            "--objective-profile-file".into(),
            profile.into_os_string(),
        ],
    )?;
    fleet
        .supervisor
        .start(&agent.agent_id, command, Instant::now())?;
    let (control, _) = fleet.wait_ready(&agent, 1).await?;
    let mut src: serde_json::Value = serde_json::from_str(FROZEN_TEST_SOURCE)?;
    let source = decode_source_envelope_json_v1(FROZEN_TEST_SOURCE.as_bytes())?;
    src["intentDigest"] = canonical_objective_intent_digest_v1(&source)?
        .to_string()
        .into();
    let model_digest = Digest32::of_bytes(b"frozen-test-model").to_string();
    let batch = FrozenCreditBatchV1 {
        cutoff_sequence: 2,
        global_training_count: 1,
        rows: vec![FrozenCreditRow {
            action_id: "observation.1".to_string(),
            source_receipt_digest: Digest32::of_bytes(b"source-1").to_string(),
            feedback_receipt_digest: Digest32::of_bytes(b"feedback-1").to_string(),
            action_sequence: 1,
            feedback_sequence: 2,
            split: FrozenCreditSplit::Training,
            signed_drive_q24: [Q, -Q],
            probability_q24: [Q / 4, Q / 4],
            observed_group: 1,
        }],
    };
    let body = AuthBusObjectiveBody {
        spawn_generation: 1,
        run_id: "run.frozen.1".to_string(),
        objective_revision: 1,
        source_envelope_json: serde_json::to_string(&src)?,
        runtime_body_digest: Digest32::of_bytes(b"runtime").to_string(),
        preference_state_digest: Digest32::of_bytes(b"preference").to_string(),
        model_tuple_digest: model_digest,
        prompt_registry_digest: Digest32::of_bytes(b"prompts").to_string(),
        artifact_set_digest: Digest32::of_bytes(b"artifacts").to_string(),
        authority_epoch: 1,
        frozen_credit_v1: Some(batch),
    };
    let now = u64::try_from(SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis())?;
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(agent.agent_id.as_str().as_bytes());
    let signed_digest = Digest32::of_bytes(&serde_json::to_vec(&body)?);
    let claims = SignedMessageClaims {
        issuer_id: StableId::new(ISSUER_ID)?,
        key_epoch: Generation::new(1)?,
        message_id: StableId::new("message.frozen.1")?,
        subject_id: StableId::new(agent.agent_id.as_str())?,
        scope_digest: Digest32::of_bytes(&scope),
        payload_digest: signed_digest,
        sequence: 1,
        expires_at_ms: now + 200_000,
    };
    let req = AuthBusObjectiveIngress {
        issuer_id: ISSUER_ID.to_string(),
        key_epoch: 1,
        message_id: claims.message_id.to_string(),
        sequence: 1,
        expires_at_ms: claims.expires_at_ms,
        signature_hex: hex(&key.sign(&claims.signing_bytes()).to_bytes()),
        body,
    };
    let mut altered = req.clone();
    altered
        .body
        .frozen_credit_v1
        .as_mut()
        .ok_or_else(|| anyhow::anyhow!("fixture preview"))?
        .rows[0]
        .observed_group = 2;
    assert!(control.objective_start(altered).await.is_err());
    let result = control.objective_start(req.clone()).await;
    if matches!(profile_mode, FrozenCreditHostProfile::Production) {
        let Err(failure) = result else {
            anyhow::bail!("production must reject a missing product host");
        };
        ensure!(
            failure
                .to_string()
                .contains("agentd.intuition.service.production_product_host_required")
        );
        ensure!(physical_send_count(&model).await == 0);
        return Ok(());
    }
    let ObjectiveStartOutcome::Admitted { receipt } = result? else {
        anyhow::bail!("expected admitted")
    };
    let proposal = receipt
        .frozen_credit_preview_v1
        .context("missing preview")?;
    ensure!(
        proposal.signed_body_digest == signed_digest.to_string()
            && proposal.delta_q24 == [3 * Q / 8, Q / 8]
            && proposal.matched_feedback_count == 1
    );
    let ObjectiveStartOutcome::Admitted { receipt: again } = control.objective_start(req).await?
    else {
        anyhow::bail!("expected replay")
    };
    ensure!(again.idempotent && again.frozen_credit_preview_v1.as_ref() == Some(&proposal));
    ensure!(physical_send_count(&model).await == 0);
    println!(
        "frozen objective socket receipt {}",
        serde_json::to_string(&proposal)?
    );
    Ok(())
}

const FROZEN_TEST_PROFILE: &str = r#"{
  "profileId": "objective.profile.production.v1",
  "profileRevision": 1,
  "expectedInputSchemaDigest": "1111111111111111111111111111111111111111111111111111111111111111",
  "expectedNormalizationProfileDigest": "2222222222222222222222222222222222222222222222222222222222222222",
  "principalScopeDigest": "3333333333333333333333333333333333333333333333333333333333333333",
  "principalScope": "principal.production",
  "allowedLocales": [
    "en-US"
  ],
  "maximumSourceAgeMicros": 4000000000000000,
  "maximumFutureSkewMicros": 1000000,
  "deadlineRequired": true,
  "allowedTrustedSourceIdentities": [
    "issuer:native-authbus-test"
  ],
  "constraints": [
    {
      "sourceConstraintId": "latency.ceiling",
      "expectedUnit": "micros",
      "class": "task",
      "axis": "latency.micros"
    }
  ],
  "predicates": [
    {
      "sourcePredicateId": "task.success",
      "expectedUnit": "ratio",
      "axis": "task.success.ratio"
    },
    {
      "sourcePredicateId": "task.terminal",
      "expectedUnit": "boolean",
      "axis": "task.terminal"
    }
  ],
  "actions": [
    {
      "sourceActionClass": "read",
      "actionId": "action.read"
    }
  ],
  "softDimensions": [
    {
      "sourceDimensionId": "quality",
      "expectedUnit": "ratio",
      "expectedDirection": "maximize",
      "dimension": "quality.ratio",
      "baselineWeightQ32": 2147483648
    }
  ],
  "evidenceRequirements": [
    {
      "sourceRequirementId": "evidence.quality",
      "axis": "evidence.confidence"
    }
  ],
  "resources": {
    "timeMicros": {
      "constraintId": "resource.time.1",
      "axis": "resource.time",
      "class": "task",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "tokenCount": {
      "constraintId": "resource.tokens.2",
      "axis": "resource.tokens",
      "class": "task",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "computeMicros": {
      "constraintId": "resource.compute.3",
      "axis": "resource.compute",
      "class": "environment",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "memoryBytes": {
      "constraintId": "resource.memory.4",
      "axis": "resource.memory",
      "class": "environment",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "networkBytes": {
      "constraintId": "resource.network.5",
      "axis": "resource.network",
      "class": "principal",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    },
    "externalEffectCount": {
      "constraintId": "resource.effects.6",
      "axis": "resource.effects",
      "class": "principal",
      "q32PerSourceUnit": 1,
      "evidenceSource": "profile.resource"
    }
  },
  "risk": {
    "evidenceSource": "profile.risk",
    "class": "principal",
    "riskConstraintId": "risk.class",
    "riskAxis": "risk.value",
    "lowValueQ32": 0,
    "mediumValueQ32": 1,
    "highValueQ32": 2,
    "criticalValueQ32": 3,
    "rollbackConstraintId": "risk.rollback",
    "rollbackAxis": "risk.rollback.value",
    "rollbackNoneValueQ32": 0,
    "rollbackReversibleValueQ32": 1,
    "rollbackCompensatableValueQ32": 2,
    "rollbackIrreversibleValueQ32": 3,
    "compensationConstraintId": "risk.compensation",
    "compensationAxis": "risk.compensation.value",
    "compensationFalseValueQ32": 0,
    "compensationTrueValueQ32": 1,
    "abstentionConstraintId": "risk.abstention",
    "abstentionAxis": "risk.abstention.value",
    "abstentionRules": [
      {
        "sourceRule": "ask",
        "valueQ32": 1
      }
    ]
  }
}"#;

const FROZEN_TEST_SOURCE: &str = r#"{
  "requestId": "request.frozen",
  "principalScopeDigest": "3333333333333333333333333333333333333333333333333333333333333333",
  "intentDigest": "1111111111111111111111111111111111111111111111111111111111111111",
  "structuredIntent": {
    "successPredicates": [
      {
        "predicateId": "task.success",
        "unit": "ratio",
        "comparator": "gte",
        "boundQ32": 2147483648,
        "evidenceSourceId": "observer.task",
        "terminal": false
      }
    ],
    "terminalConditions": [
      {
        "predicateId": "task.terminal",
        "unit": "boolean",
        "comparator": "eq",
        "boundQ32": 4294967296,
        "evidenceSourceId": "observer.task",
        "terminal": true
      }
    ],
    "legalActionClasses": [
      "read"
    ],
    "forbiddenActionClasses": [],
    "confirmationActionClasses": [],
    "constraints": [
      {
        "constraintId": "latency.ceiling",
        "unit": "micros",
        "comparator": "lte",
        "boundQ32": 5000,
        "evidenceSourceId": "observer.clock",
        "terminal": false
      }
    ],
    "softDimensions": [
      {
        "dimensionId": "quality",
        "unit": "ratio",
        "direction": "maximize",
        "minimumWeightQ32": 0,
        "maximumWeightQ32": 4294967296
      }
    ],
    "evidenceRequirements": [
      {
        "requirementId": "evidence.quality",
        "evidenceSourceId": "observer.evidence",
        "minimumConfidencePpm": 900000,
        "terminal": true
      }
    ],
    "resources": {
      "timeMicros": 10000,
      "tokenCount": 1000,
      "computeMicros": 50000,
      "memoryBytes": 1048576,
      "networkBytes": 0,
      "externalEffectCount": 0
    },
    "risk": {
      "riskClass": "low",
      "abstentionRule": "ask",
      "rollbackClass": "reversible",
      "compensationRequired": false
    },
    "provenance": {
      "sourceDigest": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
      "normalizationProfileDigest": "2222222222222222222222222222222222222222222222222222222222222222"
    }
  },
  "sourceTrustClass": "authorized_adapter",
  "locale": "en-US",
  "observedAt": "2025-01-01T00:00:00Z",
  "deadline": "2099-01-01T00:00:00Z",
  "inputSchemaDigest": "1111111111111111111111111111111111111111111111111111111111111111"
}"#;

//! Native route and legacy Codex route must share one non-authorizing gate.

use pretty_assertions::assert_eq;

use super::*;
use codex_execution_core::Currentness;
use codex_execution_core::EXECUTION_SCHEMA_VERSION;
use codex_execution_core::ExecutionIntent;
use codex_execution_core::ExecutionRecord;
use codex_execution_core::FinalUse;

fn digest(value: u8) -> String {
    format!("{value:064x}")
}

fn native_intent() -> ExecutionIntent {
    ExecutionIntent {
        binding: ExecutionBinding {
            schema_version: EXECUTION_SCHEMA_VERSION,
            run_id: "run-native-1".into(),
            turn_id: "turn-native-1".into(),
            cell_id: Some("cell-native-1".into()),
            organ_id: None,
            operation_id: "native-op-1".into(),
            principal: "agentd-1".into(),
            objective_digest: digest(/*value*/ 1),
            policy_digest: digest(/*value*/ 2),
            candidate_digest: digest(/*value*/ 3),
            host: "host-1".into(),
            generation: 1,
            idempotency_key: "native-idempotency-1".into(),
            predecessor: None,
            currentness: Currentness::Current,
            final_use: FinalUse::NotGranted,
            rollback_reference: Some("rollback-native-1".into()),
        },
        class: ExecutionClass::DurableProcess,
        payload_digest: digest(/*value*/ 4),
    }
}

#[test]
fn native_intent_requires_no_codex_session_or_model_and_grants_no_authority() {
    let intent = native_intent();
    let candidate = propose_native_shadow_execution_v1(intent.clone()).unwrap();
    assert_eq!(candidate.intent, intent);
    assert_eq!(
        candidate.record_digest,
        ExecutionRecord::ExecutionIntent(intent).digest().unwrap()
    );
}

#[test]
fn shadow_native_route_rejects_unbounded_or_unauthorized_input() {
    let mut intent = native_intent();
    intent.binding.currentness = Currentness::Stale;
    assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());
    intent.binding.currentness = Currentness::Current;
    intent.binding.final_use = FinalUse::Verified {
        grant_digest: digest(/*value*/ 5),
        verifier_receipt_digest: digest(/*value*/ 6),
    };
    assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());
    intent.binding.final_use = FinalUse::NotGranted;
    intent.binding.predecessor = Some(digest(/*value*/ 7));
    assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());
    intent.binding.predecessor = None;
    intent.binding.rollback_reference = None;
    assert!(propose_native_shadow_execution_v1(intent).is_err());
}

mod original_native_contract {
    //! The native entrypoint must not require a Codex session or carry authority.
    use super::*;
    use codex_execution_core::Currentness;
    use codex_execution_core::EXECUTION_SCHEMA_VERSION;
    use codex_execution_core::ExecutionBinding;
    use codex_execution_core::ExecutionClass;
    use codex_execution_core::FinalUse;
    use pretty_assertions::assert_eq;

    fn digest(value: u8) -> String {
        format!("{value:064x}")
    }

    fn native_intent() -> ExecutionIntent {
        ExecutionIntent {
            binding: ExecutionBinding {
                schema_version: EXECUTION_SCHEMA_VERSION,
                run_id: "native-run-1".into(),
                turn_id: "native-turn-1".into(),
                cell_id: Some("native-cell-1".into()),
                organ_id: None,
                operation_id: "native-op-1".into(),
                principal: "native-agentd-1".into(),
                objective_digest: digest(1),
                policy_digest: digest(2),
                candidate_digest: digest(3),
                host: "host-1".into(),
                generation: 1,
                idempotency_key: "native-idempotency-1".into(),
                predecessor: None,
                currentness: Currentness::Current,
                final_use: FinalUse::NotGranted,
                rollback_reference: Some("native-rollback-1".into()),
            },
            class: ExecutionClass::DurableProcess,
            payload_digest: digest(4),
        }
    }

    #[test]
    fn native_proposal_has_canonical_record_identity_without_codex_types() -> anyhow::Result<()> {
        let intent = native_intent();
        let candidate = propose_native_shadow_execution_v1(intent.clone())?;
        assert_eq!(candidate.intent, intent);
        assert_eq!(
            candidate.record_digest,
            ExecutionRecord::ExecutionIntent(intent).digest()?
        );
        Ok(())
    }

    #[test]
    fn rejects_stale_generation_and_verified_or_injected_grants() {
        let mut intent = native_intent();
        intent.binding.currentness = Currentness::Stale;
        assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());

        intent.binding.currentness = Currentness::Current;
        intent.binding.final_use = FinalUse::Verified {
            grant_digest: digest(5),
            verifier_receipt_digest: digest(6),
        };
        assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());

        intent.binding.final_use = FinalUse::NotGranted;
        intent.binding.predecessor = Some(digest(7));
        assert!(propose_native_shadow_execution_v1(intent).is_err());
    }

    #[test]
    fn rejects_missing_rollback_and_invalid_canonical_identities() {
        let mut intent = native_intent();
        intent.binding.rollback_reference = None;
        assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());

        intent.binding.rollback_reference = Some("native-rollback-1".into());
        intent.binding.operation_id.clear();
        assert!(propose_native_shadow_execution_v1(intent.clone()).is_err());

        intent.binding.operation_id = "native-op-1".into();
        intent.payload_digest = "incomplete".into();
        assert!(propose_native_shadow_execution_v1(intent).is_err());
    }
}

mod original_codex_bridge_contract {
    //! Compare Codex Bridge translation with the independent native admission path.
    use super::*;
    use codex_execution_core::Currentness;
    use codex_execution_core::EXECUTION_SCHEMA_VERSION;
    use codex_execution_core::FinalUse;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;
    use pretty_assertions::assert_eq;

    fn fixture() -> anyhow::Result<(ExecutionBinding, CodexOperationIntent)> {
        let payload = Digest32::of_bytes(b"checked-bridge-payload");
        Ok((
            ExecutionBinding {
                schema_version: EXECUTION_SCHEMA_VERSION,
                run_id: "bridge-run-1".into(),
                turn_id: "bridge-turn-1".into(),
                cell_id: None,
                organ_id: Some("bridge-organ-1".into()),
                operation_id: "bridge-operation".into(),
                principal: "agentd-1".into(),
                objective_digest: Digest32::of_bytes(b"objective").to_string(),
                policy_digest: Digest32::of_bytes(b"policy").to_string(),
                candidate_digest: Digest32::of_bytes(b"candidate").to_string(),
                host: "host-1".into(),
                generation: 3,
                idempotency_key: "bridge-idempotency-1".into(),
                predecessor: None,
                currentness: Currentness::Current,
                final_use: FinalUse::NotGranted,
                rollback_reference: None,
            },
            CodexOperationIntent {
                operation_id: StableId::new("bridge-operation")?,
                thread_id: StableId::new("bridge-thread")?,
                method_id: StableId::new("bridge-method")?,
                payload_digest: payload,
                lease_payload_digest: payload,
                deadline_ms: 100,
                app_server_binding: None,
            },
        ))
    }

    #[test]
    fn codex_bridge_and_native_entry_yield_identical_non_authorizing_intents() -> anyhow::Result<()>
    {
        let (binding, operation) = fixture()?;
        let canonical = canonical_codex_intent_v1(
            binding.clone(),
            &operation,
            ExecutionClass::ReadOnlyInspection,
        )?;
        let native = propose_native_shadow_execution_v1(canonical)?;
        let codex =
            propose_shadow_execution_v1(binding, &operation, ExecutionClass::ReadOnlyInspection)?;
        assert_eq!(native, codex);
        Ok(())
    }

    #[test]
    fn codex_bridge_does_not_bypass_native_currentness_or_final_use_rejection() -> anyhow::Result<()>
    {
        let (mut binding, operation) = fixture()?;
        binding.currentness = Currentness::Unknown;
        assert!(
            propose_shadow_execution_v1(
                binding.clone(),
                &operation,
                ExecutionClass::ReadOnlyInspection,
            )
            .is_err()
        );
        binding.currentness = Currentness::Current;
        binding.final_use = FinalUse::Verified {
            grant_digest: Digest32::of_bytes(b"claim").to_string(),
            verifier_receipt_digest: Digest32::of_bytes(b"claim-verifier").to_string(),
        };
        assert!(
            propose_shadow_execution_v1(binding, &operation, ExecutionClass::ReadOnlyInspection)
                .is_err()
        );
        Ok(())
    }

    #[test]
    fn codex_bridge_rejects_payload_drift_before_any_native_proposal() -> anyhow::Result<()> {
        let (binding, mut operation) = fixture()?;
        operation.lease_payload_digest = Digest32::of_bytes(b"other-payload");
        assert!(
            propose_shadow_execution_v1(binding, &operation, ExecutionClass::ReadOnlyInspection)
                .is_err()
        );
        Ok(())
    }
}

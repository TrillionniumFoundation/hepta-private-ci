use crate::AuthorityPosture;
use crate::Generation;
use pretty_assertions::assert_eq;

use super::*;

fn id(raw: &str) -> StableId {
    StableId::new(raw).expect("bounded stable id")
}

fn digest(raw: &str) -> Digest32 {
    Digest32::of_bytes(raw.as_bytes())
}

fn intent() -> RuntimeToolIntentV1 {
    let generation = Generation::new(/*value*/ 7).expect("generation");
    let organ = id("organ:native");
    RuntimeToolIntentV1 {
        cell: CellExecutionIntentV1 {
            operation_id: id("operation:7"),
            cell_id: id("cell:7"),
            organ_id: organ.clone(),
            generation,
            kind: ExecutionIntentKindV1::RuntimeTool,
            codex_binding: None,
            input_digest: digest("input"),
            final_payload: FinalPayloadDigestV1 {
                scope_id: organ,
                generation,
                payload_kind: id("tool.arguments"),
                digest: digest("arguments"),
            },
            deadline_ms: 1000,
        },
        tool_id: id("runtime.read"),
        arguments_digest: digest("arguments"),
        idempotency_key: id("operation:7"),
        host_scope: id("host:local"),
    }
}

fn successful_receipt(intent: &RuntimeToolIntentV1) -> RuntimeReceiptV2 {
    let outcome = ToolOutcomeV1 {
        terminal_observed: true,
        exit_code: Some(0),
        stdout_digest: Some(digest("readback")),
        stderr_digest: None,
        retryable: false,
    };
    RuntimeReceiptV2 {
        execution: ExecutionReceiptV1 {
            operation_id: intent.cell.operation_id.clone(),
            intent_digest: intent.cell.intent_digest(),
            generation: intent.cell.generation,
            final_payload_digest: intent.cell.final_payload.clone(),
            outcome_digest: Some(outcome.outcome_digest()),
            status: ExecutionStatusV1::Completed,
            recovery: RecoveryDispositionV1::None,
            authority: AuthorityPosture::DENY_ALL,
        },
        runtime_intent_digest: intent.intent_digest_v2(),
        tool_outcome: outcome,
    }
}

#[test]
fn pure_native_contract_binds_all_effect_identities() {
    let baseline = intent();
    let receipt = successful_receipt(&baseline);
    assert_eq!(receipt.validate_against_v2(&baseline), Ok(()));

    let mut changed = baseline.clone();
    changed.host_scope = id("host:other");
    assert_eq!(
        receipt.validate_against_v2(&changed),
        Err(ExecutionContractErrorV2::ReceiptBindingMismatch),
    );
    changed = baseline.clone();
    changed.idempotency_key = id("operation:other");
    assert_eq!(
        receipt.validate_against_v2(&changed),
        Err(ExecutionContractErrorV2::ReceiptBindingMismatch),
    );
    changed = baseline.clone();
    changed.tool_id = id("runtime.write");
    assert_eq!(
        receipt.validate_against_v2(&changed),
        Err(ExecutionContractErrorV2::ReceiptBindingMismatch),
    );
    changed = baseline;
    changed.cell.generation = Generation::new(/*value*/ 8).expect("next generation");
    changed.cell.final_payload.generation = changed.cell.generation;
    assert_eq!(
        receipt.validate_against_v2(&changed),
        Err(ExecutionContractErrorV2::ReceiptBindingMismatch),
    );
}

#[test]
fn pure_native_contract_denies_payload_drift_and_unsafe_retry() {
    let original = intent();
    let mut changed = original.clone();
    changed.arguments_digest = digest("substituted");
    assert_eq!(
        changed.validate_v2(),
        Err(ExecutionContractErrorV2::ToolPayloadMismatch),
    );

    let mut receipt = successful_receipt(&original);
    receipt.execution.status = ExecutionStatusV1::Indeterminate;
    receipt.execution.recovery = RecoveryDispositionV1::RetryBeforeAdmission;
    assert_eq!(
        receipt.validate_against_v2(&original),
        Err(ExecutionContractErrorV2::StatusRecoveryMismatch),
    );
    receipt.execution.recovery = RecoveryDispositionV1::ReconcileSameOperation;
    receipt.tool_outcome.terminal_observed = false;
    receipt.tool_outcome.exit_code = None;
    receipt.tool_outcome.stdout_digest = None;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(receipt.validate_against_v2(&original), Ok(()));
}

#[test]
fn pure_cell_intent_requires_explicit_backend_binding() {
    let mut value = intent();
    value.cell.kind = ExecutionIntentKindV1::CodexTurn;
    assert_eq!(
        value.cell.validate_v2(),
        Err(ExecutionContractErrorV2::MissingCodexBinding),
    );
}

#[test]
fn pure_codex_binding_rejects_unbounded_and_control_character_versions() {
    let mut cell = intent().cell;
    cell.kind = ExecutionIntentKindV1::CodexTurn;
    cell.codex_binding = Some(CodexTurnBindingV1 {
        source_admission_digest: digest("source-admission"),
        session_id: id("session:1"),
        thread_id: id("thread:1"),
        client_user_message_id: id("message:1"),
        user_input_digest: digest("user-input"),
        protocol_id: id("codex.app-server.v2"),
        app_server_version: "v2".to_owned(),
        codex_home_digest: digest("codex-home"),
        connection_id: 1,
    });

    assert_eq!(cell.validate_v2(), Ok(()));
    let binding = cell.codex_binding.as_mut().expect("Codex binding");
    binding.app_server_version = "v".repeat(/*n*/ 128);
    assert_eq!(
        cell.validate_v2(),
        Ok(()),
        "the existing 128-byte bound is inclusive"
    );

    cell.codex_binding
        .as_mut()
        .expect("Codex binding")
        .app_server_version = "v".repeat(/*n*/ 129);
    assert_eq!(
        cell.validate_v2(),
        Err(ExecutionContractErrorV2::InvalidText("app server version")),
    );

    cell.codex_binding
        .as_mut()
        .expect("Codex binding")
        .app_server_version = "v2\nforged-header".to_owned();
    assert_eq!(
        cell.validate_v2(),
        Err(ExecutionContractErrorV2::InvalidText("app server version")),
    );

    cell.codex_binding
        .as_mut()
        .expect("Codex binding")
        .app_server_version
        .clear();
    assert_eq!(
        cell.validate_v2(),
        Err(ExecutionContractErrorV2::EmptyText("app server version")),
    );

    // Matching the old adapter also means rejecting an unsupported v1
    // dispatch protocol instead of accepting any well-formed StableId.
    let binding = cell.codex_binding.as_mut().expect("Codex binding");
    binding.app_server_version = "v2".to_owned();
    binding.protocol_id = id("unregistered.protocol");
    assert_eq!(
        cell.validate_v2(),
        Err(ExecutionContractErrorV2::UnsupportedProtocol),
    );
}

#[test]
fn pre_admission_rejection_cannot_claim_observed_native_output() {
    let value = intent();
    let outcome = ToolOutcomeV1 {
        terminal_observed: false,
        exit_code: None,
        stdout_digest: None,
        stderr_digest: None,
        retryable: true,
    };
    let mut receipt = RuntimeReceiptV2 {
        execution: ExecutionReceiptV1 {
            operation_id: value.cell.operation_id.clone(),
            intent_digest: value.cell.intent_digest(),
            generation: value.cell.generation,
            final_payload_digest: value.cell.final_payload.clone(),
            outcome_digest: Some(outcome.outcome_digest()),
            status: ExecutionStatusV1::Rejected,
            recovery: RecoveryDispositionV1::RetryBeforeAdmission,
            authority: AuthorityPosture::DENY_ALL,
        },
        runtime_intent_digest: value.intent_digest_v2(),
        tool_outcome: outcome,
    };
    // A refusal before dispatch has no native output, and remains retry-safe.
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));

    // Partial native output contradicts pre-admission rejection even without
    // a process exit. Bind each forged output to its matching digest so the
    // security gate, not the digest-integrity gate, rejects it.
    for (stdout, stderr) in [
        (Some(digest("stdout")), None),
        (None, Some(digest("stderr"))),
        (Some(digest("stdout")), Some(digest("stderr"))),
    ] {
        receipt.tool_outcome.retryable = true;
        receipt.tool_outcome.stdout_digest = stdout;
        receipt.tool_outcome.stderr_digest = stderr;
        receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
        assert_eq!(
            receipt.validate_against_v2(&value),
            Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
        );

        // The same partial bytes may be genuine indeterminate evidence: they
        // require same-operation reconciliation, never a new retry admission.
        receipt.execution.status = ExecutionStatusV1::Indeterminate;
        receipt.execution.recovery = RecoveryDispositionV1::ReconcileSameOperation;
        receipt.tool_outcome.retryable = false;
        receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
        assert_eq!(receipt.validate_against_v2(&value), Ok(()));
        receipt.execution.status = ExecutionStatusV1::Rejected;
        receipt.execution.recovery = RecoveryDispositionV1::RetryBeforeAdmission;
    }
}

#[test]
fn nonzero_process_exit_cannot_be_a_successful_runtime_receipt() {
    let value = intent();
    let outcome = ToolOutcomeV1 {
        terminal_observed: true,
        exit_code: Some(0),
        stdout_digest: Some(digest("stdout")),
        stderr_digest: None,
        retryable: false,
    };
    let mut receipt = RuntimeReceiptV2 {
        execution: ExecutionReceiptV1 {
            operation_id: value.cell.operation_id.clone(),
            intent_digest: value.cell.intent_digest(),
            generation: value.cell.generation,
            final_payload_digest: value.cell.final_payload.clone(),
            outcome_digest: Some(outcome.outcome_digest()),
            status: ExecutionStatusV1::Completed,
            recovery: RecoveryDispositionV1::None,
            authority: AuthorityPosture::DENY_ALL,
        },
        runtime_intent_digest: value.intent_digest_v2(),
        tool_outcome: outcome,
    };
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));

    receipt.tool_outcome.exit_code = Some(17);
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );

    // Non-process tools may have a terminal observation without an exit code.
    receipt.tool_outcome.exit_code = None;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));
}

#[test]
fn failed_receipt_never_retries_as_unadmitted() {
    let value = intent();
    let mut receipt = ExecutionReceiptV1 {
        operation_id: value.cell.operation_id.clone(),
        intent_digest: value.cell.intent_digest(),
        generation: value.cell.generation,
        final_payload_digest: value.cell.final_payload.clone(),
        outcome_digest: Some(digest("failed outcome")),
        status: ExecutionStatusV1::Failed,
        recovery: RecoveryDispositionV1::RetryBeforeAdmission,
        authority: AuthorityPosture::DENY_ALL,
    };
    assert_eq!(
        receipt.validate_against_v2(&value.cell),
        Err(ExecutionContractErrorV2::StatusRecoveryMismatch)
    );
    receipt.recovery = RecoveryDispositionV1::ReconcileSameOperation;
    assert_eq!(receipt.validate_against_v2(&value.cell), Ok(()));
}

#[test]
fn native_tool_exit_and_status_must_be_consistent() {
    let value = intent();
    let outcome = ToolOutcomeV1 {
        terminal_observed: true,
        exit_code: Some(0),
        stdout_digest: Some(digest("stdout")),
        stderr_digest: None,
        retryable: false,
    };
    let mut receipt = RuntimeReceiptV2 {
        execution: ExecutionReceiptV1 {
            operation_id: value.cell.operation_id.clone(),
            intent_digest: value.cell.intent_digest(),
            generation: value.cell.generation,
            final_payload_digest: value.cell.final_payload.clone(),
            outcome_digest: Some(outcome.outcome_digest()),
            status: ExecutionStatusV1::Completed,
            recovery: RecoveryDispositionV1::None,
            authority: AuthorityPosture::DENY_ALL,
        },
        runtime_intent_digest: value.intent_digest_v2(),
        tool_outcome: outcome,
    };
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));

    // A successful native tool is not an unadmitted rejection.
    receipt.execution.status = ExecutionStatusV1::Rejected;
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );

    // A completed effect is not independently marked retryable.
    receipt.execution.status = ExecutionStatusV1::Completed;
    receipt.tool_outcome.retryable = true;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );

    // Even a digest-matching exit code is invalid without terminal observation.
    receipt.tool_outcome.retryable = false;
    receipt.tool_outcome.terminal_observed = false;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.tool_outcome.validate_v2(),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );

    // A genuine pre-admission rejection has no observed native tool exit.
    receipt.tool_outcome.exit_code = None;
    receipt.tool_outcome.stdout_digest = None;
    receipt.tool_outcome.retryable = true;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    receipt.execution.status = ExecutionStatusV1::Rejected;
    receipt.execution.recovery = RecoveryDispositionV1::RetryBeforeAdmission;
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));
}

#[test]
fn native_retry_hint_requires_exact_preadmission_recovery() {
    let value = intent();
    let outcome = ToolOutcomeV1 {
        terminal_observed: false,
        exit_code: None,
        stdout_digest: None,
        stderr_digest: None,
        retryable: true,
    };
    let mut receipt = RuntimeReceiptV2 {
        execution: ExecutionReceiptV1 {
            operation_id: value.cell.operation_id.clone(),
            intent_digest: value.cell.intent_digest(),
            generation: value.cell.generation,
            final_payload_digest: value.cell.final_payload.clone(),
            outcome_digest: Some(outcome.outcome_digest()),
            status: ExecutionStatusV1::Rejected,
            recovery: RecoveryDispositionV1::RetryBeforeAdmission,
            authority: AuthorityPosture::DENY_ALL,
        },
        runtime_intent_digest: value.intent_digest_v2(),
        tool_outcome: outcome,
    };
    // Only this exact pre-admission state is eligible for a new attempt.
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));

    // A valid, digested backend hint cannot override reconciliation, a
    // quarantine or a rejected operation's explicit no-retry posture.
    for (status, recovery) in [
        (
            ExecutionStatusV1::Indeterminate,
            RecoveryDispositionV1::ReconcileSameOperation,
        ),
        (
            ExecutionStatusV1::Indeterminate,
            RecoveryDispositionV1::Quarantine,
        ),
        (ExecutionStatusV1::Rejected, RecoveryDispositionV1::None),
        (
            ExecutionStatusV1::Rejected,
            RecoveryDispositionV1::Quarantine,
        ),
    ] {
        receipt.execution.status = status;
        receipt.execution.recovery = recovery;
        assert_eq!(
            receipt.validate_against_v2(&value),
            Err(ExecutionContractErrorV2::StatusOutcomeMismatch),
            "status={status:?} recovery={recovery:?}"
        );
    }

    // Likewise, the recovery instruction cannot authorize a retry if the
    // backend explicitly marks that same pre-admission result non-retryable.
    receipt.execution.status = ExecutionStatusV1::Rejected;
    receipt.execution.recovery = RecoveryDispositionV1::RetryBeforeAdmission;
    receipt.tool_outcome.retryable = false;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );

    // Admitted failures may be reconciled, but not repeated as fresh effects.
    receipt.execution.status = ExecutionStatusV1::Failed;
    receipt.execution.recovery = RecoveryDispositionV1::ReconcileSameOperation;
    receipt.tool_outcome.terminal_observed = true;
    receipt.tool_outcome.exit_code = Some(9);
    receipt.tool_outcome.stderr_digest = Some(digest("native error"));
    receipt.tool_outcome.retryable = true;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch)
    );

    receipt.tool_outcome.retryable = false;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));
    receipt.execution.status = ExecutionStatusV1::Indeterminate;
    receipt.execution.recovery = RecoveryDispositionV1::ReconcileSameOperation;
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));
}

#[test]
fn silent_native_process_exit_is_valid_terminal_evidence() {
    let value = intent();
    let mut receipt = successful_receipt(&value);
    // Empty stdout/stderr are normal for successful native commands.
    receipt.tool_outcome.stdout_digest = None;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(receipt.tool_outcome.validate_v2(), Ok(()));
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));

    // Silent nonzero exits are terminal failures, never Completed successes.
    receipt.tool_outcome.exit_code = Some(21);
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch),
    );
    receipt.execution.status = ExecutionStatusV1::Failed;
    receipt.execution.recovery = RecoveryDispositionV1::ReconcileSameOperation;
    assert_eq!(receipt.validate_against_v2(&value), Ok(()));

    // No output AND no exit observation cannot be promoted into terminality.
    receipt.tool_outcome.exit_code = None;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.tool_outcome.validate_v2(),
        Err(ExecutionContractErrorV2::MissingTerminalOutcome),
    );
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::MissingTerminalOutcome),
    );

    // An exit code cannot claim terminality if no terminal observation exists.
    receipt.tool_outcome.exit_code = Some(0);
    receipt.tool_outcome.terminal_observed = false;
    receipt.execution.outcome_digest = Some(receipt.tool_outcome.outcome_digest());
    assert_eq!(
        receipt.validate_against_v2(&value),
        Err(ExecutionContractErrorV2::StatusOutcomeMismatch),
    );
}

fn codex_intent() -> CellExecutionIntentV1 {
    let mut value = intent().cell;
    value.kind = ExecutionIntentKindV1::CodexTurn;
    value.codex_binding = Some(CodexTurnBindingV1 {
        source_admission_digest: digest("admission"),
        session_id: id("session:7"),
        thread_id: id("thread:7"),
        client_user_message_id: id("message:7"),
        user_input_digest: digest("user input"),
        protocol_id: id(CODEX_APP_SERVER_V2_PROTOCOL_ID_V1),
        app_server_version: "1.0.0".to_string(),
        codex_home_digest: digest("codex home"),
        connection_id: 7,
    });
    value
}

#[test]
fn pure_codex_intent_digest_binds_protocol_version_and_connection() {
    let original = codex_intent();
    let original_digest = original.intent_digest();

    let mut changed = original.clone();
    changed.codex_binding.as_mut().expect("binding").protocol_id = id("codex.app-server.v3");
    assert_ne!(changed.intent_digest(), original_digest);

    let mut changed = original.clone();
    changed
        .codex_binding
        .as_mut()
        .expect("binding")
        .app_server_version = "1.0.1".to_string();
    assert_ne!(changed.intent_digest(), original_digest);

    let mut changed = original;
    changed
        .codex_binding
        .as_mut()
        .expect("binding")
        .connection_id += 1;
    assert_ne!(changed.intent_digest(), original_digest);
}

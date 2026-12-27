#![cfg(test)]

use super::*;
use codex_hepta_agentd::AgentRunSnapshot;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus;
use codex_hepta_infer_core::durable_control::native::NativeDispatch;
use codex_hepta_infer_core::durable_control::native::NativeOwnerAuthority;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeRunOutput;
use codex_hepta_infer_core::durable_control::native::NativeRunStatus;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Mutex;

pub(super) fn prepared_owner() -> NativeTerminalOwnerBinding {
    NativeTerminalOwnerBinding {
        owner: NativeOwnerBinding {
            run_id: "run.1".to_string(),
            generation: 4,
            expected_revision: 2,
            request_digest: "c".repeat(/*n*/ 64),
            context_digest: "7".repeat(/*n*/ 64),
            compilation_receipt_digest: "8".repeat(/*n*/ 64),
        },
        owner_revision: 2,
        authority_epoch: 7,
        fence_digest: "9".repeat(/*n*/ 64),
        deadline_ms: 30_000,
        effect_entered: false,
    }
}

pub(super) fn fixture(entered: bool) -> (tempfile::TempDir, PathBuf, DurableInferenceControl) {
    let directory = tempfile::tempdir().unwrap();
    let path = directory
        .path()
        .canonicalize()
        .unwrap()
        .join("native.journal");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(
            NativeRequest {
                request_id: "r1".to_string(),
                principal_id: "agent-1".to_string(),
                worker_generation: 4,
                model: "actual-model".to_string(),
                payload_digest: "a".repeat(/*n*/ 64),
            },
            /*maximum_in_flight*/ 1,
        )
        .unwrap();
    let prepared = prepared_owner();
    control
        .bind_native_owner("r1", prepared.owner.clone())
        .unwrap();
    control
        .bind_native_terminal_owner("r1", prepared.clone())
        .unwrap();
    control.dispatch_native("r1", dispatch()).unwrap();
    if entered {
        let mut owner = prepared;
        owner.effect_entered = true;
        owner.owner_revision = 3;
        control.bind_native_terminal_owner("r1", owner).unwrap();
        control.native_started("r1", "turn-1".to_string()).unwrap();
    }
    (directory, path, control)
}

pub(super) fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "thread-1".to_string(),
        model_provider: "provider".to_string(),
        context_digest: "b".repeat(/*n*/ 64),
        owner_context_digest: Some("c".repeat(/*n*/ 64)),
        codex_payload_digest: Some("e".repeat(/*n*/ 64)),
        codex_request_digest: Some("c".repeat(/*n*/ 64)),
        app_server_version: Some("1.2.3".to_string()),
        protocol_id: Some("codex.app-server.v2".to_string()),
        codex_source_admission_digest: Some("a".repeat(/*n*/ 64)),
        codex_home_digest: Some("1".repeat(/*n*/ 64)),
        codex_connection_id: Some(7),
        codex_session_id: Some("session-1".to_string()),
        codex_deadline_ms: Some(10_000),
        codex_authority_epoch: Some(9),
        codex_revocation_revision: Some(3),
        codex_revocation_head_sha256: Some("3".repeat(/*n*/ 64)),
        codex_authority_witness_sha256: Some("2".repeat(/*n*/ 64)),
    }
}

pub(super) fn output(status: NativeRunStatus) -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "thread-1".to_string(),
        turn_id: "turn-1".to_string(),
        model: "actual-model".to_string(),
        model_provider: "provider".to_string(),
        status,
        boundary_status: match status {
            NativeRunStatus::Completed => NativeBoundaryStatus::Succeeded,
            NativeRunStatus::Failed => NativeBoundaryStatus::Failed,
            NativeRunStatus::Interrupted => NativeBoundaryStatus::Interrupted,
            NativeRunStatus::Indeterminate => NativeBoundaryStatus::Indeterminate,
        },
        output: "provider text".to_string(),
        observed_output_tokens: (status != NativeRunStatus::Indeterminate).then_some(7),
        terminal_observed: status != NativeRunStatus::Indeterminate,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        stop_reason: None,
        codex_terminal_correlation_digest: (status != NativeRunStatus::Indeterminate)
            .then(|| "d".repeat(/*n*/ 64)),
    }
}

pub(super) fn receipt(revision: u64, phase: AgentRunPhase, observed: bool) -> AgentRunReceipt {
    let owner = prepared_owner();
    let cancelling = phase == AgentRunPhase::Cancelling;
    AgentRunReceipt {
        run_id: owner.owner.run_id,
        revision,
        phase,
        context_digest: Some(owner.owner.context_digest),
        compilation_receipt_digest: Some(owner.owner.compilation_receipt_digest),
        authority_epoch: owner.authority_epoch,
        generation: owner.owner.generation,
        fence_digest: owner.fence_digest,
        deadline_ms: owner.deadline_ms,
        cancel_reason: cancelling.then(|| "operator cancel".to_string()),
        cancel_ack_deadline_ms: cancelling.then_some(20_000),
        terminal_observed: observed,
        idempotent: true,
    }
}

pub(super) fn history(
    expected: u64,
    phase: AgentRunPhase,
    observed: bool,
    state: bool,
) -> CodexRunRevisionReceipt {
    let owner = prepared_owner();
    CodexRunRevisionReceipt {
        binding: super::super::super::pre_effect::wire_binding(&owner.owner),
        expected_revision: expected,
        owner: AgentRunSnapshot {
            run_id: owner.owner.run_id,
            request_digest: "1".repeat(/*n*/ 64),
            objective_digest: "2".repeat(/*n*/ 64),
            body_digest: "3".repeat(/*n*/ 64),
            artifact_set_digest: "4".repeat(/*n*/ 64),
            authority_epoch: owner.authority_epoch,
            generation: owner.owner.generation,
            fence_digest: owner.fence_digest,
            deadline_ms: owner.deadline_ms,
        },
        incarnation: 1,
        receipt: receipt(expected + 1, phase, observed),
        winner: if state {
            CodexRunRevisionWinner::State
        } else {
            CodexRunRevisionWinner::Observation {
                phase,
                terminal_observed: observed,
            }
        },
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct Sent(pub(super) u64, pub(super) AgentRunPhase, pub(super) bool);

pub(super) struct FakeOwner {
    state: Mutex<FakeState>,
}
struct FakeState {
    head: AgentRunReceipt,
    history: BTreeMap<u64, CodexRunRevisionReceipt>,
    notices: Vec<Sent>,
    effect: Option<CodexEffectReceipt>,
    effect_reads: usize,
    fail_observe: bool,
    lose_reply: bool,
}

impl FakeOwner {
    pub(super) fn new() -> Self {
        Self {
            state: Mutex::new(FakeState {
                head: receipt(
                    /*revision*/ 3,
                    AgentRunPhase::Dispatched,
                    /*observed*/ false,
                ),
                history: BTreeMap::new(),
                notices: Vec::new(),
                effect: Some(CodexEffectReceipt {
                    binding: super::super::super::pre_effect::wire_binding(&prepared_owner().owner),
                    decision: CodexEffectDecision::Entered,
                    reason: None,
                    owner_revision: 3,
                    idempotent: true,
                }),
                effect_reads: 0,
                fail_observe: false,
                lose_reply: false,
            }),
        }
    }
    pub(super) fn fail_observe(&self, value: bool) {
        self.state.lock().unwrap().fail_observe = value;
    }
    pub(super) fn lose_reply(&self) {
        self.state.lock().unwrap().lose_reply = true;
    }
    pub(super) fn remove_effect(&self) {
        self.state.lock().unwrap().effect = None;
    }
    pub(super) fn head(&self, value: AgentRunReceipt) {
        self.state.lock().unwrap().head = value;
    }
    pub(super) fn insert(&self, value: CodexRunRevisionReceipt) {
        let mut state = self.state.lock().unwrap();
        state.head = value.receipt.clone();
        state.history.insert(value.expected_revision, value);
    }
    pub(super) fn notices(&self) -> Vec<Sent> {
        self.state.lock().unwrap().notices.clone()
    }
    pub(super) fn effect_reads(&self) -> usize {
        self.state.lock().unwrap().effect_reads
    }
}

impl TerminalOwnerPort for FakeOwner {
    async fn status<'a>(&'a self, run_id: &'a str) -> Result<Option<AgentRunReceipt>> {
        assert_eq!(run_id, "run.1");
        Ok(Some(self.state.lock().unwrap().head.clone()))
    }
    async fn effect_status(
        &self,
        binding: CodexEffectBinding,
    ) -> Result<Option<CodexEffectReceipt>> {
        assert_eq!(
            binding,
            super::super::super::pre_effect::wire_binding(&prepared_owner().owner)
        );
        let mut state = self.state.lock().unwrap();
        state.effect_reads += 1;
        Ok(state.effect.clone())
    }
    async fn revision_status(
        &self,
        binding: CodexEffectBinding,
        expected: u64,
    ) -> Result<Option<CodexRunRevisionReceipt>> {
        assert_eq!(
            binding,
            super::super::super::pre_effect::wire_binding(&prepared_owner().owner)
        );
        Ok(self.state.lock().unwrap().history.get(&expected).cloned())
    }
    async fn observe<'a>(
        &'a self,
        run_id: &'a str,
        expected: u64,
        phase: AgentRunPhase,
        observed: bool,
    ) -> Result<AgentRunReceipt> {
        assert_eq!(run_id, "run.1");
        let mut state = self.state.lock().unwrap();
        state.notices.push(Sent(expected, phase, observed));
        if state.fail_observe {
            return Err("fixture delivery failed before commit".into());
        }
        if let Some(saved) = state.history.get(&expected) {
            if saved.winner
                == (CodexRunRevisionWinner::Observation {
                    phase,
                    terminal_observed: observed,
                })
            {
                return Ok(saved.receipt.clone());
            }
            return Err("fixture exact revision already has another winner".into());
        }
        if state.head.revision != expected {
            return Err("fixture stale revision".into());
        }
        let saved = history(expected, phase, observed, /*state*/ false);
        state.head = saved.receipt.clone();
        state.history.insert(expected, saved.clone());
        if state.lose_reply {
            state.lose_reply = false;
            return Err("fixture committed reply lost".into());
        }
        let mut reply = saved.receipt;
        reply.idempotent = false;
        Ok(reply)
    }
}

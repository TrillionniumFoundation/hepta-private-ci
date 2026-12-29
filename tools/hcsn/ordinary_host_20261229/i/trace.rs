/// This process's *live* observation. Neither an attestation nor a retry permit.
/// Historical lookup, lost replies and local failures cannot upgrade this state.
#[derive(Debug, Clone, Copy, Eq, PartialEq)]
pub enum NativeAppendStageV1 {
    NoFreshAppendReply,
    LiveObserverPending,
    LiveObserverRefused,
    AcknowledgedAfterChecks,
    AcknowledgedPostcheckFailed,
    CommittedWitnessUnconfirmed,
    OtherRecoveredAcknowledgement,
}

/// An in-process join key, available only after an ordinary Append reply.
/// Never serialize this as a proof. A Terminal watermark can describe a
/// negative result and does not establish task correctness or current use.
pub struct NativeObserverAttributionV1 {
    pub attempt_id: String,
    pub run_id: codex_hepta_types::StableId,
    pub decision_record_id: codex_hepta_types::StableId,
    pub decision_event_digest: Digest32,
    pub output_digest: Digest32,
    pub ledger_binding_digest: Digest32,
    pub outcome_record_id: codex_hepta_types::StableId,
    pub outcome_support_digest: Digest32,
    pub outcome_payload_digest: Digest32,
    pub relation_payload_digest: Digest32,
    pub observer_principal: codex_hepta_types::StableId,
    pub unit_profile_digest: Digest32,
    pub terminality: codex_hepta_agentd::NativeObserverTerminalityV1,
}

pub struct NativeAppendTraceV1 {
    stage: NativeAppendStageV1,
    observation: Option<Box<NativeObserverAttributionV1>>,
}

impl NativeAppendTraceV1 {
    pub(super) fn unavailable() -> Self {
        Self { stage: NativeAppendStageV1::NoFreshAppendReply, observation: None }
    }

    pub fn stage(&self) -> NativeAppendStageV1 {
        self.stage
    }

    pub fn observation(&self) -> Option<&NativeObserverAttributionV1> {
        self.observation.as_deref()
    }
}

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
enum CommitPath {
    Normal,
    PostcheckFailed,
    Recovered,
}

fn append_stage(path: CommitPath, witnessed: bool) -> NativeAppendStageV1 {
    use NativeAppendStageV1 as Stage;
    if !witnessed {
        return Stage::CommittedWitnessUnconfirmed;
    }
    match path {
        CommitPath::Normal => Stage::AcknowledgedAfterChecks,
        CommitPath::PostcheckFailed => Stage::AcknowledgedPostcheckFailed,
        CommitPath::Recovered => Stage::OtherRecoveredAcknowledgement,
    }
}

fn after_checks<T>(stage: NativeAppendStageV1, evidence: T) -> Option<T> {
    (stage == NativeAppendStageV1::AcknowledgedAfterChecks).then_some(evidence)
}

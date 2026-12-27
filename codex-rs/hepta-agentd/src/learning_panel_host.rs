//! Opt-in terminal panel driver. Only the provisioning host receives these
//! six local endpoints. It must give each to the authenticated owner set in
//! the binding. The independent C observer goes through confirm_panel_use.
use std::time::Duration;

use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningIterationOwnersV1 as Owners;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1 as Receipt;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_types::Digest32;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::time::Instant;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdLearningActionV1 as Action;
use crate::AgentdLearningErrorV1 as Error;
use crate::AgentdLearningHandleV1;
use crate::AgentdLearningOwnerV1 as Owner;
use crate::AgentdLearningPortsV1;
use crate::AgentdLearningProgressV1 as Progress;
use crate::AgentdTerminalUseV1;
use crate::NativeTerminalCaptureAcknowledgementV1 as Capture;

/// A single reservation or a side-effect-free lookup. Only Start may issue
/// work. Owners must recheck authority, live generation and budget at effect
/// time and independently keep their original result for later ReadBack.
pub struct AgentdLearningStageCallV1 {
    action: Action,
    generation: u64,
    frozen: Box<Snapshot>,
    reply: oneshot::Sender<Receipt>,
}

impl AgentdLearningStageCallV1 {
    pub fn action(&self) -> Action {
        self.action
    }

    pub fn generation(&self) -> u64 {
        self.generation
    }

    pub fn snapshot(&self) -> &Snapshot {
        &self.frozen
    }

    /// A successful handoff is not a durable acknowledgement. A lost reply
    /// never grants another Start. Drop the call on missing evidence.
    pub fn respond(self, receipt: Receipt) -> Result<(), Error> {
        self.reply.send(receipt).map_err(|_| Error::Unavailable)
    }
}

/// Each receiver belongs to one provisioned stage. Dropped callers are
/// discarded before dequeue. A race after delivery requires reconciliation.
pub struct AgentdLearningInboxV1(mpsc::Receiver<AgentdLearningStageCallV1>);

impl AgentdLearningInboxV1 {
    pub async fn receive(&mut self) -> Option<AgentdLearningStageCallV1> {
        while let Some(call) = self.0.recv().await {
            if !call.reply.is_closed() {
                return Some(call);
            }
        }
        None
    }
}

/// Split these receivers at installation. Distinct receivers do not by
/// themselves establish independent principals or independent observations.
pub struct AgentdLearningInboxesV1 {
    pub experience: AgentdLearningInboxV1,
    pub dataset: AgentdLearningInboxV1,
    pub training: AgentdLearningInboxV1,
    pub evaluation: AgentdLearningInboxV1,
    pub proposal: AgentdLearningInboxV1,
    pub selection: AgentdLearningInboxV1,
}

type Sender = mpsc::Sender<AgentdLearningStageCallV1>;

fn endpoint() -> (Sender, AgentdLearningInboxV1) {
    let (tx, rx) = mpsc::channel(1);
    (tx, AgentdLearningInboxV1(rx))
}

// Kept private so callers cannot synthesize a first dispatch by calling the
// ports trait directly. Only the durable lane supplies the reservation.
struct Routes {
    owners: Owners,
    wait: Duration,
    experience: Sender,
    dataset: Sender,
    training: Sender,
    evaluation: Sender,
    proposal: Sender,
    selection: Sender,
    pending_use: Option<(Action, Box<Snapshot>)>,
}

impl Routes {
    async fn forward(
        &mut self,
        stage: Stage,
        action: Action,
        generation: u64,
        frozen: &Snapshot,
    ) -> Option<Receipt> {
        // The journal worker supplies the live admitted generation. The
        // capture check binds both its run generation and the (distinct)
        // control-process spawn generation before any new reservation.
        if frozen.owners != self.owners {
            return None;
        }
        let owner = match stage {
            Stage::Experience => &self.experience,
            Stage::Dataset => &self.dataset,
            Stage::Training => &self.training,
            Stage::Evaluation => &self.evaluation,
            Stage::Proposal => &self.proposal,
            Stage::Selection => &self.selection,
            Stage::NextUse => {
                self.pending_use = Some((action, Box::new(frozen.clone())));
                return None;
            }
        };
        let deadline = Instant::now().checked_add(self.wait)?;
        let (reply, rx) = oneshot::channel();
        // Never queue a second call behind an uncertain one. A later drive
        // can only query the durable reservation if the channel was full.
        owner
            .try_send(AgentdLearningStageCallV1 {
                action,
                generation,
                frozen: Box::new(frozen.clone()),
                reply,
            })
            .ok()?;
        tokio::time::timeout_at(deadline, rx).await.ok()?.ok()
    }
}

impl AgentdLearningPortsV1 for Routes {
    async fn start(&mut self, stage: Stage, generation: u64, frozen: &Snapshot) -> Option<Receipt> {
        self.forward(stage, Action::Start(stage), generation, frozen)
            .await
    }

    async fn read_back(
        &mut self,
        stage: Stage,
        generation: u64,
        frozen: &Snapshot,
    ) -> Option<Receipt> {
        self.forward(stage, Action::ReadBack(stage), generation, frozen)
            .await
    }
}

/// Bound once before starting the existing Agentd worker. No default owner,
/// transport, automated promotion, signing key or external effect is added.
pub struct AgentdPanelLearningHostV1 {
    driver: AgentdLearningHandleV1,
    routes: Routes,
}

impl AgentdPanelLearningHostV1 {
    /// Use the configured terminal and its verifier. The wait bound applies
    /// to each owner reply, not the stage budget or the durable journal.
    pub fn install(
        config: &mut AgentdConfig,
        owners: Owners,
        wait: Duration,
    ) -> Result<(Self, AgentdLearningInboxesV1), AgentdError> {
        if wait.is_zero() || Instant::now().checked_add(wait).is_none() {
            return Err(AgentdError::Invalid(
                "invalid learning reply timeout".into(),
            ));
        }
        let driver = config.install_terminal_learning()?;
        let (experience, exp) = endpoint();
        let (dataset, data) = endpoint();
        let (training, train) = endpoint();
        let (evaluation, eval) = endpoint();
        let (proposal, propose) = endpoint();
        let (selection, select) = endpoint();
        let routes = Routes {
            owners,
            wait,
            experience,
            dataset,
            training,
            evaluation,
            proposal,
            selection,
            pending_use: None,
        };
        let inboxes = AgentdLearningInboxesV1 {
            experience: exp,
            dataset: data,
            training: train,
            evaluation: eval,
            proposal: propose,
            selection: select,
        };
        Ok((Self { driver, routes }, inboxes))
    }

    /// Initialize or recover the one operation. Reject the wrong owner set
    /// before it can consume a reservation. The lane verifies the capture.
    pub async fn bind(&mut self, owner: Owner, capture: Capture) -> Result<(), Error> {
        if owner.snapshot()?.owners != self.routes.owners {
            return Err(Error::Rejected(LearningIterationError::ContextMismatch));
        }
        self.driver.bind(owner, capture).await
    }

    /// Fresh strict table with the same endpoint-owner check as bind.
    /// A deferred operation consumes no route and retains its original scope.
    pub async fn try_bind_terminal_v1(
        &mut self,
        owner: Owner,
        capture: Capture,
        profile: codex_hepta_bellman_operator::TerminalCellProfileV1,
    ) -> Result<crate::AgentdTerminalBindV1, Error> {
        if owner.snapshot()?.owners != self.routes.owners {
            return Err(Error::Rejected(LearningIterationError::ContextMismatch));
        }
        self.driver
            .try_bind_terminal_v1(owner, capture, profile)
            .await
    }

    /// The existing successor check requires identical owners, the selected
    /// bytes and the actual preceding task receipt.
    pub async fn continue_after_use(
        &mut self,
        parent: Digest32,
        owner: Owner,
        capture: Capture,
    ) -> Result<(), Error> {
        self.driver
            .continue_after_use(parent, owner, capture)
            .await?;
        self.routes.pending_use = None;
        Ok(())
    }

    pub async fn drive(&mut self) -> Result<Progress, Error> {
        self.routes.pending_use = None;
        self.driver.drive(&mut self.routes).await
    }

    /// Consume the initial C notification at most once. Subsequent reads,
    /// including after a lost reply, authorize inspection only.
    pub fn take_pending_use(&mut self) -> Option<(Action, &Snapshot)> {
        let (action, frozen) = self.routes.pending_use.as_mut()?;
        let current = std::mem::replace(action, Action::ReadBack(Stage::NextUse));
        Some((current, frozen))
    }

    /// Require a witnessed C use. No raw receipt channel exists for NextUse.
    pub async fn confirm_panel_use(
        &mut self,
        pending: &AgentdTerminalUseV1<'_>,
        capture: &Capture,
        checkpoint: &[u8],
        cutover: Option<&[u8]>,
        receipt: Receipt,
    ) -> Result<(), Error> {
        let (_, frozen) = self.routes.pending_use.as_ref().ok_or(Error::Unreserved)?;
        if receipt.operation_id != frozen.request.operation_id
            || receipt.predecessor != frozen.head_digest
        {
            return Err(Error::Rejected(LearningIterationError::ContextMismatch));
        }
        self.driver
            .confirm_panel_use(pending, capture, checkpoint, cutover, receipt)
            .await?;
        self.routes.pending_use = None;
        Ok(())
    }
}

//! Optional, one-active-operation learning lane in the ordinary Agentd task host.
//! The host retains the only handle. Stage work runs outside the daemon's
//! journal worker. Neither the control socket nor a model can supply receipts.
use std::future::Future;
use std::sync::Arc;
use std::time::SystemTime;

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_learning_artifacts::LearningIterationError;
use codex_hepta_learning_artifacts::LearningIterationReceiptV1 as Receipt;
use codex_hepta_learning_artifacts::LearningIterationSnapshotV1 as Snapshot;
use codex_hepta_learning_artifacts::LearningIterationStageV1 as Stage;
use codex_hepta_learning_ledger::LedgerSnapshot;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdLearningActionV1 as Action;
use crate::AgentdLearningErrorV1 as Error;
use crate::AgentdLearningOwnerV1 as Owner;
use crate::AgentdState;
use crate::NativeTerminalCaptureAcknowledgementV1 as Capture;
use crate::SharedTerminalRuntimeHandleV1;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use codex_hepta_types::Digest32;

#[path = "learning_source.rs"]
mod source;
#[path = "learning_support.rs"]
mod support;
pub(crate) use source::history as confirm_terminal_history;
pub use support::AgentdTerminalBindV1;
pub use support::AgentdTerminalShortfallV1;

/// Trusted host adapters route to the designated owner. Verify source-task
/// authority, current generation at effect time, scope and evidence before
/// returning a receipt. Owner names alone cannot establish independence.
/// Return None on silence/uncertainty. A read-back must have no side effects.
pub trait AgentdLearningPortsV1 {
    fn start(
        &mut self,
        stage: Stage,
        generation: u64,
        frozen: &Snapshot,
    ) -> impl Future<Output = Option<Receipt>> + Send;

    fn read_back(
        &mut self,
        stage: Stage,
        generation: u64,
        frozen: &Snapshot,
    ) -> impl Future<Output = Option<Receipt>> + Send;
}

#[derive(Debug, Eq, PartialEq)]
pub enum AgentdLearningProgressV1 {
    Pending(Stage),
    Complete(Box<Snapshot>),
}

enum Command {
    Bind(Box<Owner>, Box<Capture>, Option<Box<TerminalCellProfileV1>>),
    Continue(Digest32, Box<Owner>, Box<Capture>),
    Reserve,
    Acknowledge(Box<Receipt>),
}

enum Outcome {
    Reserved(Action, u64, Box<Snapshot>),
    Recorded,
    Terminal(AgentdTerminalBindV1),
}

struct Request {
    command: Command,
    reply: oneshot::Sender<Result<Outcome, Error>>,
}

/// Single consumer. A dropped future may abandon a reservation but cannot
/// create a second first-dispatch right. A dropped channel cannot reset it.
pub struct AgentdLearningHandleV1 {
    tx: mpsc::Sender<Request>,
}

impl AgentdLearningHandleV1 {
    async fn submit(&self, command: Command) -> Result<Outcome, Error> {
        let (reply, response) = oneshot::channel();
        self.tx
            .send(Request { command, reply })
            .await
            .map_err(|_| Error::Unavailable)?;
        response.await.map_err(|_| Error::Unavailable)?
    }

    /// Bind one already provisioned operation after the native task completes.
    /// A lost reply leaves the operation in-doubt. Drive queries the same
    /// worker. A second bind is never allowed to replace an existing owner.
    pub async fn bind(&mut self, owner: Owner, capture: Capture) -> Result<(), Error> {
        match self
            .submit(Command::Bind(Box::new(owner), Box::new(capture), None))
            .await?
        {
            Outcome::Recorded => Ok(()),
            Outcome::Reserved(..) | Outcome::Terminal(_) => Err(Error::InvalidJournal),
        }
    }

    /// Transfer the lane only after an actual next-use receipt. For this
    /// tabular-head profile the next request must bind the prior selected
    /// bytes, observed run and the exact head in its operation identifier.
    pub async fn continue_after_use(
        &mut self,
        parent: Digest32,
        owner: Owner,
        capture: Capture,
    ) -> Result<(), Error> {
        match self
            .submit(Command::Continue(
                parent,
                Box::new(owner),
                Box::new(capture),
            ))
            .await?
        {
            Outcome::Recorded => Ok(()),
            Outcome::Reserved(..) | Outcome::Terminal(_) => Err(Error::InvalidJournal),
        }
    }

    /// Finish an already reserved panel use after comparing the observer's
    /// receipt with the exact selected action, checkpoint and terminal ledger.
    /// The journal owner checks the live operation again when acknowledging.
    pub async fn confirm_panel_use(
        &mut self,
        pending: &crate::AgentdTerminalUseV1<'_>,
        capture: &Capture,
        checkpoint: &[u8],
        cutover: Option<&[u8]>,
        receipt: Receipt,
    ) -> Result<(), Error> {
        pending
            .verify_receipt(capture, checkpoint, cutover, &receipt)
            .await
            .map_err(|_| Error::Rejected(LearningIterationError::ContextMismatch))?;
        match self.submit(Command::Acknowledge(Box::new(receipt))).await? {
            Outcome::Recorded => Ok(()),
            Outcome::Reserved(..) | Outcome::Terminal(_) => Err(Error::InvalidJournal),
        }
    }

    /// Advance this operation until completion or the first missing receipt.
    /// No background retries, no stage call after completion. Cancellation at
    /// any await point leaves the next call governed by the durable witness.
    pub async fn drive(
        &mut self,
        ports: &mut (impl AgentdLearningPortsV1 + Send),
    ) -> Result<AgentdLearningProgressV1, Error> {
        // At most seven new receipts, followed by one completion probe.
        for _ in 0..=7 {
            let Outcome::Reserved(action, generation, snapshot) =
                self.submit(Command::Reserve).await?
            else {
                return Err(Error::InvalidJournal);
            };
            let (stage, reply) = match action {
                Action::Start(stage) => (stage, ports.start(stage, generation, &snapshot).await),
                Action::ReadBack(stage) => {
                    (stage, ports.read_back(stage, generation, &snapshot).await)
                }
                Action::Complete => return Ok(AgentdLearningProgressV1::Complete(snapshot)),
            };
            let Some(receipt) = reply else {
                return Ok(AgentdLearningProgressV1::Pending(stage));
            };
            if receipt.observation.stage() != stage {
                return Err(Error::Rejected(LearningIterationError::WrongStage));
            }
            let Outcome::Recorded = self.submit(Command::Acknowledge(Box::new(receipt))).await?
            else {
                return Err(Error::InvalidJournal);
            };
        }
        Err(Error::InvalidJournal)
    }
}

pub struct AgentdLearningRuntimeV1 {
    terminal: SharedTerminalRuntimeHandleV1,
    verifier: Arc<LearningEvidenceVerifierV1>,
    rx: mpsc::Receiver<Request>,
}

impl AgentdLearningRuntimeV1 {
    /// Pair the daemon task with its sole trusted host driver. The verifier
    /// and terminal handle must originate from the same provisioned owner.
    pub fn channel(
        terminal: SharedTerminalRuntimeHandleV1,
        verifier: Arc<LearningEvidenceVerifierV1>,
    ) -> (Self, AgentdLearningHandleV1) {
        let (tx, rx) = mpsc::channel(1);
        (
            Self {
                terminal,
                verifier,
                rx,
            },
            AgentdLearningHandleV1 { tx },
        )
    }

    pub(crate) async fn run(
        mut self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
    ) -> Result<(), AgentdError> {
        let mut operation = None;
        loop {
            let req = tokio::select! {
                biased;
                _ = cancellation.cancelled() => return Ok(()),
                request = self.rx.recv() => request,
            };
            let Some(Request { command, reply }) = req else {
                // Keep the owner locked until the daemon drains this generation.
                cancellation.cancelled().await;
                return Ok(());
            };
            if reply.is_closed() {
                continue;
            }
            if let Command::Bind(_, capture, _) | Command::Continue(_, _, capture) = &command {
                if matches!(command, Command::Bind(..)) && operation.is_some() {
                    let _ = reply.send(Err(Error::Unavailable));
                    continue;
                }
                let history = tokio::select! {
                    biased;
                    _ = cancellation.cancelled() => return Ok(()),
                    value = source::history(&self.terminal, capture) => value,
                };
                if let Err(error) = history {
                    let _ = reply.send(Err(error));
                    continue;
                }
            }
            let view = if matches!(&command, Command::Bind(_, _, Some(_))) {
                let current = tokio::select! {
                    biased;
                    _ = cancellation.cancelled()=>return Ok(()),
                    result = support::ledger(&self.terminal)=>result,
                };
                match current {
                    Ok(snapshot) => Some(snapshot),
                    Err(error) => {
                        let _ = reply.send(Err(error));
                        continue;
                    }
                }
            } else {
                None
            };
            let live = Arc::clone(&state);
            let trust = Arc::clone(&self.verifier);
            let stop = cancellation.clone();
            operation = tokio::task::spawn_blocking(move || {
                let generation = live.admitted_generation()?;
                let Some(generation) = generation.filter(|_| !stop.is_cancelled()) else {
                    let _ = reply.send(Err(Error::Unavailable));
                    return Ok(operation);
                };
                let result = operate(
                    &mut operation,
                    command,
                    generation,
                    &live,
                    &trust,
                    view.as_deref(),
                );
                // Suppress a grant if the generation changed during fsync.
                if stop.is_cancelled() || live.admitted_generation()? != Some(generation) {
                    let _ = reply.send(Err(Error::Unavailable));
                } else {
                    let _ = reply.send(result);
                }
                Ok::<_, AgentdError>(operation)
            })
            .await
            .map_err(|_| AgentdError::Protocol("learning journal worker failed".to_string()))??;
        }
    }
}

type Operation = (Box<Owner>, Box<Capture>);

pub(super) fn now_seconds() -> Result<u64, Error> {
    Ok(SystemTime::now()
        .duration_since(SystemTime::UNIX_EPOCH)
        .map_err(|_| Error::Unavailable)?
        .as_secs())
}

fn operate(
    operation: &mut Option<Operation>,
    command: Command,
    generation: u64,
    live: &AgentdState,
    trust: &LearningEvidenceVerifierV1,
    view: Option<&LedgerSnapshot>,
) -> Result<Outcome, Error> {
    match command {
        Command::Bind(owner, capture, profile) => {
            source::validate(&owner, &capture, live, trust)?;
            if let Some(profile) = profile {
                let view = view.ok_or(Error::Unavailable)?;
                let shortfalls = support::assess(&owner, &capture, &profile, view)?;
                if !shortfalls.is_empty() {
                    return Ok(Outcome::Terminal(AgentdTerminalBindV1::Deferred {
                        owner,
                        ledger_head: view.head_digest,
                        shortfalls,
                    }));
                }
                *operation = Some((owner, capture));
                return Ok(Outcome::Terminal(AgentdTerminalBindV1::Bound));
            }
            *operation = Some((owner, capture));
            Ok(Outcome::Recorded)
        }
        Command::Continue(parent, owner, capture) => {
            let (previous, _) = operation.as_ref().ok_or(Error::Unreserved)?;
            source::successor(previous, parent, &owner)?;
            source::validate(&owner, &capture, live, trust)?;
            *operation = Some((owner, capture));
            Ok(Outcome::Recorded)
        }
        Command::Reserve => {
            let (owner, capture) = operation.as_mut().ok_or(Error::Unreserved)?;
            if owner.needs_first_dispatch()? {
                source::validate(owner, capture, live, trust)?;
            }
            let action = owner.reserve(now_seconds()?)?;
            let snapshot = owner.snapshot()?;
            if matches!(action, Action::Start(_))
                && now_seconds()? >= snapshot.request.envelope.expiry_unix_seconds
            {
                return Err(Error::Rejected(LearningIterationError::DeadlineExceeded));
            }
            Ok(Outcome::Reserved(
                action,
                generation,
                Box::new(snapshot.clone()),
            ))
        }
        Command::Acknowledge(receipt) => {
            let (owner, capture) = operation.as_mut().ok_or(Error::Unreserved)?;
            source::validate(owner, capture, live, trust)?;
            if !owner.acknowledge(*receipt, now_seconds()?)? {
                return Err(Error::Rejected(LearningIterationError::WrongStage));
            }
            Ok(Outcome::Recorded)
        }
    }
}

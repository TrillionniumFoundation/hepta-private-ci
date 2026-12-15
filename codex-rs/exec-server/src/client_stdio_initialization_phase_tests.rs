//! Opt-in observation for the existing stdio initialize test only.
//!
//! A task-local scope binds once to the actual outgoing channel. It keeps only
//! a weak sender, so observation cannot keep the writer or its channel alive.

use std::cell::RefCell;
use std::ffi::OsStr;
use std::future::Future;
use std::io::Write as _;
use std::sync::Arc;
use std::sync::atomic::AtomicI64;
use std::sync::atomic::AtomicU32;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;

use codex_exec_server_protocol::JSONRPCMessage;
use codex_exec_server_protocol::RequestId;
use tokio::sync::mpsc;

use crate::protocol::INITIALIZE_METHOD;

static NEXT_CONNECTION_ID: AtomicU64 = AtomicU64::new(/*v*/ 1);

tokio::task_local! {
    static ACTIVE: Scope;
}

struct Scope {
    observation: Arc<Observation>,
    writer: RefCell<Option<mpsc::WeakSender<JSONRPCMessage>>>,
}

#[derive(Clone, Copy)]
#[repr(u8)]
pub(crate) enum Phase {
    SpawnReturned,
    RequestRegistered,
    RequestEnqueued,
    RequestEnqueueClosed,
    RequestWriteBegin,
    RequestFlushed,
    RequestWriteError,
    ResponseParsed,
    ResponseParseError,
    ReadEnded,
    ReadError,
    ReplyDelivered,
    ReplyReceiverClosed,
    ReplyWithoutPending,
    InitializeTimeout,
}

impl Phase {
    fn name(self) -> &'static str {
        match self {
            Self::SpawnReturned => "spawn-returned",
            Self::RequestRegistered => "request-registered",
            Self::RequestEnqueued => "request-enqueued",
            Self::RequestEnqueueClosed => "request-enqueue-closed",
            Self::RequestWriteBegin => "request-write-begin",
            Self::RequestFlushed => "request-flushed",
            Self::RequestWriteError => "request-write-error",
            Self::ResponseParsed => "response-parsed",
            Self::ResponseParseError => "response-parse-error",
            Self::ReadEnded => "read-ended",
            Self::ReadError => "read-error",
            Self::ReplyDelivered => "reply-delivered",
            Self::ReplyReceiverClosed => "reply-receiver-closed",
            Self::ReplyWithoutPending => "reply-without-pending",
            Self::InitializeTimeout => "initialize-timeout",
        }
    }
}

pub(crate) struct Observation {
    connection_id: u64,
    started: Instant,
    child_pid: AtomicU32,
    request_id: AtomicI64,
    seen: AtomicU64,
}

impl Observation {
    pub(crate) fn bind_request(&self, method: &str, request_id: &RequestId) {
        if method != INITIALIZE_METHOD {
            return;
        }
        if let RequestId::Integer(id) = request_id
            && *id > 0
        {
            let _ = self.request_id.compare_exchange(
                /*current*/ 0,
                *id,
                Ordering::AcqRel,
                Ordering::Acquire,
            );
        }
    }

    pub(crate) fn matches_id(&self, request_id: &RequestId) -> bool {
        matches!(request_id, RequestId::Integer(id) if *id > 0 && *id == self.request_id.load(Ordering::Acquire))
    }

    pub(crate) fn matches_request(&self, message: &JSONRPCMessage) -> bool {
        matches!(message, JSONRPCMessage::Request(request) if request.method == INITIALIZE_METHOD && self.matches_id(&request.id))
    }

    pub(crate) fn matches_reply(&self, message: &JSONRPCMessage) -> bool {
        match message {
            JSONRPCMessage::Response(response) => self.matches_id(&response.id),
            JSONRPCMessage::Error(error) => self.matches_id(&error.id),
            JSONRPCMessage::Request(_) | JSONRPCMessage::Notification(_) => false,
        }
    }

    pub(crate) fn request_phase(&self, request_id: &RequestId, phase: Phase) {
        if self.matches_id(request_id) {
            self.record(phase, /*detail*/ 0);
        }
    }

    pub(crate) fn record(&self, phase: Phase, detail: i64) {
        let bit = 1_u64 << (phase as u8);
        if self.seen.fetch_or(bit, Ordering::Relaxed) & bit != 0 {
            return;
        }
        let elapsed_us = self.started.elapsed().as_micros();
        let _ = writeln!(
            std::io::stderr().lock(),
            "exec_stdio_phase phase={} connection_id={} parent_pid={} child_pid={} request_id={} elapsed_us={} detail={}",
            phase.name(),
            self.connection_id,
            std::process::id(),
            self.child_pid.load(Ordering::Acquire),
            self.request_id.load(Ordering::Acquire),
            elapsed_us,
            detail,
        );
    }
}

pub(crate) async fn observe<F: Future>(future: F) -> F::Output {
    if std::env::var_os("HEPTA_EXEC_STDIO_PHASES").as_deref() != Some(OsStr::new("1")) {
        return future.await;
    }
    let Ok(connection_id) = NEXT_CONNECTION_ID.fetch_update(
        Ordering::Relaxed,
        Ordering::Relaxed,
        |value| value.checked_add(/*rhs*/ 1),
    ) else {
        return future.await;
    };
    ACTIVE
        .scope(
            Scope {
                observation: Arc::new(Observation {
                    connection_id,
                    started: Instant::now(),
                    child_pid: AtomicU32::new(/*v*/ 0),
                    request_id: AtomicI64::new(/*v*/ 0),
                    seen: AtomicU64::new(/*v*/ 0),
                }),
                writer: RefCell::new(None),
            },
            future,
        )
        .await
}

pub(crate) fn record_spawn_returned(child_pid: Option<u32>) {
    let observation = ACTIVE
        .try_with(|scope| {
            scope
                .writer
                .try_borrow()
                .ok()?
                .is_none()
                .then(|| Arc::clone(&scope.observation))
        })
        .ok()
        .flatten();
    if let Some(observation) = observation {
        observation
            .child_pid
            .store(child_pid.unwrap_or_default(), Ordering::Release);
        observation.record(Phase::SpawnReturned, /*detail*/ 0);
    }
}

pub(crate) fn bind_stdio_writer(
    writer: &mpsc::Sender<JSONRPCMessage>,
) -> Option<Arc<Observation>> {
    ACTIVE
        .try_with(|scope| {
            let mut bound = scope.writer.try_borrow_mut().ok()?;
            if bound.is_some() {
                return None;
            }
            *bound = Some(writer.downgrade());
            Some(Arc::clone(&scope.observation))
        })
        .ok()
        .flatten()
}

pub(crate) fn observation_for_sender(
    sender: &mpsc::Sender<JSONRPCMessage>,
) -> Option<Arc<Observation>> {
    ACTIVE
        .try_with(|scope| {
            let bound = scope.writer.try_borrow().ok()?;
            let writer = bound.as_ref()?.upgrade()?;
            writer
                .same_channel(sender)
                .then(|| Arc::clone(&scope.observation))
        })
        .ok()
        .flatten()
}

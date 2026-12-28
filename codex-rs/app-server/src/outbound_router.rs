use crate::outgoing_message::ConnectionId;
use crate::outgoing_message::OutgoingEnvelope;
use crate::outgoing_message::QueuedOutgoingMessage;
use crate::transport::OutboundConnectionState;
use crate::transport::route_outgoing_envelope;
use std::collections::HashMap;
use std::collections::HashSet;
use std::sync::Arc;
use std::sync::RwLock;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use tokio::sync::mpsc;
use tokio_util::sync::CancellationToken;
use tracing::info;
use tracing::warn;

// A peer that stops reading must not keep graceful completion pending forever.
// Expiry is an incomplete drain and must never publish successful completion.
const OUTBOUND_DRAIN_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 5);

/// Control-plane messages from the processor/transport side to the outbound router task.
///
/// `run_main_with_transport_options` uses two loops/tasks:
/// - processor loop: handles incoming JSON-RPC and request dispatch
/// - outbound loop: performs potentially slow writes to per-connection writers
///
/// `OutboundControlEvent` keeps those loops coordinated without sharing mutable
/// connection state directly. In particular, the outbound loop needs to know
/// when a connection opens/closes so it can route messages correctly.
pub(crate) enum OutboundControlEvent {
    /// Register a new writer for an opened connection.
    Opened {
        connection_id: ConnectionId,
        writer: mpsc::Sender<QueuedOutgoingMessage>,
        disconnect_sender: Option<CancellationToken>,
        initialized: Arc<AtomicBool>,
        experimental_api_enabled: Arc<AtomicBool>,
        opted_out_notification_methods: Arc<RwLock<HashSet<String>>>,
    },
    /// Remove state for a closed/disconnected connection.
    Closed { connection_id: ConnectionId },
    /// Immediately disconnect connection-oriented clients during a forced restart.
    DisconnectAll,
}

pub(crate) async fn run_outbound_router(
    mut outbound_control_rx: mpsc::Receiver<OutboundControlEvent>,
    mut outgoing_rx: mpsc::Receiver<OutgoingEnvelope>,
) -> bool {
    let mut outbound_connections = HashMap::<ConnectionId, OutboundConnectionState>::new();
    loop {
        tokio::select! {
            biased;
            event = outbound_control_rx.recv() => {
                let Some(event) = event else {
                    break;
                };
                match event {
                    OutboundControlEvent::Opened {
                        connection_id,
                        writer,
                        disconnect_sender,
                        initialized,
                        experimental_api_enabled,
                        opted_out_notification_methods,
                    } => {
                        outbound_connections.insert(
                            connection_id,
                            OutboundConnectionState::new(
                                writer,
                                initialized,
                                experimental_api_enabled,
                                opted_out_notification_methods,
                                disconnect_sender,
                            ),
                        );
                    }
                    OutboundControlEvent::Closed { connection_id } => {
                        outbound_connections.remove(&connection_id);
                    }
                    OutboundControlEvent::DisconnectAll => {
                        info!(
                            "disconnecting {} outbound connection(s) for forced restart",
                            outbound_connections.len()
                        );
                        for connection_state in outbound_connections.values() {
                            connection_state.request_disconnect();
                        }
                        outbound_connections.clear();
                    }
                }
            }
            envelope = outgoing_rx.recv() => {
                let Some(envelope) = envelope else {
                    break;
                };
                route_outgoing_envelope(&mut outbound_connections, envelope).await;
            }
        }
    }

    // Control-channel closure follows processor cleanup. A ready closure must not
    // overtake messages already enqueued on the other channel. Detached producers
    // may still be ending; closing this receiver admits no new messages.
    let complete = drain_and_disconnect(
        &mut outgoing_rx,
        &mut outbound_connections,
        OUTBOUND_DRAIN_TIMEOUT,
    )
    .await;
    info!(complete, "outbound router task exited");
    complete
}

async fn drain_and_disconnect(
    outgoing_rx: &mut mpsc::Receiver<OutgoingEnvelope>,
    connections: &mut HashMap<ConnectionId, OutboundConnectionState>,
    deadline: Duration,
) -> bool {
    outgoing_rx.close();
    let complete = match tokio::time::timeout(deadline, async {
        let mut complete = true;
        while let Some(envelope) = outgoing_rx.recv().await {
            let connection_count = connections.len();
            route_outgoing_envelope(connections, envelope).await;
            // Preserve normal slow-client removal, but a rejected writer queue
            // during final flush cannot count as a successfully drained message.
            complete &= connections.len() == connection_count;
        }
        for connection_state in connections.values_mut() {
            complete &= connection_state.wait_for_last_write().await;
        }
        complete
    })
    .await
    {
        Ok(complete) => complete,
        Err(_) => {
            warn!("outbound drain timed out before all queued writes completed");
            false
        }
    };
    for connection_state in connections.values() {
        connection_state.request_disconnect();
    }
    connections.clear();
    complete
}

#[cfg(test)]
#[path = "outbound_router_tests.rs"]
mod tests;

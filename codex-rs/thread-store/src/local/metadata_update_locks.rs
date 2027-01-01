use std::collections::HashMap;
use std::sync::Arc;
use std::sync::Weak;

use codex_protocol::ThreadId;
use tokio::sync::Mutex;
use tokio::sync::OwnedMutexGuard;

/// Serializes literal metadata patches for one LocalThreadStore and its clones.
///
/// A waiter or owner retains the gate. Idle thread IDs are removed on the next acquisition,
/// so metadata-only calls do not permanently extend the live writer coordination registry.
#[derive(Default)]
pub(super) struct MetadataUpdateLocks {
    by_thread: Mutex<HashMap<ThreadId, Weak<Mutex<()>>>>,
}

impl MetadataUpdateLocks {
    pub(super) async fn lock(&self, thread_id: ThreadId) -> OwnedMutexGuard<()> {
        let gate = {
            let mut gates = self.by_thread.lock().await;
            gates.retain(|_, gate| gate.strong_count() != 0);
            match gates.get(&thread_id).and_then(Weak::upgrade) {
                Some(gate) => gate,
                None => {
                    let gate = Arc::new(Mutex::new(()));
                    gates.insert(thread_id, Arc::downgrade(&gate));
                    gate
                }
            }
        };
        gate.lock_owned().await
    }
}

#[cfg(test)]
#[path = "metadata_update_serialization_tests.rs"]
mod tests;

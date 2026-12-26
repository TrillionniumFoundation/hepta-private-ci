//! Bounded, immutable, non-authoritative observations of committed task records.
//!
//! The durable writer publishes only after a control operation succeeds or a
//! serialized owner read completes. Readers never enqueue a writer command and
//! never receive execution authority from this cache. Values may be stale or
//! absent, including immediately after restart. The journal remains the source
//! of truth.

use std::collections::HashMap;
use std::collections::VecDeque;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use serde::Serialize;

pub(crate) const MAX_RECORD_OBSERVATION_CAPACITY: usize = 65_536;

#[derive(Clone, Debug, Serialize)]
pub struct NativePublishedRecord {
    pub record: NativeRunRecord,
    pub observed_unix_ms: Option<u64>,
    #[serde(skip)]
    published_at: Instant,
}

impl NativePublishedRecord {
    pub fn age_millis(&self) -> u64 {
        u64::try_from(self.published_at.elapsed().as_millis()).unwrap_or(u64::MAX)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub struct NativePublishedRecordCacheMetrics {
    pub capacity: usize,
    pub entries: usize,
    pub publishes: u64,
    pub evictions: u64,
}

pub(crate) struct NativeRecordObservationCache {
    capacity: usize,
    state: Mutex<State>,
}

struct State {
    entries: HashMap<String, Arc<NativePublishedRecord>>,
    order: VecDeque<String>,
    publishes: u64,
    evictions: u64,
}

impl NativeRecordObservationCache {
    pub(crate) fn new(capacity: usize) -> Option<Self> {
        if capacity == 0 || capacity > MAX_RECORD_OBSERVATION_CAPACITY {
            return None;
        }
        Some(Self {
            capacity,
            state: Mutex::new(State {
                entries: HashMap::new(),
                order: VecDeque::new(),
                publishes: 0,
                evictions: 0,
            }),
        })
    }

    pub(crate) fn publish(&self, record: NativeRunRecord) {
        let request_id = record.request.request_id.clone();
        let value = Arc::new(NativePublishedRecord {
            record,
            observed_unix_ms: SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .ok()
                .and_then(|value| u64::try_from(value.as_millis()).ok()),
            published_at: Instant::now(),
        });
        let Ok(mut state) = self.state.lock() else {
            return;
        };
        if state.entries.remove(&request_id).is_some() {
            state.order.retain(|value| value != &request_id);
        }
        while state.entries.len() >= self.capacity {
            let Some(oldest) = state.order.pop_front() else {
                return;
            };
            if state.entries.remove(&oldest).is_some() {
                state.evictions = state.evictions.saturating_add(1);
            }
        }
        state.entries.insert(request_id.clone(), value);
        state.order.push_back(request_id);
        state.publishes = state.publishes.saturating_add(1);
    }

    pub(crate) fn get(&self, request_id: &str) -> Option<Arc<NativePublishedRecord>> {
        self.state
            .lock()
            .ok()
            .and_then(|state| state.entries.get(request_id).cloned())
    }

    pub(crate) fn metrics(&self) -> Option<NativePublishedRecordCacheMetrics> {
        let state = self.state.lock().ok()?;
        Some(NativePublishedRecordCacheMetrics {
            capacity: self.capacity,
            entries: state.entries.len(),
            publishes: state.publishes,
            evictions: state.evictions,
        })
    }
}

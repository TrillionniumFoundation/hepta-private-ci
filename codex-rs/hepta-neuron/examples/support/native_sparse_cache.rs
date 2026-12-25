//! Private numerical reuse within one immutable synthetic fit request.
//! Canonical-pair packets keep their original domains and are never retyped.
use super::learning;
use super::schema::*;
use super::transport;
use codex_hepta_types::Digest32;
use serde::Serialize;
use std::collections::BTreeMap;
use std::time::Instant;

const COVER: [[u8; 2]; 4] = [[0, 1], [2, 3], [4, 5], [0, 6]];

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
struct Counts([u64; 5]);
impl Counts {
    fn wire(self) -> WireCost {
        WireCost {
            sent: self.0[0],
            delivered: self.0[1],
            lost: self.0[2],
            late: self.0[3],
            bytes: self.0[4],
            elapsed_nanos: 0,
        }
    }
    fn from_wire(w: &WireCost) -> Self {
        Self([w.sent, w.delivered, w.lost, w.late, w.bytes])
    }
    fn add(&mut self, other: Self) {
        for (x, y) in self.0.iter_mut().zip(other.0) {
            *x += y;
        }
    }
}

struct CachedObservation {
    values: [[i64; 2]; 7],
    counts: [Counts; 7],
}
impl CachedObservation {
    fn capture(row: &Episode, policy: u8, fault: u8) -> Result<(Self, WireCost)> {
        let mut result = Self {
            values: [[0; 2]; 7],
            counts: [Counts::default(); 7],
        };
        let mut seen = [false; 7];
        let mut actual = WireCost::default();
        for pair in COVER {
            let received = transport::observe(row, pair, policy, fault)?;
            actual.accumulate(&received.cost);
            let mut counts = [Counts::default(); 2];
            for raw in &received.packets {
                let slot = pair
                    .iter()
                    .position(|id| *id == raw[4])
                    .ok_or("canonical source accounting")?;
                let tick = usize::from(u16::from_le_bytes([raw[8], raw[9]]));
                let flags = u16::from_le_bytes([raw[10], raw[11]]);
                let count = &mut counts[slot].0;
                count[0] += 1;
                count[4] += raw.len() as u64;
                if fault == 1 && flags & 2 != 0 {
                    count[2] += 1;
                } else if fault == 2 && tick + 3 >= 40 {
                    count[3] += 1;
                } else {
                    count[1] += 1;
                }
            }
            let mut total = counts[0];
            total.add(counts[1]);
            if total != Counts::from_wire(&received.cost) {
                return Err("canonical actual packet accounting differs".into());
            }
            for slot in 0..2 {
                let id = usize::from(pair[slot]);
                let value = [received.values[slot * 2], received.values[slot * 2 + 1]];
                if seen[id] && (result.values[id] != value || result.counts[id] != counts[slot]) {
                    return Err("duplicate source differs across authenticated domains".into());
                }
                result.values[id] = value;
                result.counts[id] = counts[slot];
                seen[id] = true;
            }
        }
        if !seen.into_iter().all(|v| v) {
            return Err("incomplete canonical cover".into());
        }
        Ok((result, actual))
    }

    fn pair(&self, pair: [u8; 2], policy: u8) -> Result<transport::WireObservation> {
        transport::profile(pair, policy)?;
        let (first, second) = (usize::from(pair[0]), usize::from(pair[1]));
        let mut counts = self.counts[first];
        counts.add(self.counts[second]);
        Ok(transport::WireObservation {
            values: [
                self.values[first][0],
                self.values[first][1],
                self.values[second][0],
                self.values[second][1],
            ],
            cost: counts.wire(),
            // These are numerical features, not packets valid under a new domain.
            packets: Vec::new(),
        })
    }
}

#[derive(Serialize)]
pub struct CacheReceipt {
    pub profile: &'static str,
    pub fit_request_sha256: String,
    pub cache_entries: usize,
    pub actual_transport_calls: u64,
    pub logical_observation_calls: u64,
    pub duplicate_source_checks: usize,
    pub numeric_record_payload_bytes: usize,
    pub episode_id_utf8_bytes: usize,
    pub heap_allocator_metadata_in_payload_bound: bool,
    pub construction_elapsed_nanos: u128,
    pub fitting_lookup_elapsed_nanos: u128,
    pub logical_training_wire: WireCost,
    pub logical_validation_wire: WireCost,
    pub actual_training_wire: WireCost,
    pub actual_validation_wire: WireCost,
    pub packet_domain_retyping: bool,
    pub authority_deny_all: bool,
}
pub struct CachedFit {
    pub model: Model,
    pub receipt: CacheReceipt,
}

pub fn fit(request: FitRequest, input_sha: Digest32) -> Result<CachedFit> {
    let started = Instant::now();
    request.validate()?;
    let mut cache = BTreeMap::new();
    let mut actual_training = WireCost::default();
    let mut actual_validation = WireCost::default();
    for (training, datasets) in [(true, &request.training), (false, &request.validation)] {
        for policy in 0..4 {
            for fault in 0..if training { 1 } else { 2 } {
                for dataset in datasets {
                    for row in &dataset.source.episodes {
                        let (observed, cost) = CachedObservation::capture(row, policy, fault)?;
                        if training {
                            actual_training.accumulate(&cost);
                        } else {
                            actual_validation.accumulate(&cost);
                        }
                        if cache
                            .insert((row.episode_id.clone(), policy, fault), observed)
                            .is_some()
                        {
                            return Err("duplicate immutable cache identity".into());
                        }
                    }
                }
            }
        }
    }
    let construction_elapsed_nanos = started.elapsed().as_nanos();
    let mut logical_observation_calls = 0;
    // request is moved unchanged into the original fitting loop; no external
    // cache constructor, deserializer, body mutation or persistent cache exists.
    let mut model = learning::fit_with_observer(request, input_sha, |row, pair, policy, fault| {
        logical_observation_calls += 1;
        cache
            .get(&(row.episode_id.clone(), policy, fault))
            .ok_or_else(|| "missing immutable observation".into())
            .and_then(|value| value.pair(pair, policy))
    })?;
    let fitting_lookup_elapsed_nanos = model.complete_fit_elapsed_nanos;
    let logical_training_wire =
        std::mem::replace(&mut model.training_wire, actual_training.clone());
    let logical_validation_wire =
        std::mem::replace(&mut model.validation_wire, actual_validation.clone());
    model.complete_fit_elapsed_nanos = started.elapsed().as_nanos();
    let receipt = CacheReceipt {
        profile: "hepta.native-sparse.authenticated-observation-reuse.v1",
        fit_request_sha256: input_sha.to_string(),
        cache_entries: cache.len(),
        actual_transport_calls: cache.len() as u64 * COVER.len() as u64,
        logical_observation_calls,
        duplicate_source_checks: cache.len(),
        numeric_record_payload_bytes: cache.len() * std::mem::size_of::<CachedObservation>(),
        episode_id_utf8_bytes: cache.keys().map(|key| key.0.len()).sum(),
        heap_allocator_metadata_in_payload_bound: false,
        construction_elapsed_nanos,
        fitting_lookup_elapsed_nanos,
        logical_training_wire,
        logical_validation_wire,
        actual_training_wire: actual_training,
        actual_validation_wire: actual_validation,
        packet_domain_retyping: false,
        authority_deny_all: true,
    };
    Ok(CachedFit { model, receipt })
}

#[cfg(test)]
#[path = "native_sparse_cache_tests.rs"]
mod tests;

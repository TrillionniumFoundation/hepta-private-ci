//! Fixed storage for fourteen counts: the original seven payloads / two traits.
//! This storage adds no file, stream, worker request, payload copy or digest.
//! Phase wall times cover nested operations; they do not measure CPU overhead.

use std::time::Instant;

use serde::Serialize;

pub(super) const CAPACITY: usize = 14;

#[derive(Clone, Copy, Debug, Serialize)]
pub(super) struct Row {
    pub call_index: usize,
    pub payload_bytes: usize,
    pub before_first_phase_ns: u128,
    pub phase_wall_ns: [Option<u128>; 4],
    pub phase_returned_ok: [Option<bool>; 4],
    pub sampled_before_outer_abort_ns: u128,
    pub count_returned_ok: bool,
    pub diagnostic_deadline_rejected: bool,
}

#[derive(Debug)]
pub(super) struct Sample {
    call_started: Instant,
    last_boundary: Instant,
    row: Row,
}

impl Sample {
    fn new(call_index: usize, payload_bytes: usize, call_started: Instant) -> Self {
        let now = Instant::now();
        Self {
            call_started,
            last_boundary: now,
            row: Row {
                call_index,
                payload_bytes,
                before_first_phase_ns: now.duration_since(call_started).as_nanos(),
                phase_wall_ns: [None; 4],
                phase_returned_ok: [None; 4],
                sampled_before_outer_abort_ns: 0,
                count_returned_ok: false,
                diagnostic_deadline_rejected: false,
            },
        }
    }

    pub(super) fn phase_returned(&mut self, phase: usize, ok: bool) {
        let now = Instant::now();
        self.row.phase_wall_ns[phase] = Some(now.duration_since(self.last_boundary).as_nanos());
        self.row.phase_returned_ok[phase] = Some(ok);
        self.last_boundary = now;
    }

    pub(super) fn finish(mut self, ok: bool) -> Row {
        self.row.sampled_before_outer_abort_ns = self.call_started.elapsed().as_nanos();
        self.row.count_returned_ok = ok;
        self.row
    }
}

#[derive(Debug)]
pub(super) struct Diagnostics {
    ever_started: bool,
    active: bool,
    reserved: usize,
    rows: [Option<Row>; CAPACITY],
}

impl Diagnostics {
    pub(super) fn new() -> Self {
        Self {
            ever_started: false,
            active: false,
            reserved: 0,
            rows: [None; CAPACITY],
        }
    }

    pub(super) fn start(&mut self) -> Result<(), &'static str> {
        if self.ever_started {
            return Err("count phase diagnostic cannot restart");
        }
        self.ever_started = true;
        self.active = true;
        Ok(())
    }

    pub(super) fn begin(&mut self, payload_bytes: usize, call_started: Instant) -> Option<Sample> {
        if !self.active || self.reserved == CAPACITY {
            return None;
        }
        let index = self.reserved;
        self.reserved += 1;
        Some(Sample::new(index, payload_bytes, call_started))
    }

    pub(super) fn retain(&mut self, row: Row) {
        self.rows[row.call_index] = Some(row);
    }

    pub(super) fn reject_deadline(&mut self, index: usize) {
        if let Some(row) = &mut self.rows[index] {
            row.count_returned_ok = false;
            row.diagnostic_deadline_rejected = true;
        }
    }

    // The diagnostic example calls this after attempting owner.close().
    // The caller controls this ordering; no lifecycle check is performed here.
    // No serialization occurs on the timed count path.
    pub(super) fn take(&mut self) -> Result<serde_json::Value, &'static str> {
        if !self.active {
            return Err("count phase diagnostic is not active");
        }
        self.active = false;
        let rows = self.rows[..self.reserved].to_vec();
        Ok(serde_json::json!({
            "schema": "hepta.generation-tokenizer-count-phase-diagnostic.v2",
            "capacity": CAPACITY,
            "reserved": self.reserved,
            "rows": rows,
            "phase_names": [
                "host_verify_before", "worker_request",
                "host_verify_after", "response_validate"
            ],
            "clock": "std::time::Instant",
            "durable_per_call": false,
            "worker_request_error_may_include_internal_cleanup": true,
            "sample_precedes_outer_abort": true,
            "record_and_final_deadline_check_after_sample": true,
            "independent_cpu_cost": false
        }))
    }
}

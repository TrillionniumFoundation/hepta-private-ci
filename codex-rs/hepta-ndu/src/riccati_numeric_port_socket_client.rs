//! Qualification-host IPC. This is ordinary safe Rust, not in-process FFI.
//! The separate source-pinned host owns target loading and native journals.
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Read;
use std::io::Write;
use std::os::unix::net::UnixStream;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

use crate::CountedRiccatiReceiptV1;

pub(super) const MAGIC: [u8; 8] = *b"HIA40V1\0";
pub(super) const CALLS: u64 = 6;
pub(super) const ELF_SHA256: &str =
    "6f52921343211c3d121b7b2e955f018e13734908a93c7a33a79a3e51f79def1b";
const JOURNAL_LIMIT: usize = 65_536;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum HostError {
    Deadline,
    Protocol,
    Cap,
    Io(std::io::ErrorKind),
    Journal,
}

pub(super) fn hex(raw: &[u8]) -> String {
    let mut out = String::with_capacity(2 * raw.len());
    for byte in raw {
        out.push_str(&format!("{byte:02x}"));
    }
    out
}

pub(super) fn reference_json(r: &CountedRiccatiReceiptV1) -> String {
    format!(
        concat!(
            "{{\"profile\":\"{}\",\"evidence\":\"{}\",\"mass\":{},\"atoms\":{},",
            "\"lo_sum\":\"{}\",\"hi_sum\":\"{}\",\"mean\":[\"{}\",\"{}\"],",
            "\"mean_extra\":{},\"u\":\"{}\",\"exp\":[\"{}\",\"{}\"],",
            "\"value\":[\"{}\",\"{}\"],\"child_clock\":{},\"child_cost\":\"{}\",",
            "\"series_terms\":{},\"deny_all\":{}}}"
        ),
        hex(r.profile_digest.as_array()),
        hex(r.evidence_digest.as_array()),
        r.sample_count,
        r.atoms,
        r.mean_lower_q32_numerator,
        r.mean_upper_q32_numerator,
        r.mean_interval.lower.raw(),
        r.mean_interval.upper.raw(),
        r.mean_rounding_extra_raw_numerator,
        r.exponent_numerator_q38,
        r.exp_lower_q48,
        r.exp_upper_q48,
        r.value.lower.raw(),
        r.value.upper.raw(),
        r.projected_child_clock,
        r.projected_child_cost_q32.raw(),
        r.series_terms,
        r.authority == codex_hepta_types::AuthorityPosture::DENY_ALL,
    )
}

pub(super) struct Client {
    stream: UnixStream,
    journal: File,
    journal_bytes: usize,
    next: u64,
    failed: bool,
    deadline: Instant,
}

impl Client {
    pub(super) fn connect(
        socket: &Path,
        journal_path: &Path,
        deadline: Instant,
    ) -> Result<Self, HostError> {
        let journal = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(journal_path)
            .map_err(|_| HostError::Journal)?;
        let stream = UnixStream::connect(socket).map_err(|e| HostError::Io(e.kind()))?;
        let mut client = Self {
            stream,
            journal,
            journal_bytes: 0,
            next: 0,
            failed: false,
            deadline,
        };
        let mut greeting = [0_u8; 48];
        client.read_exact_retained(&mut greeting, "greeting")?;
        let mut count = [0_u8; 8];
        count.copy_from_slice(&greeting[8..16]);
        if greeting[..8] != MAGIC
            || u64::from_le_bytes(count) != CALLS
            || hex(&greeting[16..]) != ELF_SHA256
        {
            client.failed = true;
            return Err(HostError::Protocol);
        }
        Ok(client)
    }

    fn timer(&self) -> Result<(), HostError> {
        let remaining = self
            .deadline
            .checked_duration_since(Instant::now())
            .ok_or(HostError::Deadline)?;
        let timeout = remaining.min(Duration::from_secs(5));
        self.stream
            .set_read_timeout(Some(timeout))
            .map_err(|e| HostError::Io(e.kind()))?;
        self.stream
            .set_write_timeout(Some(timeout))
            .map_err(|e| HostError::Io(e.kind()))
    }

    fn event(&mut self, raw: String) -> Result<(), HostError> {
        let bytes = raw.as_bytes();
        if self
            .journal_bytes
            .checked_add(bytes.len())
            .filter(|n| *n <= JOURNAL_LIMIT)
            .is_none()
        {
            return Err(HostError::Journal);
        }
        self.journal
            .write_all(bytes)
            .map_err(|_| HostError::Journal)?;
        self.journal.sync_all().map_err(|_| HostError::Journal)?;
        self.journal_bytes += bytes.len();
        Ok(())
    }

    fn read_exact_retained(&mut self, raw: &mut [u8], kind: &str) -> Result<(), HostError> {
        let mut offset = 0;
        let result = (|| {
            while offset < raw.len() {
                self.timer()?;
                let n = self
                    .stream
                    .read(&mut raw[offset..])
                    .map_err(|e| HostError::Io(e.kind()))?;
                if n == 0 {
                    return Err(HostError::Protocol);
                }
                offset += n;
            }
            Ok(())
        })();
        self.event(format!(
            "{{\"kind\":\"{kind}\",\"complete\":{},\"hex\":\"{}\"}}\n",
            result.is_ok(),
            hex(&raw[..offset]),
        ))?;
        if result.is_err() {
            self.failed = true;
        }
        result
    }

    fn write_exact_retained(&mut self, raw: &[u8]) -> Result<(), HostError> {
        let mut offset = 0;
        self.event(format!(
            "{{\"kind\":\"send_attempt\",\"hex\":\"{}\"}}\n",
            hex(raw)
        ))?;
        let result = (|| {
            while offset < raw.len() {
                self.timer()?;
                let n = self
                    .stream
                    .write(&raw[offset..])
                    .map_err(|e| HostError::Io(e.kind()))?;
                if n == 0 {
                    return Err(HostError::Protocol);
                }
                offset += n;
            }
            Ok(())
        })();
        self.event(format!(
            "{{\"kind\":\"send_result\",\"complete\":{},\"sent_bytes\":{offset}}}\n",
            result.is_ok(),
        ))?;
        if result.is_err() {
            self.failed = true;
        }
        result
    }

    pub(super) fn call(
        &mut self,
        reference: &CountedRiccatiReceiptV1,
        frame: &mut [u8; 104],
    ) -> Result<u64, HostError> {
        if self.failed || self.next >= CALLS {
            return Err(HostError::Cap);
        }
        // Durable full Rust receipt before any native/transport attempt.
        self.event(format!(
            "{{\"kind\":\"pending_reference\",\"seq\":{},\"reference\":{}}}\n",
            self.next,
            reference_json(reference),
        ))?;
        let mut request = [0_u8; 112];
        request[..8].copy_from_slice(&self.next.to_le_bytes());
        request[8..].copy_from_slice(frame);
        self.write_exact_retained(&request)?;
        let mut response = [0_u8; 120];
        self.read_exact_retained(&mut response, "response")?;
        if response[..8] != self.next.to_le_bytes() {
            self.failed = true;
            return Err(HostError::Protocol);
        }
        let mut status = [0_u8; 8];
        status.copy_from_slice(&response[8..16]);
        frame.copy_from_slice(&response[16..]);
        self.next += 1;
        Ok(u64::from_le_bytes(status))
    }

    pub(super) fn finish(mut self) -> Result<(), HostError> {
        if self.failed || self.next != CALLS {
            return Err(HostError::Cap);
        }
        let mut stop = [0_u8; 112];
        stop[..8].copy_from_slice(&u64::MAX.to_le_bytes());
        self.write_exact_retained(&stop)?;
        let mut ack = [0_u8; 120];
        self.read_exact_retained(&mut ack, "stop_ack")?;
        if ack[..8] != u64::MAX.to_le_bytes() || ack[8..].iter().any(|byte| *byte != 0) {
            return Err(HostError::Protocol);
        }
        self.timer()?;
        let mut extra = [0_u8; 1];
        let count = self
            .stream
            .read(&mut extra)
            .map_err(|e| HostError::Io(e.kind()))?;
        self.event(format!(
            "{{\"kind\":\"eof\",\"eof\":{},\"extra_hex\":\"{}\"}}\n",
            count == 0,
            hex(&extra[..count]),
        ))?;
        if count != 0 {
            return Err(HostError::Protocol);
        }
        self.journal.sync_all().map_err(|_| HostError::Journal)
    }
}

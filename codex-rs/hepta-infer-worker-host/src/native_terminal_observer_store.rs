//! The listener retains an admitted attempt before invoking an external owner.
//! Recovery returns history only; an unfinished attempt is never executed again.

use std::collections::BTreeMap;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;
use std::os::unix::fs::MetadataExt;

use codex_hepta_infer_core::durable_control::capture::MAX_CAPTURE_RESPONSE_BYTES_V1;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::NativeObserverRequestV1;
use super::NativeObserverResponseStateV1;
use super::NativeObserverResponseV1;
use super::Result;

const MAX_STORE_BYTES: usize = 32 * 1024 * 1024;
const RESPONSE_RESERVE: usize = MAX_CAPTURE_RESPONSE_BYTES_V1 * 6 + 4096;

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Begin { request: NativeObserverRequestV1 },
    Finish { response_json: String },
}

pub(super) struct AttemptStore {
    file: File,
    file_identity: (u64, u64),
    witness: Box<dyn AnchorWitnessStore + Send>,
    head: Option<JournalAnchor>,
    header_digest: Digest32,
    rows: BTreeMap<String, (NativeObserverRequestV1, Option<String>)>,
    maximum_attempts: usize,
    endpoint: Digest32,
    bytes: usize,
    pub(super) poisoned: bool,
}

impl AttemptStore {
    /// The embedding owner opens and durably names this original private file.
    /// An uncertain write never repairs/truncates it or creates a replacement.
    pub(super) fn open(
        mut file: File,
        witness: Box<dyn AnchorWitnessStore + Send>,
        endpoint: Digest32,
        maximum_attempts: usize,
    ) -> Result<Self> {
        let metadata = file.metadata()?;
        if !metadata.is_file()
            || metadata.uid() != rustix::process::geteuid().as_raw()
            || metadata.mode() & 0o077 != 0
            || metadata.nlink() != 1
            || metadata.len() > MAX_STORE_BYTES as u64
            || !(1..=256).contains(&maximum_attempts)
        {
            return Err("invalid private Observer attempt file or capacity".into());
        }
        file.try_lock()?;
        file.seek(SeekFrom::Start(0))?;
        let mut bytes = Vec::new();
        (&mut file)
            .take((MAX_STORE_BYTES + 1) as u64)
            .read_to_end(&mut bytes)?;
        if bytes.len() > MAX_STORE_BYTES {
            return Err("Observer attempt file exceeds bound".into());
        }
        let header = format!("hepta.native-observer-attempts.v1|{endpoint}|{maximum_attempts}\n");
        if bytes.is_empty() {
            if witness.current()?.is_some() {
                return Err("Observer acknowledged history is missing".into());
            }
            file.write_all(header.as_bytes())?;
            file.sync_all()?;
            bytes.extend_from_slice(header.as_bytes());
        }
        let mut store = Self {
            file,
            file_identity: (metadata.dev(), metadata.ino()),
            witness,
            head: None,
            header_digest: Digest32::of_bytes(header.as_bytes()),
            rows: BTreeMap::new(),
            maximum_attempts,
            endpoint,
            bytes: bytes.len(),
            poisoned: false,
        };
        let text = std::str::from_utf8(&bytes)?;
        if !text.starts_with(&header) || !text.ends_with('\n') {
            return Err("Observer attempt identity or incomplete record".into());
        }
        for line in text[header.len()..].split_inclusive('\n') {
            store.apply(serde_json::from_str(line)?)?;
            store.head = Some(store.anchor(line.as_bytes()));
        }
        store.require_current()?;
        Ok(store)
    }

    pub(super) fn query(&mut self, request: &NativeObserverRequestV1) -> Result<Option<String>> {
        self.require_current()?;
        let Some((original, response)) = self.rows.get(&request.attempt_id) else {
            return Ok(None);
        };
        if original.request_digest != request.request_digest
            || request
                .request_json
                .as_ref()
                .is_some_and(|body| original.request_json.as_ref() != Some(body))
        {
            return Err("Observer attempt changed request replay".into());
        }
        Ok(response.clone())
    }

    /// False means an original Pending/final attempt already exists.
    pub(super) fn begin(&mut self, request: NativeObserverRequestV1) -> Result<bool> {
        self.query(&request)?;
        if self.rows.contains_key(&request.attempt_id) {
            return Ok(false);
        }
        if self.rows.len() >= self.maximum_attempts {
            return Err("Observer attempt capacity exhausted".into());
        }
        let event = Event::Begin { request };
        self.validate(&event)?;
        let bytes = format!("{}\n", serde_json::to_string(&event)?);
        let pending = self
            .rows
            .values()
            .filter(|(_, value)| value.is_none())
            .count();
        if self.bytes + bytes.len() + (pending + 1) * RESPONSE_RESERVE > MAX_STORE_BYTES {
            return Err("Observer attempt response reserve exhausted".into());
        }
        self.append(bytes.as_bytes())?;
        self.apply(event)?;
        Ok(true)
    }

    pub(super) fn finish(&mut self, response: NativeObserverResponseV1) -> Result<String> {
        let response_json = serde_json::to_string(&response)?;
        if response_json.len() > MAX_CAPTURE_RESPONSE_BYTES_V1 {
            return Err("Observer response exceeds bound".into());
        }
        let event = Event::Finish {
            response_json: response_json.clone(),
        };
        self.validate(&event)?;
        let bytes = format!("{}\n", serde_json::to_string(&event)?);
        self.append(bytes.as_bytes())?;
        self.apply(event)?;
        Ok(response_json)
    }

    fn append(&mut self, bytes: &[u8]) -> Result<()> {
        self.require_current()?;
        if self.bytes + bytes.len() > MAX_STORE_BYTES {
            return Err("Observer attempt file unavailable or full".into());
        }
        let next = self.anchor(bytes);
        self.poisoned = true;
        self.file.seek(SeekFrom::End(0))?;
        self.file.write_all(bytes)?;
        self.file.flush()?;
        self.file.sync_all()?;
        self.witness.compare_and_swap(self.head, next)?;
        self.head = Some(next);
        self.bytes += bytes.len();
        self.poisoned = false;
        Ok(())
    }

    fn require_current(&mut self) -> Result<()> {
        if self.poisoned {
            return Err("Observer attempt file unavailable; reopen original file".into());
        }
        self.poisoned = true;
        let metadata = self.file.metadata()?;
        if !metadata.is_file()
            || metadata.uid() != rustix::process::geteuid().as_raw()
            || metadata.nlink() != 1
            || metadata.mode() & 0o077 != 0
            || (metadata.dev(), metadata.ino()) != self.file_identity
            || metadata.len() != self.bytes as u64
            || self.witness.current()? != self.head
        {
            return Err("Observer original file or independent frontier differs".into());
        }
        self.poisoned = false;
        Ok(())
    }

    fn anchor(&self, bytes: &[u8]) -> JournalAnchor {
        let sequence = self.head.map_or(/*default*/ 1, |head| head.sequence + 1);
        let prior = self
            .head
            .map_or(self.header_digest, |head| head.checkpoint_digest);
        JournalAnchor {
            sequence,
            checkpoint_digest: Digest32::of_parts(&[
                b"hepta.native-observer-attempt-frame.v1\0",
                prior.as_array(),
                &sequence.to_be_bytes(),
                bytes,
            ]),
        }
    }

    fn apply(&mut self, event: Event) -> Result<()> {
        self.poisoned = true;
        self.validate(&event)?;
        match event {
            Event::Begin { request } => {
                self.rows
                    .insert(request.attempt_id.clone(), (request, None));
            }
            Event::Finish { response_json } => {
                let response: NativeObserverResponseV1 = serde_json::from_str(&response_json)?;
                let (_, retained) = self
                    .rows
                    .get_mut(&response.attempt_id)
                    .ok_or("Observer response without original attempt")?;
                *retained = Some(response_json);
            }
        }
        self.poisoned = false;
        Ok(())
    }

    fn validate(&self, event: &Event) -> Result<()> {
        match event {
            Event::Begin { request } => {
                super::decode_submission(request, self.endpoint)?;
                if self.rows.len() >= self.maximum_attempts
                    || self.rows.contains_key(&request.attempt_id)
                {
                    return Err("Observer attempt duplicate or capacity".into());
                }
            }
            Event::Finish { response_json } => {
                let response: NativeObserverResponseV1 = serde_json::from_str(response_json)?;
                let (request, retained) = self
                    .rows
                    .get(&response.attempt_id)
                    .ok_or("Observer response without original attempt")?;
                if response_json.len() > MAX_CAPTURE_RESPONSE_BYTES_V1
                    || response.schema_version != request.schema_version
                    || response.request_digest != request.request_digest
                    || matches!(response.result, NativeObserverResponseStateV1::Pending)
                    || matches!(&response.result, NativeObserverResponseStateV1::Refused { reason } if reason.is_empty() || reason.len() > 1024)
                    || retained.is_some()
                {
                    return Err("Observer response changed identity or duplicate".into());
                }
                if let NativeObserverResponseStateV1::Signed { signed } = response.result {
                    signed.into_signed()?;
                }
            }
        }
        Ok(())
    }
}

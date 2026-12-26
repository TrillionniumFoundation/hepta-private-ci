//! One numerical use, admitted before dispatch with an independent host witness.
//! Recovery exposes history and fences redispatch; it never creates permission.
use crate::CellHeadDualPublicationErrorV1 as Error;
use codex_hepta_neuron::AnchorWitnessStore;
use codex_hepta_neuron::CellHeadDualActionAttemptV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

const MAGIC: &[u8; 8] = b"HPTDNX01";
const MAX_FRAME: usize = 65_536;

pub struct CellHeadDualNextUseJournalV1<W: AnchorWitnessStore> {
    file: File,
    witness: W,
    scope: Digest32,
    head: Option<JournalAnchor>,
    length: u64,
    healthy: bool,
}
impl<W: AnchorWitnessStore> Drop for CellHeadDualNextUseJournalV1<W> {
    fn drop(&mut self) {
        let _ = self.file.unlock();
    }
}
impl<W: AnchorWitnessStore> CellHeadDualNextUseJournalV1<W> {
    /// The host retains this witness independently from the numerical journal.
    /// The exact next-use lease scope is the journal scope; no purpose conversion.
    pub fn open(mut file: File, witness: W, scope: Digest32) -> Result<Self, Error> {
        if scope.is_zero() || !file.metadata()?.is_file() {
            return Err(Error::Binding("next-use journal scope/regular file"));
        }
        file.try_lock()
            .map_err(|_| Error::Binding("next-use original writer busy"))?;
        let expected = witness.current()?;
        let mut header = MAGIC.to_vec();
        header.extend_from_slice(scope.as_array());
        if file.metadata()?.len() == 0 {
            if expected.is_some() {
                return Err(Error::Binding("next-use acknowledged history missing"));
            }
            file.write_all(&header)?;
            file.sync_all()?;
        }
        let mut value = Self {
            file,
            witness,
            scope,
            head: None,
            length: 0,
            healthy: false,
        };
        let length = value.file.metadata()?.len();
        if !(40..=2 * (MAX_FRAME as u64 + 36) + 40).contains(&length) {
            return Err(Error::Binding("next-use journal bounds"));
        }
        value.file.seek(SeekFrom::Start(0))?;
        let mut bytes = Vec::with_capacity(length as usize);
        value.file.read_to_end(&mut bytes)?;
        if bytes[..40] != header {
            return Err(Error::Binding("next-use journal identity"));
        }
        let mut offset = 40;
        let mut witnessed = expected.is_none();
        while offset < bytes.len() {
            if bytes.len() - offset < 36 {
                return Err(Error::Binding("next-use incomplete frame; unknown attempt"));
            }
            let size = u32::from_be_bytes(
                bytes[offset..offset + 4]
                    .try_into()
                    .map_err(|_| Error::Binding("next-use frame size"))?,
            ) as usize;
            if !(1..=MAX_FRAME).contains(&size) || offset + size + 36 > bytes.len() {
                return Err(Error::Binding("next-use incomplete/oversize frame"));
            }
            let payload = &bytes[offset + 4..offset + 4 + size];
            let anchor = value.anchor(payload);
            if anchor.sequence > 2
                || anchor.checkpoint_digest.as_array()
                    != &bytes[offset + 4 + size..offset + size + 36]
            {
                return Err(Error::Binding("next-use frame chain"));
            }
            let decoded: serde_json::Value = serde_json::from_slice(payload)
                .map_err(|_| Error::Binding("next-use canonical record"))?;
            if serde_json::to_vec(&decoded).map_err(|_| Error::Binding("next-use encode"))?
                != payload
                || decoded["scope"] != serde_json::json!(scope.to_string())
                || decoded["kind"]
                    != serde_json::json!(if anchor.sequence == 1 {
                        "admitted-unknown"
                    } else {
                        "numeric-recorded"
                    })
            {
                return Err(Error::Binding("next-use record identity"));
            }
            value.head = Some(anchor);
            witnessed |= expected == value.head;
            offset += size + 36;
        }
        if !witnessed {
            return Err(Error::Binding("next-use independent witness ahead"));
        }
        if expected != value.head {
            // A complete disk suffix is not an independent acknowledgement.
            // Reconciliation must resolve uncertain work without redispatch.
            return Err(Error::Binding(
                "next-use unacknowledged suffix; reconciliation required",
            ));
        }
        value.length = length;
        value.healthy = true;
        Ok(value)
    }
    pub fn record_count(&self) -> u64 {
        self.head.map_or(0, |h| h.sequence)
    }
    fn anchor(&self, payload: &[u8]) -> JournalAnchor {
        let sequence = self.record_count() + 1;
        let previous = self.head.map_or(Digest32::ZERO, |h| h.checkpoint_digest);
        JournalAnchor {
            sequence,
            checkpoint_digest: Digest32::of_parts(&[
                MAGIC,
                self.scope.as_array(),
                &sequence.to_be_bytes(),
                previous.as_array(),
                payload,
            ]),
        }
    }
    fn persist(&mut self, value: serde_json::Value) -> Result<(), Error> {
        if !self.healthy || self.record_count() >= 2 || self.file.metadata()?.len() != self.length {
            return Err(Error::Binding("next-use uncertain or exhausted writer"));
        }
        let bytes =
            serde_json::to_vec(&value).map_err(|_| Error::Binding("next-use record encoding"))?;
        if bytes.len() > MAX_FRAME {
            return Err(Error::Binding("next-use record bound"));
        }
        let anchor = self.anchor(&bytes);
        let mut frame = (bytes.len() as u32).to_be_bytes().to_vec();
        frame.extend_from_slice(&bytes);
        frame.extend_from_slice(anchor.checkpoint_digest.as_array());
        self.healthy = false;
        self.file.seek(SeekFrom::Start(self.length))?;
        self.file.write_all(&frame)?;
        self.file.sync_all()?;
        self.witness.compare_and_swap(self.head, anchor)?;
        self.head = Some(anchor);
        self.length += frame.len() as u64;
        self.healthy = true;
        Ok(())
    }
    pub(crate) fn admit(&mut self, scope: Digest32, request: Digest32) -> Result<(), Error> {
        if self.scope != scope || self.record_count() != 0 {
            return Err(Error::Binding("next-use original attempt already admitted"));
        }
        self.persist(serde_json::json!({"kind":"admitted-unknown","scope":scope.to_string(),"request":request.to_string()}))
    }
    pub(crate) fn record(&mut self, attempt: &CellHeadDualActionAttemptV1) -> Result<(), Error> {
        if self.record_count() != 1 {
            return Err(Error::Binding("next-use admission absent"));
        }
        self.persist(serde_json::json!({
            "kind":"numeric-recorded","scope":self.scope.to_string(),
            "request":attempt.request_digest.map(|x|x.to_string()),
            "binding":attempt.binding_digest.to_string(),
            "features":attempt.features.as_ref().map(|f|serde_json::json!({"digest":f.feature_digest.to_string(),"q24":f.values_q24.as_ref()})),
            "output":attempt.outcome.as_ref().ok().map(|o|serde_json::json!({"logits_q24":o.action_logits_q24,"value_q24":o.value_q24,"uncertainty_q24":o.uncertainty_q24,"abstain":o.abstain})),
            "error":attempt.outcome.as_ref().err().map(ToString::to_string),
            "encoder_attempts":attempt.cost.encoder_owner_attempts,"head_attempts":attempt.cost.head_attempts,
            "elapsed_nanos":attempt.cost.elapsed_nanos,"authority":"DENY_ALL"
        }))
    }
}

//! Native capture indexing, retained-byte accounting and replay.
//! Rust retains immutable DTO allocations at native-selected slots.
use super::CapturedTurnCandidate;
use super::MAX_RECORD_BYTES;
use super::NativeObservedTurnV1;
use super::NativeTurnCaptureCapacityV1;
use super::Result;
use super::retained_prefix_payloads;
use codex_utils_hia_native::native_turn_capture_state;

const HEADER_BYTES: usize = 256;
const STATE_BYTES: usize = 65_600;
const SLOTS: usize = 256;
const NO_SLOT: u64 = 256;

pub(super) struct CapturedTurns {
    native_state: Box<[u8]>,
    rows: Box<[Option<NativeObservedTurnV1>]>,
}

#[derive(Clone, Copy)]
enum Command {
    Initialize,
    Budget,
    Refuse,
    Commit,
    Get,
    Take,
    Statistics,
}
impl Command {
    fn tag(self) -> u64 {
        match self {
            Self::Initialize => 0,
            Self::Budget => 1,
            Self::Refuse => 2,
            Self::Commit => 3,
            Self::Get => 4,
            Self::Take => 5,
            Self::Statistics => 6,
        }
    }
}
struct Reply {
    action: u64,
    slot: u64,
    budget: usize,
    refusals: u64,
    records: usize,
}
fn word(frame: &mut [u8], offset: usize, value: u64) {
    frame[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}
fn frame(command: Command, request_id: &str) -> Result<Vec<u8>> {
    let mut frame = vec![0; HEADER_BYTES];
    word(&mut frame, 0, 1);
    word(&mut frame, 8, command.tag());
    word(&mut frame, 32, u64::try_from(request_id.len())?);
    let prefix = &request_id.as_bytes()[..request_id.len().min(128)];
    frame[128..128 + prefix.len()].copy_from_slice(prefix);
    Ok(frame)
}
impl CapturedTurns {
    pub(super) fn new(capacity: NativeTurnCaptureCapacityV1) -> Result<Self> {
        let mut state = Self {
            native_state: vec![0; STATE_BYTES].into_boxed_slice(),
            rows: std::iter::repeat_with(|| None)
                .take(SLOTS)
                .collect::<Vec<_>>()
                .into_boxed_slice(),
        };
        let mut request = frame(Command::Initialize, "")?;
        word(&mut request, 16, u64::try_from(capacity.maximum_records)?);
        word(
            &mut request,
            24,
            u64::try_from(capacity.maximum_payload_bytes)?,
        );
        let reply = state
            .invoke(Command::Initialize, &request)
            .map_err(|_| "invalid native turn capture identity/capacity")?;
        if reply.action != 0 || reply.slot != NO_SLOT || reply.budget != 0 || reply.refusals != 0 {
            return Err("native capture initialization reply mismatch".into());
        }
        Ok(state)
    }
    fn invoke(&mut self, command: Command, request: &[u8]) -> Result<Reply> {
        let mut output = [0; 64];
        let written = native_turn_capture_state(request, &mut output, &mut self.native_state)?;
        let mut words = [0_u64; 8];
        for (value, chunk) in words.iter_mut().zip(output.chunks_exact(8)) {
            *value = u64::from_le_bytes(chunk.try_into()?);
        }
        if written != 64
            || words[0] != 1
            || words[1] != command.tag()
            || words[3] > NO_SLOT
            || words[4] > MAX_RECORD_BYTES as u64
            || words[5] > SLOTS as u64
            || words[6] > 16 * 1024 * 1024
        {
            return Err("native capture state reply mismatch".into());
        }
        let action_valid = match command {
            Command::Initialize | Command::Budget => matches!(words[2], 0 | 1),
            Command::Refuse => words[2] == 1,
            Command::Commit => matches!(words[2], 1 | 2 | 3 | 8),
            Command::Get => matches!(words[2], 4 | 5),
            Command::Take => matches!(words[2], 4 | 6),
            Command::Statistics => words[2] == 7,
        };
        let has_slot = matches!(words[2], 2 | 3 | 5 | 6 | 8);
        if !action_valid
            || (has_slot && words[3] >= NO_SLOT)
            || (!has_slot && words[3] != NO_SLOT)
            || (words[2] != 0 && words[4] != 0)
        {
            return Err("native capture directive differs from command".into());
        }
        Ok(Reply {
            action: words[2],
            slot: words[3],
            budget: usize::try_from(words[4])?,
            refusals: words[7],
            records: usize::try_from(words[5])?,
        })
    }
    pub(super) fn is_empty(&mut self) -> Result<bool> {
        let reply = self.invoke(Command::Statistics, &frame(Command::Statistics, "")?)?;
        if reply.records != self.rows.iter().filter(|value| value.is_some()).count() {
            return Err("native capture record count differs from retained DTOs".into());
        }
        Ok(reply.records == 0)
    }
    pub(super) fn capacity_refusals(&mut self) -> Result<u64> {
        Ok(self
            .invoke(Command::Statistics, &frame(Command::Statistics, "")?)?
            .refusals)
    }
    fn selected_slot(&mut self, request_id: &str) -> Result<Option<usize>> {
        let reply = self.invoke(Command::Get, &frame(Command::Get, request_id)?)?;
        if reply.action == 4 {
            return Ok(None);
        }
        let slot = usize::try_from(reply.slot)?;
        let value = self.rows[slot]
            .as_ref()
            .ok_or("native capture selected an absent DTO")?;
        let binding = value
            .binding
            .app_server_binding
            .as_ref()
            .ok_or("native capture DTO binding missing")?;
        if binding.client_user_message_id.as_str() != request_id {
            return Err("native capture selected a different physical DTO".into());
        }
        Ok(Some(slot))
    }
    pub(super) fn get(&mut self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        Ok(self
            .selected_slot(request_id)?
            .and_then(|slot| self.rows[slot].clone()))
    }
    pub(super) fn take(&mut self, request_id: &str) -> Result<Option<NativeObservedTurnV1>> {
        let Some(slot) = self.selected_slot(request_id)? else {
            return Ok(None);
        };
        let reply = self.invoke(Command::Take, &frame(Command::Take, request_id)?)?;
        if reply.action != 6 || usize::try_from(reply.slot)? != slot {
            return Err("native capture removal differs from its selected DTO".into());
        }
        Ok(self.rows[slot].take())
    }
    pub(super) fn capture_budget(&mut self, request_bytes: usize) -> Result<Option<usize>> {
        let mut request = frame(Command::Budget, "")?;
        word(&mut request, 40, u64::try_from(request_bytes)?);
        let reply = self.invoke(Command::Budget, &request)?;
        Ok((reply.action == 0).then_some(reply.budget))
    }
    pub(super) fn refuse(&mut self) -> Result<()> {
        self.invoke(Command::Refuse, &frame(Command::Refuse, "")?)?;
        Ok(())
    }
    pub(super) fn commit(&mut self, candidate: CapturedTurnCandidate<'_>) -> Result<()> {
        let previous = self.selected_slot(candidate.request_id)?;
        let mut request = frame(Command::Commit, candidate.request_id)?;
        word(
            &mut request,
            88,
            previous.map_or(NO_SLOT, |slot| slot as u64),
        );
        request[96..128].copy_from_slice(candidate.digest.as_array());
        let prefix = retained_prefix_payloads(
            &candidate.pending.payload,
            candidate.intelligence_source.as_ref(),
            candidate.canonical_history.as_ref(),
        );
        let new = [
            prefix[0],
            prefix[1],
            prefix[2],
            prefix[3],
            prefix[4],
            candidate.terminal,
            candidate.output,
        ];
        let lengths = [
            prefix.iter().map(|bytes| bytes.len()).sum::<usize>(),
            candidate.terminal.len(),
            candidate.output.len(),
        ];
        for (i, length) in lengths.into_iter().enumerate() {
            word(&mut request, 40 + i * 8, u64::try_from(length)?);
        }
        if let Some(slot) = previous {
            let value = self.rows[slot]
                .as_ref()
                .ok_or("native capture prior DTO disappeared")?;
            // The native program compares the complete opaque extents below.
            // These exact typed comparisons also retain segment boundaries and
            // sidecar metadata, none of which is covered by the legacy digest.
            if value.request_payload() != candidate.pending.payload
                || value.intelligence_source.as_ref() != candidate.intelligence_source.as_ref()
                || value.canonical_history.as_ref() != candidate.canonical_history.as_ref()
            {
                return Err("native capture changed request replay".into());
            }
            let prefix = retained_prefix_payloads(
                value.request_payload(),
                value.intelligence_source.as_ref(),
                value.canonical_history.as_ref(),
            );
            let old = [
                prefix[0],
                prefix[1],
                prefix[2],
                prefix[3],
                prefix[4],
                value.terminal_payload(),
                value.output_payload(),
            ];
            let lengths = [
                prefix.iter().map(|bytes| bytes.len()).sum::<usize>(),
                value.terminal_payload().len(),
                value.output_payload().len(),
            ];
            for (i, length) in lengths.into_iter().enumerate() {
                word(&mut request, 64 + i * 8, u64::try_from(length)?);
            }
            request.reserve(new.iter().map(|bytes| bytes.len()).sum::<usize>() + value.bytes());
            for bytes in new.into_iter().chain(old) {
                request.extend_from_slice(bytes);
            }
        } else {
            for bytes in new {
                request.extend_from_slice(bytes);
            }
        }
        let reply = self.invoke(Command::Commit, &request)?;
        match reply.action {
            1 | 3 => Ok(()),
            2 => {
                let slot = usize::try_from(reply.slot)?;
                if self.rows[slot].is_some() {
                    return Err("native capture insert selected an occupied DTO".into());
                }
                self.rows[slot] = Some(candidate.into_value());
                Ok(())
            }
            8 => Err("native capture changed request replay".into()),
            _ => Err("native capture commit directive mismatch".into()),
        }
    }
}

//! Synchronous storage and exclusion for the HIA-owned projection frame memo.
//!
//! This carrier never selects an entry or computes a digest. HIA parses every
//! original typed field, compares complete canonical frames, owns eviction and
//! performs a complete SHA stream whenever a key cannot be retained. A busy
//! carrier uses the unchanged stateless HIA entry.

use std::sync::Mutex;
use std::sync::MutexGuard;
use std::sync::TryLockError;

use super::WORKSPACE_BYTES;
use super::boundary;
use super::word;
use crate::CognitiveStoreError;

pub(super) const CACHED_VERSION: u64 = u64::from_le_bytes(*b"HPDCAC01");
const CONTROL_VERSION: u64 = u64::from_le_bytes(*b"HPDMAN01");
const HEADER_BYTES: usize = 128;
const STAGING_BYTES: usize = 48 * 1024 * 1024;
const RETAINED_BYTES: usize = 48 * 1024 * 1024;
const ENTRY_BYTES: usize = 56;
const ENTRY_LIMIT: usize = 8;
const MEMO_BYTES: usize =
    WORKSPACE_BYTES + HEADER_BYTES + STAGING_BYTES + ENTRY_LIMIT * ENTRY_BYTES + RETAINED_BYTES;

struct State {
    bytes: Vec<u8>,
    failed: bool,
    #[cfg(test)]
    lifecycle: [u64; 4],
}

static STATE: Mutex<State> = Mutex::new(State {
    bytes: Vec::new(),
    failed: false,
    #[cfg(test)]
    lifecycle: [0; 4],
});

impl State {
    fn initialize(&mut self) -> Result<(), CognitiveStoreError> {
        if self.failed {
            return Err(boundary("projection digest memo release previously failed"));
        }
        if self.bytes.is_empty() {
            let mut bytes = Vec::new();
            bytes
                .try_reserve_exact(MEMO_BYTES)
                .map_err(|_| boundary("projection digest memo allocation failed"))?;
            bytes.resize(MEMO_BYTES, 0);
            self.bytes = bytes;
            #[cfg(test)]
            {
                self.lifecycle[0] += 1;
            }
            if let Err(error) = self.control(1) {
                self.failed = true;
                return Err(error);
            }
        }
        Ok(())
    }

    fn control(&mut self, action: u64) -> Result<[u64; 8], CognitiveStoreError> {
        let expected = if action == 1 {
            [0; 5]
        } else {
            [
                word(&self.bytes, WORKSPACE_BYTES + 24)?,
                word(&self.bytes, WORKSPACE_BYTES + 72)?,
                word(&self.bytes, WORKSPACE_BYTES + 80)?,
                word(&self.bytes, WORKSPACE_BYTES + 88)?,
                word(&self.bytes, WORKSPACE_BYTES + 40)?,
            ]
        };
        let mut request = [0_u8; 64];
        let header = [
            CONTROL_VERSION,
            action,
            WORKSPACE_BYTES as u64,
            if action == 1 { ENTRY_LIMIT as u64 } else { 0 },
            if action == 1 {
                RETAINED_BYTES as u64
            } else {
                0
            },
            0,
            0,
            0,
        ];
        for (destination, value) in request.chunks_exact_mut(8).zip(header) {
            destination.copy_from_slice(&value.to_le_bytes());
        }
        let mut reply = [0_u8; 64];
        let written = codex_utils_hia_native::memory_projection_digest_memo(
            &request,
            &mut reply,
            &mut self.bytes,
        )
        .map_err(|error| boundary(format!("projection digest memo control ABI: {error}")))?;
        if written != 64 {
            return Err(boundary("projection digest memo control extent is invalid"));
        }
        let mut values = [0_u64; 8];
        for (index, value) in values.iter_mut().enumerate() {
            *value = word(&reply, index * 8)?;
        }
        if values[..3] != [1, action, WORKSPACE_BYTES as u64]
            || values[3..] != expected
            || values[3] > ENTRY_LIMIT as u64
            || values[7] > RETAINED_BYTES as u64
        {
            return Err(boundary("projection digest memo control identity changed"));
        }
        if action == 4
            && (self.bytes[..WORKSPACE_BYTES].iter().any(|byte| *byte != 0)
                || word(&self.bytes, WORKSPACE_BYTES + 48)? != 0
                || word(&self.bytes, WORKSPACE_BYTES + 56)? != 0)
        {
            return Err(boundary("projection digest memo session was not released"));
        }
        if action == 2 && self.bytes.iter().any(|byte| *byte != 0) {
            return Err(boundary("projection digest memo state was not destroyed"));
        }
        #[cfg(test)]
        {
            match action {
                1 => self.lifecycle[1] += 1,
                2 => self.lifecycle[2] += 1,
                4 => self.lifecycle[3] += 1,
                _ => {}
            }
        }
        Ok(values)
    }
}

pub(super) struct Lease {
    state: MutexGuard<'static, State>,
    active: bool,
}

impl Lease {
    pub(super) fn acquire() -> Result<Option<Self>, CognitiveStoreError> {
        match STATE.try_lock() {
            Ok(mut state) => {
                state.initialize()?;
                Ok(Some(Self {
                    state,
                    active: true,
                }))
            }
            Err(TryLockError::WouldBlock) => Ok(None),
            Err(TryLockError::Poisoned(_)) => {
                Err(boundary("projection digest memo carrier is poisoned"))
            }
        }
    }

    pub(super) fn exchange(
        &mut self,
        source: &[u8],
        reply: &mut [u8],
        observed_prefix: &mut [u8; WORKSPACE_BYTES],
    ) -> Result<u32, CognitiveStoreError> {
        if !self.active
            || self.state.failed
            || self.state.bytes.get(..WORKSPACE_BYTES) != Some(observed_prefix.as_slice())
        {
            return Err(boundary("projection digest memo private prefix changed"));
        }
        let written = codex_utils_hia_native::memory_projection_digest_memo(
            source,
            reply,
            &mut self.state.bytes,
        )
        .map_err(|error| boundary(format!("projection digest memo ABI: {error}")))?;
        observed_prefix.copy_from_slice(&self.state.bytes[..WORKSPACE_BYTES]);
        Ok(written)
    }

    pub(super) fn release(&mut self) -> Result<(), CognitiveStoreError> {
        if !self.active {
            return Err(boundary(
                "projection digest memo lease was already released",
            ));
        }
        self.active = false;
        if let Err(error) = self.state.control(4) {
            self.state.failed = true;
            return Err(error);
        }
        Ok(())
    }
}

impl Drop for Lease {
    fn drop(&mut self) {
        if self.active && self.release().is_err() {
            // An earlier transport error remains the caller's error. Do not
            // make this private state available to a later successful request.
            self.state.failed = true;
        }
    }
}

#[cfg(test)]
impl Lease {
    pub(super) fn acquire_exclusive(reset: bool) -> Result<Self, CognitiveStoreError> {
        let mut state = STATE
            .lock()
            .map_err(|_| boundary("projection digest memo carrier is poisoned"))?;
        state.initialize()?;
        if reset {
            state.control(2)?;
            state.control(1)?;
        }
        Ok(Self {
            state,
            active: true,
        })
    }

    pub(super) fn statistics(&mut self) -> Result<[u64; 8], CognitiveStoreError> {
        self.state.control(3)
    }

    pub(super) fn lifecycle(&self) -> ([u64; 4], usize) {
        (self.state.lifecycle, self.state.bytes.len())
    }

    pub(super) fn rearm(&mut self) -> Result<(), CognitiveStoreError> {
        if self.active
            || self.state.failed
            || self.state.bytes[..WORKSPACE_BYTES]
                .iter()
                .any(|byte| *byte != 0)
        {
            return Err(boundary("test lease must be released before reuse"));
        }
        self.active = true;
        Ok(())
    }

    pub(super) fn corrupt_private_byte(
        &mut self,
        offset: usize,
    ) -> Result<(), CognitiveStoreError> {
        let value = self
            .state
            .bytes
            .get_mut(offset)
            .ok_or_else(|| boundary("test mutation exceeds the private extent"))?;
        *value ^= 1;
        Ok(())
    }
}

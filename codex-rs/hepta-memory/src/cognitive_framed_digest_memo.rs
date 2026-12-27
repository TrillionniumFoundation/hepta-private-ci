//! Bounded reuse of SHA-256 calculations over complete, length-framed bytes.
//!
//! A hit requires the complete original domain and every original part, in
//! order. No database identity alone, claimed digest, parsed row, accepted
//! generation, validation result or authority can stand in for those bytes.
//! Only independently calculated digest bytes are retained. All callers retain
//! their original reads, parsing, comparisons and validation order.

use std::collections::BTreeMap;
use std::mem::size_of;
use std::sync::Mutex;
use std::sync::OnceLock;

use sha2::Digest;
use sha2::Sha256;

use crate::framing::frame_part;

type Sha256Output = sha2::digest::Output<Sha256>;

// These are optimization bounds, not new product input limits. Inputs that
// exceed any bound still use the complete original calculation. The byte
// account covers retained key payload and inline entries; bounded BTreeMap
// allocator bookkeeping is additional. The scratch key is at most 16 KiB.
const MAX_KEY_BYTES: usize = 16 * 1024;
const MAX_ENTRIES: usize = 128 * 1024;
const MAX_RETAINED_INPUT_BYTES: usize = 48 * 1024 * 1024;

struct Memo {
    entries: BTreeMap<Vec<u8>, Sha256Output>,
    scratch: Vec<u8>,
    retained_bytes: usize,
    max_entries: usize,
    max_retained_bytes: usize,
}

impl Default for Memo {
    fn default() -> Self {
        Self {
            entries: BTreeMap::new(),
            scratch: Vec::new(),
            retained_bytes: 0,
            max_entries: MAX_ENTRIES,
            max_retained_bytes: MAX_RETAINED_INPUT_BYTES,
        }
    }
}

static EXPECTED: OnceLock<Mutex<Memo>> = OnceLock::new();

pub(crate) fn expected(domain: &[u8], parts: &[&[u8]]) -> Sha256Output {
    let calculate = || calculate(domain, parts);
    let Some(key_bytes) = framed_key_bytes(domain, parts) else {
        return calculate();
    };
    // The guard never crosses an await or a database/resource operation.
    // Contention and poison are misses, never new product errors or waits.
    if let Ok(mut memo) = EXPECTED.get_or_init(Mutex::default).try_lock() {
        memo.expected(domain, parts, key_bytes, calculate)
    } else {
        calculate()
    }
}

impl Memo {
    fn expected(
        &mut self,
        domain: &[u8],
        parts: &[&[u8]],
        key_bytes: usize,
        calculate: impl FnOnce() -> Sha256Output,
    ) -> Sha256Output {
        self.scratch.clear();
        self.scratch.reserve_exact(key_bytes);
        for part in std::iter::once(domain).chain(parts.iter().copied()) {
            // framed_key_bytes proved these lengths fit the small key bound.
            // This is the identical u64 big-endian framing used by frame_part.
            self.scratch
                .extend_from_slice(&(part.len() as u64).to_be_bytes());
            self.scratch.extend_from_slice(part);
        }
        if let Some(expected) = self.entries.get(self.scratch.as_slice()) {
            return *expected;
        }

        let expected = calculate();
        let next_bytes = self
            .retained_bytes
            .checked_add(key_bytes)
            .and_then(|bytes| bytes.checked_add(size_of::<(Vec<u8>, Sha256Output)>()));
        if self.entries.len() < self.max_entries
            && let Some(next_bytes) = next_bytes
            && next_bytes <= self.max_retained_bytes
        {
            self.entries.insert(self.scratch.clone(), expected);
            self.retained_bytes = next_bytes;
        }
        expected
    }
}

fn framed_key_bytes(domain: &[u8], parts: &[&[u8]]) -> Option<usize> {
    let mut bytes = 0_usize;
    for part in std::iter::once(domain).chain(parts.iter().copied()) {
        bytes = bytes
            .checked_add(size_of::<u64>())?
            .checked_add(part.len())?;
        if bytes > MAX_KEY_BYTES {
            return None;
        }
    }
    Some(bytes)
}

// The original digest algorithm and byte framing are kept here verbatim.
// The two callers retain their original conversion from these 32 bytes.
fn calculate(domain: &[u8], parts: &[&[u8]]) -> Sha256Output {
    let mut hasher = Sha256::new();
    frame_part(&mut hasher, domain);
    for part in parts {
        frame_part(&mut hasher, part);
    }
    hasher.finalize()
}

#[cfg(test)]
#[path = "cognitive_framed_digest_memo_tests.rs"]
mod tests;

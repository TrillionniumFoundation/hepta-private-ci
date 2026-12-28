//! Bounded reuse of a pure required-schema digest over complete current input.
//!
//! The caller still fetches and decodes every required schema row and checks
//! missing objects, definition classes, and the final expected digest on every
//! open. This module retains one exact input and its calculated digest, never
//! a database identity, schema version, accepted state, or validation result.

use std::sync::Mutex;
use std::sync::OnceLock;

use codex_hepta_contracts::Sha256Digest;
use sha2::Digest;
use sha2::Sha256;

use crate::framing::frame_part;

const MAX_RETAINED_INPUT_BYTES: usize = 1024 * 1024;
const MAX_RETAINED_PARTS: usize = super::REQUIRED_SCHEMA_OBJECTS.len();
static PURE_SCHEMA_DIGEST: OnceLock<Mutex<Memo>> = OnceLock::new();

type SchemaParts = Vec<(String, String, String)>;

struct Calculation {
    input: SchemaParts,
    expected: Sha256Digest,
}

#[derive(Default)]
struct Memo {
    calculation: Option<Calculation>,
}

pub(super) fn digest(parts: SchemaParts) -> Sha256Digest {
    if let Ok(mut memo) = PURE_SCHEMA_DIGEST.get_or_init(Mutex::default).try_lock() {
        return memo.digest_with(parts, calculate_uncached);
    }
    // Poison and contention retain the complete original calculation.
    calculate_uncached(parts)
}

impl Memo {
    fn digest_with(
        &mut self,
        parts: SchemaParts,
        calculate: impl FnOnce(SchemaParts) -> Sha256Digest,
    ) -> Sha256Digest {
        if let Some(calculation) = self.calculation.as_ref()
            && calculation.input == parts
        {
            return calculation.expected.clone();
        }
        // Keep a bounded exact input before the original calculation sorts its
        // owned argument. The budget is an optimization cap, not admission.
        let retained_bytes =
            parts
                .iter()
                .try_fold(/*init*/ 0usize, |total, (name, kind, sql)| {
                    total
                        .checked_add(name.len())?
                        .checked_add(kind.len())?
                        .checked_add(sql.len())
                });
        let input = retained_bytes
            .filter(|bytes| *bytes <= MAX_RETAINED_INPUT_BYTES && parts.len() <= MAX_RETAINED_PARTS)
            .map(|_| parts.clone());
        let expected = calculate(parts);
        if let Some(input) = input {
            self.calculation = Some(Calculation {
                input,
                expected: expected.clone(),
            });
        }
        expected
    }
}

fn calculate_uncached(mut schema_oracle_parts: SchemaParts) -> Sha256Digest {
    schema_oracle_parts.sort_by(|left, right| left.0.cmp(&right.0));
    let mut schema_hasher = Sha256::new();
    frame_part(
        &mut schema_hasher,
        b"hepta:cognitive:required-schema-oracle:v1",
    );
    frame_part(
        &mut schema_hasher,
        &u64::try_from(schema_oracle_parts.len())
            .unwrap_or(u64::MAX)
            .to_be_bytes(),
    );
    for (name, object_type, sql) in &schema_oracle_parts {
        frame_part(&mut schema_hasher, name.as_bytes());
        frame_part(&mut schema_hasher, object_type.as_bytes());
        frame_part(&mut schema_hasher, sql.as_bytes());
    }
    Sha256Digest::from_sha256_output(schema_hasher.finalize())
}

#[cfg(test)]
#[path = "cognitive_schema_memo_tests.rs"]
mod tests;

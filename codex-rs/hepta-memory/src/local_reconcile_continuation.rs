//! Wire adapter for the admitted HIA local reconciliation continuation.
//!
//! The SQLx owner retains complete strings and transaction lifetimes. Historical
//! fence and state spans carry bounded witnesses together with their full lengths;
//! other spans carry complete bytes. The fixed native entry supplies continuation
//! decisions, and native failures propagate without a Rust policy fallback.
use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::LocalReconcileOutcome;

pub(super) const HEADER_BYTES: usize = 512;
pub(super) const REPLY_BYTES: usize = 96;

/// Invokes the one admitted HIA entry, with the current owner retaining all
/// input/transaction lifetimes. Implementations must return its real status
/// and bytes and must not replace failures with a Rust policy answer.
pub(super) trait ContinuationPolicy: Send {
    fn call(&mut self, input: &[u8], output: &mut [u8]) -> Result<u32, LocalLeaseOutboxError>;
}

pub(super) struct Frame {
    pub words: [u64; 64],
    spans: [Vec<u8>; 10],
}

#[derive(Debug, Eq, PartialEq)]
pub(super) struct Decision {
    pub action: u64,
    pub sql_id: u64,
    pub error: u64,
    pub sequence: u64,
    pub receipt_mode: u64,
}

pub(super) fn protocol(message: &str) -> LocalLeaseOutboxError {
    LocalLeaseOutboxError::Store(crate::CognitiveStoreError::NativeBoundary(format!(
        "HIA reconciliation continuation protocol: {message}"
    )))
}

impl Frame {
    pub fn new(outcome: LocalReconcileOutcome, owner_scope: u64) -> Self {
        let mut words = [0; 64];
        words[0] = 2;
        words[3] = match outcome {
            LocalReconcileOutcome::Committed => 0,
            LocalReconcileOutcome::Rejected => 1,
            LocalReconcileOutcome::StillIndeterminate => 2,
        };
        words[4] = owner_scope;
        Self {
            words,
            spans: std::array::from_fn(|_| Vec::new()),
        }
    }

    pub fn span(&mut self, index: usize, value: &[u8]) {
        // This is only wire encoding. Complete original strings remain
        // in the SQLx owner; HIA compares full lengths before bytes.
        let witness = match index {
            4..=6 => {
                self.words[31 + index] = value.len() as u64;
                &value[..value.len().min(256)]
            }
            9 => {
                self.words[38] = value.len() as u64;
                &value[..value.len().min(11)]
            }
            _ => value,
        };
        self.spans[index] = witness.to_vec();
    }

    pub fn optional(&mut self, presence: usize, value: Option<u64>) {
        self.words[presence] = u64::from(value.is_some());
        self.words[presence + 1] = value.unwrap_or(0);
    }

    pub fn complete(&mut self, action: u64, failed: bool) {
        self.words[1] = action;
        self.words[2] = if failed { 2 } else { 1 };
        // This indexes a retained original error object, never a fabricated
        // string or a conversion of an uncertain commit into success.
        self.words[34] = u64::from(failed);
    }

    pub fn encode(&self) -> Result<Vec<u8>, LocalLeaseOutboxError> {
        let length = self
            .spans
            .iter()
            .try_fold(HEADER_BYTES, |n, span| n.checked_add(span.len()))
            .ok_or_else(|| protocol("full byte ranges exceed address space"))?;
        let mut bytes = Vec::with_capacity(length);
        let mut words = self.words;
        let mut offset = HEADER_BYTES;
        for (i, span) in self.spans.iter().enumerate() {
            words[40 + 2 * i] =
                u64::try_from(offset).map_err(|_| protocol("offset does not fit u64"))?;
            words[41 + 2 * i] =
                u64::try_from(span.len()).map_err(|_| protocol("length does not fit u64"))?;
            offset += span.len();
        }
        for value in words {
            bytes.extend_from_slice(&value.to_le_bytes());
        }
        for span in &self.spans {
            bytes.extend_from_slice(span);
        }
        Ok(bytes)
    }

    pub fn next(
        &self,
        policy: &mut impl ContinuationPolicy,
    ) -> Result<Decision, LocalLeaseOutboxError> {
        let input = self.encode()?;
        let mut output = [0xa5; REPLY_BYTES];
        let count = policy.call(&input, &mut output)?;
        if count != REPLY_BYTES as u32 {
            return Err(protocol("native reply length/status"));
        }
        let mut w = [0; 12];
        for (i, bytes) in output.chunks_exact(8).enumerate() {
            w[i] = u64::from_le_bytes(bytes.try_into().map_err(|_| protocol("word length"))?);
        }
        let resulting_state = match self.words[3] {
            0 => 2,
            1 => 3,
            2 => 1,
            _ => return Err(protocol("input outcome")),
        };
        let sql = match w[1] {
            5 => 1,
            7 => 2,
            8 => 3,
            10 => 4,
            11 => 5,
            12 => 6,
            13 => 7,
            14 => 8,
            15 => 9,
            17 => 10,
            _ => 0,
        };
        // Protocol topology only: no business predicates are repeated here.
        // Accepted edges are acyclic, so a corrupted reply cannot loop effects.
        let next: &[u64] = match self.words[1] {
            0 => &[1],
            1 => &[2],
            2 => &[3],
            3 => &[4],
            4 => &[5],
            5 => &[6, 7],
            6 => &[7],
            7 => &[8],
            8 => &[9],
            9 => &[10],
            10 => &[11],
            11 => &[12, 13],
            12 => &[13],
            13 => &[14, 19],
            14 => &[15],
            15 => &[16],
            16 => &[17],
            17 => &[18],
            18 | 19 => &[20, 21],
            _ => &[],
        };
        // These are the error exits that the fixed continuation may emit at
        // each phase, not a reimplementation of the corresponding predicates.
        let semantic_error_matches = match self.words[1] {
            5 => (2..=6).contains(&w[3]),
            6 => matches!(w[3], 7 | 8),
            7 => w[3] == 9,
            8 => w[3] == 10,
            10 => w[3] == 11,
            11 => matches!(w[3], 12 | 13),
            12 => matches!(w[3], 13 | 18),
            13 => w[3] == 14,
            14 => matches!(w[3], 15 | 16),
            _ => false,
        };
        let completion_matches = match self.words[2] {
            0 => self.words[1] == 0 && w[1] == 1 && w[3] == 0 && w[5] == 0,
            1 => {
                self.words[1] != 0
                    && ((w[1] == 0 && semantic_error_matches)
                        || (w[1] != 0 && w[1] != 21 && w[3] == 0 && next.contains(&w[1])))
                    && (w[1] != 20
                        || (self.words[1] == 18 && w[5] == 1)
                        || (self.words[1] == 19 && w[5] == 2))
            }
            2 => w[1] == 0 && w[3] == 1 && w[5] == 0 && self.words[34] != 0,
            3 => {
                matches!(self.words[1], 18 | 19)
                    && w[1] == 21
                    && w[3] == 17
                    && w[5] == 0
                    && self.words[34] != 0
            }
            _ => false,
        };
        let sequence_matches = if self.words[1] == 14 && w[1] == 15 {
            (1..=400_000).contains(&w[4])
        } else {
            w[4] == self.words[33]
        };
        if w[0] != 2
            || w[1] > 21
            || w[2] != sql
            || w[3] > 18
            || w[5] > 2
            || w[6] != resulting_state
            || w[7] != self.words[34]
            || w[8] != self.words[4]
            || w[9] != 0
            || w[10] != self.words[1]
            || w[11] != 0
            || (w[1] == 0 && w[3] == 0)
            || (w[1] != 0 && w[1] != 21 && w[3] != 0)
            || (w[1] == 21 && w[3] != 17)
            || (w[1] != 20 && w[5] != 0)
            || (w[1] == 20 && w[5] == 0)
            || (w[1] != 0 && !next.contains(&w[1]))
            || !completion_matches
            || !sequence_matches
        {
            return Err(protocol("native reply framing or owner binding"));
        }
        Ok(Decision {
            action: w[1],
            sql_id: w[2],
            error: w[3],
            sequence: w[4],
            receipt_mode: w[5],
        })
    }
}

#[cfg(test)]
#[path = "local_reconcile_continuation_tests.rs"]
mod tests;

pub(super) fn semantic_error(
    code: u64,
    occurrence: &str,
    current: LocalOutcomeState,
    predecessor: Option<&str>,
) -> LocalLeaseOutboxError {
    use super::LocalLeaseOutboxError::CapacityExceeded;
    use super::LocalLeaseOutboxError::CasConflict;
    use super::LocalLeaseOutboxError::Clock;
    use super::LocalLeaseOutboxError::Corrupt;
    use super::LocalLeaseOutboxError::IllegalTransition;
    use super::LocalLeaseOutboxError::Invalid;
    use super::LocalLeaseOutboxError::StaleFence;
    match code {
        2 => StaleFence("local lease does not exist".to_string()),
        3 => StaleFence("local lease is no longer active".to_string()),
        4 => StaleFence("local lease owner changed".to_string()),
        5 => StaleFence("local lease generation or fencing token changed".to_string()),
        6 => StaleFence("local lease authority/owner/expiry binding changed".to_string()),
        7 => Clock("clock before Unix epoch".to_string()),
        8 => StaleFence("local lease has expired".to_string()),
        9 => IllegalTransition(format!("occurrence {occurrence} has no admitted event")),
        10 => Corrupt("event admission has no paired outbox row".to_string()),
        11 => IllegalTransition(format!(
            "occurrence is already in {} state",
            current.as_str()
        )),
        12 => Corrupt("occurrence event chain is missing".to_string()),
        13 => StaleFence(
            "indeterminate occurrence source fence is not terminal for successor reconciliation"
                .to_string(),
        ),
        14 => CasConflict("reconciliation replay changed its outcome payload".to_string()),
        15 => Invalid("event sequence is negative".to_string()),
        16 => CapacityExceeded {
            resource: "durable event journal",
            maximum: 400_000,
        },
        18 => match predecessor {
            Some(value) => Corrupt(format!("unknown lease state {value:?}")),
            None => protocol("unknown-state error without state"),
        },
        _ => protocol("error requires retained original object or is undefined"),
    }
}

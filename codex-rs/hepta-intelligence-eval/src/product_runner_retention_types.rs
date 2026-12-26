//! Opt-in local input retention. These types confer no data-release or reward authority.

use super::*;
use crate::DurableHoldoutError;
use crate::HoldoutAnchorAuthorityV1;
use crate::HoldoutAnchorV1;
use crate::product_input_journal::ProductInputJournalErrorV1;
use crate::product_input_journal::ProductInputJournalStatusV1;
use std::io;

/// Storage limits for the lossless input envelope, independent of evaluator limits.
/// The byte ceiling bounds encoded storage, not provider allocation or process RSS.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductInputRetentionLimitsV1 {
    pub training_rows: usize,
    pub evaluation_rows: usize,
    pub actions_per_row: usize,
    pub action_cells: usize,
    pub snapshot_ids: usize,
    pub future_window_ids: usize,
    pub encoded_bytes: usize,
    /// Bounds recorded starts accepted by the independent anchor authority.
    /// This reserves attempts, not verified CPU time or useful-work credit.
    pub max_recorded_compute_attempts: u32,
}

impl ProductInputRetentionLimitsV1 {
    pub(super) fn codec(self) -> InputCodecLimitsV1 {
        InputCodecLimitsV1 {
            training_rows: self.training_rows,
            evaluation_rows: self.evaluation_rows,
            actions_per_row: self.actions_per_row,
            action_cells: self.action_cells,
            snapshot_ids: self.snapshot_ids,
            future_window_ids: self.future_window_ids,
            encoded_bytes: self.encoded_bytes,
        }
    }

    pub(super) fn journal(
        self,
    ) -> Result<ProductInputJournalLimitsV1, ProductInputRetentionErrorV1> {
        let max_input_bytes = self.codec().maximum_encoded_len()?;
        if max_input_bytes > 256 * 1024 * 1024
            || !(1..=1024).contains(&self.max_recorded_compute_attempts)
        {
            return Err(ProductInputRetentionErrorV1::InvalidPolicy);
        }
        Ok(ProductInputJournalLimitsV1 {
            max_input_bytes,
            max_attempts: self.max_recorded_compute_attempts,
        })
    }
}

/// The host supplies its already verified source/profile identity. Binding this
/// value prevents accidental profile changes; the digest is not self-attestation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductInputRetentionPolicyV1 {
    pub source_profile: Digest32,
    pub limits: ProductInputRetentionLimitsV1,
}

/// Authorized local storage and the original host-owned, linearizable anchor
/// authority. The authority must retain authenticated state independently of
/// this file and honor its existing compare-and-swap contract.
pub struct ProductInputRetentionStorageV1<A> {
    pub file: File,
    pub authority: A,
}

/// Diagnostic journal anchor. Recovery obtains the authoritative anchor directly
/// from the host authority and never accepts this value as caller authentication.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProductInputRetentionAnchorV1 {
    pub sequence: u64,
    pub head: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProductEvaluationInputOriginV1 {
    FreshProvider,
    RetainedInputs,
}

/// A newly computed original evaluator receipt. Even RetainedInputs runs a new
/// computation; this is not a cached-result readback or signed cost attestation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetainedProductTemporalEvaluationV1 {
    pub(super) receipt: ProductTemporalEvaluationReceiptV1,
    pub(super) raw_inputs_digest: Digest32,
    pub(super) attempt_id: u32,
    pub(super) origin: ProductEvaluationInputOriginV1,
    /// Measures only the original computation, excluding release, encoding and I/O.
    pub(super) compute_ns: u64,
    pub(super) input_anchor: ProductInputRetentionAnchorV1,
}

impl RetainedProductTemporalEvaluationV1 {
    #[must_use]
    pub fn receipt(&self) -> &ProductTemporalEvaluationReceiptV1 {
        &self.receipt
    }
    #[must_use]
    pub fn raw_inputs_digest(&self) -> Digest32 {
        self.raw_inputs_digest
    }
    #[must_use]
    pub fn attempt_id(&self) -> u32 {
        self.attempt_id
    }
    #[must_use]
    pub fn origin(&self) -> ProductEvaluationInputOriginV1 {
        self.origin
    }
    #[must_use]
    pub fn compute_ns(&self) -> u64 {
        self.compute_ns
    }
    #[must_use]
    pub fn input_anchor(&self) -> ProductInputRetentionAnchorV1 {
        self.input_anchor
    }
}

/// Custody of one job's retained inputs. Only the actual evaluation runner can
/// create or recover this owner, using its immutable holdout namespace.
///
/// The host owns durable file creation and authenticated independent authority
/// state. The local file lock coordinates cooperative writers; it does not
/// replace the authority. Neither the authority nor a digest grants source use.
pub struct RetainedProductEvaluationInputsV1<A> {
    pub(super) journal: FileProductInputJournalV1,
    pub(super) job: Digest32,
    pub(super) policy: ProductInputRetentionPolicyV1,
    pub(super) authority: A,
    pub(super) acknowledged: HoldoutAnchorV1,
    pub(super) poisoned: bool,
}

impl<A: HoldoutAnchorAuthorityV1> RetainedProductEvaluationInputsV1<A> {
    /// Local diagnostics may include a durable tail whose authority ACK was
    /// lost or rejected. They are not authenticated work or CPU-use receipts.
    #[must_use]
    pub fn anchor(&self) -> ProductInputRetentionAnchorV1 {
        let anchor = self.journal.anchor();
        ProductInputRetentionAnchorV1 {
            sequence: anchor.sequence,
            head: anchor.head,
        }
    }

    /// A diagnostic of retained local bytes, including an unacknowledged tail.
    #[must_use]
    pub fn raw_inputs_digest(&self) -> Option<Digest32> {
        self.journal.input_bytes().map(Digest32::of_bytes)
    }

    /// Local starts, not a claim that each reserved attempt actually computed.
    #[must_use]
    pub fn recorded_compute_attempts(&self) -> u32 {
        self.journal.status().started_attempts
    }

    /// Includes previous attempts abandoned before a recorded finish.
    #[must_use]
    pub fn unknown_compute_attempts(&self) -> usize {
        self.journal
            .attempts()
            .iter()
            .filter(|attempt| attempt.finished.is_none())
            .count()
    }

    #[must_use]
    pub fn latest_compute_unfinished(&self) -> bool {
        match self.journal.status().status {
            ProductInputJournalStatusV1::Computing { .. } => true,
            ProductInputJournalStatusV1::Prepared
            | ProductInputJournalStatusV1::ReleaseStarted
            | ProductInputJournalStatusV1::InputsDurable
            | ProductInputJournalStatusV1::ComputeFinished { .. } => false,
        }
    }

    #[must_use]
    pub fn is_indeterminate(&self) -> bool {
        self.poisoned || self.journal.status().poisoned
    }

    pub(super) fn ensure_current(&mut self) -> Result<(), ProductInputRetentionErrorV1> {
        if self.poisoned || self.journal.status().poisoned {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        let current = match self.authority.current_anchor(self.job) {
            Ok(current) => current,
            Err(error) => {
                self.poisoned = true;
                return Err(ProductInputRetentionErrorV1::Authority(error));
            }
        };
        let anchor = self.journal.anchor();
        if current != self.acknowledged
            || current.sequence != anchor.sequence + 1
            || current.head != anchor.head
        {
            self.poisoned = true;
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        Ok(())
    }

    /// File durability precedes the independent CAS. No subsequent external
    /// effect is permitted until both ACKs exist. An unacknowledged file tail
    /// is rejected on cold recovery rather than being approved from its bytes.
    pub(super) fn acknowledge_append(&mut self) -> Result<(), ProductInputRetentionErrorV1> {
        if self.poisoned || self.journal.status().poisoned {
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        let anchor = self.journal.anchor();
        let next = HoldoutAnchorV1 {
            sequence: anchor.sequence + 1,
            head: anchor.head,
        };
        if next.sequence != self.acknowledged.sequence + 1 {
            self.poisoned = true;
            return Err(ProductInputRetentionErrorV1::Indeterminate);
        }
        match self
            .authority
            .compare_and_swap_anchor(self.job, self.acknowledged, next)
        {
            Ok(true) => {
                self.acknowledged = next;
                Ok(())
            }
            Ok(false) => {
                self.poisoned = true;
                Err(ProductInputRetentionErrorV1::Indeterminate)
            }
            Err(error) => {
                self.poisoned = true;
                Err(ProductInputRetentionErrorV1::Authority(error))
            }
        }
    }
}

#[derive(Debug)]
pub enum ProductInputRetentionErrorV1 {
    Binding(&'static str),
    InvalidPolicy,
    AlreadyStarted,
    /// The original holdout may have been released. No retry may release it again.
    UnknownRelease,
    Busy,
    Corrupt,
    Rollback,
    Capacity,
    Encoding,
    Allocation,
    Indeterminate,
    IndeterminateIo(io::ErrorKind),
    Io(io::ErrorKind),
    /// The original authority may have committed even when it returns an error.
    Authority(DurableHoldoutError),
    Evaluation(ProductEvaluationError),
}

impl fmt::Display for ProductInputRetentionErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for ProductInputRetentionErrorV1 {}

impl From<InputCodecErrorV1> for ProductInputRetentionErrorV1 {
    fn from(value: InputCodecErrorV1) -> Self {
        match value {
            InputCodecErrorV1::InvalidLimits => Self::InvalidPolicy,
            InputCodecErrorV1::Capacity => Self::Capacity,
            InputCodecErrorV1::Encoding => Self::Encoding,
            InputCodecErrorV1::Allocation => Self::Allocation,
        }
    }
}

impl From<ProductEvaluationError> for ProductInputRetentionErrorV1 {
    fn from(value: ProductEvaluationError) -> Self {
        Self::Evaluation(value)
    }
}

impl From<ProductInputJournalErrorV1> for ProductInputRetentionErrorV1 {
    fn from(value: ProductInputJournalErrorV1) -> Self {
        match value {
            ProductInputJournalErrorV1::InvalidLimits => Self::InvalidPolicy,
            ProductInputJournalErrorV1::InvalidBinding => Self::Binding("input journal"),
            ProductInputJournalErrorV1::LockUnavailable => Self::Busy,
            ProductInputJournalErrorV1::Capacity => Self::Capacity,
            ProductInputJournalErrorV1::InvalidRecord => Self::Corrupt,
            ProductInputJournalErrorV1::InvalidTransition => {
                Self::Binding("input journal transition")
            }
            ProductInputJournalErrorV1::AnchorNotFound => Self::Rollback,
            ProductInputJournalErrorV1::Conflict | ProductInputJournalErrorV1::Poisoned => {
                Self::Indeterminate
            }
            ProductInputJournalErrorV1::Indeterminate(kind) => Self::IndeterminateIo(kind),
            ProductInputJournalErrorV1::Allocation => Self::Allocation,
            ProductInputJournalErrorV1::Io(error) => Self::Io(error.kind()),
        }
    }
}

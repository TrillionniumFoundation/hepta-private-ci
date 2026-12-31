//! Actual profile observations before the existing deferred currentness read.
//! These values grant no authority. The owner must first invoke its original
//! external verifier, then validate both profile values, then validate the
//! original lease rows and await the existing HIA settlement/recipient ACKs.
use std::num::NonZeroU64;

use super::BeginMode;
use super::Bind;
use super::BoundaryError;
use super::Cancellation;
use super::Cell;
use super::Outcome;
use super::Session;
use super::ffi;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ProfileField {
    JournalMode,
    Synchronous,
}

impl ProfileField {
    fn code(self) -> u32 {
        match self {
            Self::JournalMode => 1,
            Self::Synchronous => 2,
        }
    }
}

#[derive(Debug, Eq, PartialEq)]
pub enum ProfileError {
    Boundary(ProfileField, BoundaryError),
    Native(ProfileField, i32),
    Sqlite(ProfileField, i32),
    Finalize(ProfileField, i32),
    Shape(ProfileField),
    RequiredWalFull {
        journal_mode: Vec<u8>,
        synchronous: i64,
    },
}

/// Both calls retain their actual detached effects, including failure.
/// A journal query/decode error prevents the synchronous query. A successfully
/// read non-WAL value does not: the original verifier reads both before deciding.
#[must_use = "profile observations and their original errors must be retained"]
pub struct ProfileReadback {
    pub journal_mode: Result<Outcome, BoundaryError>,
    pub synchronous: Option<Result<Outcome, BoundaryError>>,
}

fn value(
    observed: &Result<Outcome, BoundaryError>,
    field: ProfileField,
) -> Result<Cell<'_>, ProfileError> {
    let outcome = observed
        .as_ref()
        .map_err(|error| ProfileError::Boundary(field, *error))?;
    if outcome.status != 0 {
        return Err(ProfileError::Native(field, outcome.status));
    }
    let effect = outcome.effect.as_ref().ok_or(ProfileError::Shape(field))?;
    let snapshot = effect
        .snapshot()
        .map_err(|error| ProfileError::Boundary(field, error))?;
    if snapshot.sqlite_rc != 101 {
        return Err(ProfileError::Sqlite(field, snapshot.sqlite_rc));
    }
    if snapshot.finalize_rc != 0 {
        return Err(ProfileError::Finalize(field, snapshot.finalize_rc));
    }
    if snapshot.operation != 10
        || snapshot.statement_id != u64::from(field.code())
        || snapshot.row_count != 1
        || snapshot.prepare_rc != 0
        || snapshot.statement_live != 0
        || snapshot.transaction_active != 0
    {
        return Err(ProfileError::Shape(field));
    }
    let row = outcome.row.as_ref().ok_or(ProfileError::Shape(field))?;
    if row.columns() != 1 {
        return Err(ProfileError::Shape(field));
    }
    row.cell(/*index*/ 0)
        .map_err(|error| ProfileError::Boundary(field, error))
}

impl ProfileReadback {
    pub fn require_wal_full(&self) -> Result<(), ProfileError> {
        let Cell::Text(journal_mode) = value(&self.journal_mode, ProfileField::JournalMode)? else {
            return Err(ProfileError::Shape(ProfileField::JournalMode));
        };
        if std::str::from_utf8(journal_mode).is_err() {
            return Err(ProfileError::Shape(ProfileField::JournalMode));
        }
        let synchronous = self
            .synchronous
            .as_ref()
            .ok_or(ProfileError::Shape(ProfileField::Synchronous))?;
        let Cell::Integer(synchronous) = value(synchronous, ProfileField::Synchronous)? else {
            return Err(ProfileError::Shape(ProfileField::Synchronous));
        };
        if !journal_mode.eq_ignore_ascii_case(b"wal") || synchronous != 2 {
            return Err(ProfileError::RequiredWalFull {
                journal_mode: journal_mode.to_vec(),
                synchronous,
            });
        }
        Ok(())
    }
}

impl<G> Session<G> {
    /// Read the actual connection. An earlier initializer's success is not
    /// accepted in place of either observation. This does not begin a transaction.
    pub fn read_profile(&mut self) -> ProfileReadback {
        let journal_mode = self.profile_query(ProfileField::JournalMode);
        let synchronous = if matches!(
            value(&journal_mode, ProfileField::JournalMode),
            Ok(Cell::Text(bytes)) if std::str::from_utf8(bytes).is_ok()
        ) {
            Some(self.profile_query(ProfileField::Synchronous))
        } else {
            None
        };
        ProfileReadback {
            journal_mode,
            synchronous,
        }
    }

    fn profile_query(&mut self, field: ProfileField) -> Result<Outcome, BoundaryError> {
        for (index, expected) in [7, 1, 2, 10, 4097, u64::MAX].into_iter().enumerate() {
            // SAFETY: the admitted additive interface has a pure scalar probe.
            if unsafe { ffi::hso7_profile_abi_probe(index as u32) } != expected {
                return Err(BoundaryError(-6));
            }
        }
        // SAFETY: effect retains both outputs and the exact owner remains live.
        self.effect(|s, e, out, row| unsafe {
            ffi::hso7_profile_query(s, e, field.code(), out, row)
        })
    }

    /// Invoke only after the original external verifier and successful profile
    /// readback. This is the original DEFERRED currentness transaction; inspect
    /// its SQLite ACK before issuing any query. It does not validate a lease.
    pub fn begin_currentness(
        &mut self,
        operation: NonZeroU64,
        cancel: &Cancellation,
    ) -> Result<Outcome, BoundaryError> {
        self.begin(operation, BeginMode::Deferred, cancel)
    }

    /// Read the original complete chain, retaining the 4097-row sentinel for
    /// Memory's original 4096 bound. Memory must decode and validate every row,
    /// then apply its unchanged current/active checks before settlement.
    pub fn prepare_current_lease_chain(
        &mut self,
        lease_id: &[u8],
    ) -> Result<Outcome, BoundaryError> {
        self.prepare(
            /*statement*/ 1,
            &[Bind::Text(lease_id), Bind::Integer(4097)],
        )
    }
}

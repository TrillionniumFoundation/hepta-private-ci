//! Retain a prepared SQLite transaction through its actual authority boundary.

use std::future::Future;

use codex_hepta_contracts::VerifiedUseTokenWitnessV1;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::DurableFleetAuthorityPortV2;
use crate::DurableFleetError;
use crate::DurableFleetStore;

/// The SQLite writer lock is already held before authority admission. No
/// callback may acquire another connection or wait for a different writer.
pub(crate) struct PreparedFleetCommit {
    pub(crate) transaction: Transaction<'static, Sqlite>,
    pub(crate) binding: AuthorityLeaseBinding,
    pub(crate) operation_id: String,
    pub(crate) subject_id: String,
}

impl DurableFleetStore {
    /// The blocking owner, not the waiting caller, owns the transaction and the
    /// authority mutex. Dropping the caller only drops its join handle: a started
    /// worker continues through the actual local commit and its acknowledgement.
    /// A lost result must be reconciled by the original operation ID.
    pub(crate) async fn commit_authorized<T, F, Work>(
        &self,
        authority: &DurableFleetAuthorityPortV2,
        authority_lease_id: &str,
        expected_authority_revision: u64,
        prepared: PreparedFleetCommit,
        commit: F,
    ) -> Result<T, DurableFleetError>
    where
        T: Send + 'static,
        F: FnOnce(Self, Transaction<'static, Sqlite>, VerifiedUseTokenWitnessV1) -> Work
            + Send
            + 'static,
        Work: Future<Output = Result<T, DurableFleetError>>,
    {
        let runtime = tokio::runtime::Handle::try_current()
            .map_err(|error| DurableFleetError::Unavailable(error.to_string()))?;
        let authority = authority.clone();
        let authority_lease_id = authority_lease_id.to_string();
        let owner = self.clone();
        let operation_id = prepared.operation_id.clone();
        let subject_id = prepared.subject_id.clone();
        let worker = tokio::task::spawn_blocking(move || {
            let (result, _) = authority.with_binding_dispatch(
                &authority_lease_id,
                expected_authority_revision,
                &prepared.binding,
                |witness| {
                    // Only bounded local SQL on the already-owned transaction
                    // runs here. Do not detach, time out, or return this future:
                    // the dispatch mutex must outlive SQLite's commit result.
                    runtime.block_on(commit(owner, prepared.transaction, witness.clone()))
                },
            )?;
            result
        });
        worker
            .await
            .map_err(|_| self.indeterminate(operation_id, subject_id))?
    }
}

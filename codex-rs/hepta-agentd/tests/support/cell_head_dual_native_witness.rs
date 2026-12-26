//! Observe actual SQLite writer exclusion at both original durable commits.
use super::context::*;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use codex_hepta_neuron::*;
use sqlx::SqlitePool;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
#[derive(Clone, Copy, Debug)]
pub enum Hook {
    ObserveOnly,
    RevokeModelAfterOutcomeAck,
    RevokeCurrentAfterOutcomeAck,
}
pub struct WatchedWitness {
    pub original: FileAnchorWitnessStore,
    pub pool: SqlitePool,
    pub checks: Arc<AtomicUsize>,
    pub admin: Arc<AuthorityLeaseRegistry>,
    pub hook: Hook,
}
impl AnchorWitnessStore for WatchedWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.original.current()
    }
    fn compare_and_swap(
        &mut self,
        previous: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        let pool = self.pool.clone();
        let locked = std::thread::spawn(move || -> Result<bool, String> {
            let runtime = tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .map_err(|e| e.to_string())?;
            runtime.block_on(async {
                let mut connection = pool.acquire().await.map_err(|e| e.to_string())?;
                sqlx::query("PRAGMA busy_timeout = 0")
                    .execute(&mut *connection)
                    .await
                    .map_err(|e| e.to_string())?;
                let result = match sqlx::query("BEGIN IMMEDIATE")
                    .execute(&mut *connection)
                    .await
                {
                    Ok(_) => {
                        sqlx::query("ROLLBACK")
                            .execute(&mut *connection)
                            .await
                            .map_err(|e| e.to_string())?;
                        Ok(false)
                    }
                    Err(error)
                        if error
                            .as_database_error()
                            .and_then(sqlx::error::DatabaseError::code)
                            .as_deref()
                            == Some("5") =>
                    {
                        Ok(true)
                    }
                    Err(error) => Err(error.to_string()),
                };
                connection.return_to_pool().await;
                result
            })
        })
        .join()
        .map_err(|_| WitnessStoreError::Indeterminate)?
        .map_err(|_| WitnessStoreError::Indeterminate)?;
        if !locked {
            return Err(WitnessStoreError::Indeterminate);
        }
        self.checks.fetch_add(1, Ordering::SeqCst);
        self.original.compare_and_swap(previous, next)?;
        if next.sequence == 2 {
            match self.hook {
                Hook::ObserveOnly => {}
                Hook::RevokeModelAfterOutcomeAck => {
                    self.admin
                        .revoke(MODEL_LEASE, /*expected_revision*/ 1, [91; 32])
                        .map_err(|_| WitnessStoreError::Indeterminate)?;
                }
                Hook::RevokeCurrentAfterOutcomeAck => {
                    self.admin
                        .revoke(CURRENT_LEASE, /*expected_revision*/ 1, [92; 32])
                        .map_err(|_| WitnessStoreError::Indeterminate)?;
                }
            }
        }
        Ok(())
    }
}

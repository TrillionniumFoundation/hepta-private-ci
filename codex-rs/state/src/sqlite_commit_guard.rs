//! Connection callbacks for an owner-supplied SQLite commit interlock.

use std::sync::Arc;

use sqlx::Connection;
use sqlx::sqlite::SqlitePoolOptions;

pub(super) fn pool_options<F>(commit_allowed: F) -> SqlitePoolOptions
where
    F: Fn() -> bool + Send + Sync + 'static,
{
    let commit_allowed = Arc::new(commit_allowed);
    SqlitePoolOptions::new()
        .max_connections(/*max*/ 5)
        .after_connect(move |connection, _metadata| {
            let commit_allowed = Arc::clone(&commit_allowed);
            Box::pin(async move {
                connection
                    .lock_handle()
                    .await?
                    .set_commit_hook(move || commit_allowed());
                Ok(())
            })
        })
        .before_acquire(|connection, _metadata| {
            Box::pin(async move {
                // A refused commit can roll SQLite back before SQLx processes
                // its queued rollback. Never reuse a stale transaction depth.
                Ok(!connection.is_in_transaction())
            })
        })
}

pub(super) fn coordinated_pool_options<F, C, Fut>(
    commit_allowed: F,
    before_checkout: C,
) -> SqlitePoolOptions
where
    F: Fn() -> bool + Send + Sync + 'static,
    C: Fn() -> Fut + Send + Sync + 'static,
    Fut: std::future::Future<Output = ()> + Send + 'static,
{
    let commit_allowed = Arc::new(commit_allowed);
    let before_checkout = Arc::new(before_checkout);
    let before_reuse = Arc::clone(&before_checkout);
    SqlitePoolOptions::new()
        .max_connections(/*max*/ 5)
        .after_connect(move |connection, _metadata| {
            let commit_allowed = Arc::clone(&commit_allowed);
            let before_checkout = Arc::clone(&before_checkout);
            Box::pin(async move {
                connection
                    .lock_handle()
                    .await?
                    .set_commit_hook(move || commit_allowed());
                before_checkout().await;
                Ok(())
            })
        })
        .before_acquire(move |connection, _metadata| {
            let before_checkout = Arc::clone(&before_reuse);
            Box::pin(async move {
                // Preserve the existing stale-transaction-depth exclusion before
                // coordinating any reused connection.
                if connection.is_in_transaction() {
                    return Ok(false);
                }
                before_checkout().await;
                Ok(true)
            })
        })
}

#[cfg(test)]
#[path = "sqlite_commit_guard_tests.rs"]
mod tests;

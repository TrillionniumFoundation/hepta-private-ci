//! Exercise resource lifetime against SQLite's native destructor, not a Rust wrapper.

use pretty_assertions::assert_eq;
use sqlx::ConnectOptions;
use sqlx::Connection;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteConnectOptions;
use sqlx::sqlite::SqlitePoolOptions;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::sync::Notify;
use tokio::sync::oneshot;

struct NativeCloseMarker(Arc<AtomicBool>);

impl Drop for NativeCloseMarker {
    fn drop(&mut self) {
        self.0.store(/*val*/ true, Ordering::SeqCst);
    }
}

struct LifetimeProbe {
    native_closed: Arc<AtomicBool>,
    dropped: Option<oneshot::Sender<bool>>,
}

impl Drop for LifetimeProbe {
    fn drop(&mut self) {
        if let Some(dropped) = self.dropped.take() {
            let _ = dropped.send(self.native_closed.load(Ordering::SeqCst));
        }
    }
}

fn lifetime_probe() -> (Arc<AtomicBool>, LifetimeProbe, oneshot::Receiver<bool>) {
    let native_closed = Arc::new(AtomicBool::new(/*v*/ false));
    let (dropped, received) = oneshot::channel();
    let probe = LifetimeProbe {
        native_closed: Arc::clone(&native_closed),
        dropped: Some(dropped),
    };
    (native_closed, probe, received)
}

async fn install_native_close_marker(
    connection: &mut SqliteConnection,
    native_closed: Arc<AtomicBool>,
) -> Result<(), sqlx::Error> {
    let marker = NativeCloseMarker(native_closed);
    connection.lock_handle().await?.create_collation(
        "codex_native_close_witness",
        move |left, right| {
            // SQLite owns this callback until its native close destructor runs.
            let _retain_until_native_close = &marker;
            left.cmp(right)
        },
    )
}

#[tokio::test]
async fn sqlite_lifetime_resource_outlives_direct_native_close() -> anyhow::Result<()> {
    let (native_closed, probe, dropped) = lifetime_probe();
    let options = SqliteConnectOptions::new().retain_until_closed(probe);
    let mut connection = options.connect().await?;
    drop(options);
    install_native_close_marker(&mut connection, Arc::clone(&native_closed)).await?;
    assert!(!native_closed.load(Ordering::SeqCst));

    connection.close().await?;
    assert!(tokio::time::timeout(Duration::from_secs(/*secs*/ 5), dropped).await??);
    Ok(())
}

#[tokio::test]
async fn sqlite_lifetime_resource_survives_pool_drop_with_detached_connection() -> anyhow::Result<()>
{
    let (native_closed, probe, dropped) = lifetime_probe();
    let pool = SqlitePoolOptions::new()
        .max_connections(/*max*/ 1)
        .connect_with(SqliteConnectOptions::new().retain_until_closed(probe))
        .await?;
    let mut connection = pool.acquire().await?.detach();
    install_native_close_marker(&mut connection, Arc::clone(&native_closed)).await?;
    drop(pool);
    assert!(!native_closed.load(Ordering::SeqCst));
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT 17")
            .fetch_one(&mut connection)
            .await?,
        17
    );

    drop(connection);
    assert!(tokio::time::timeout(Duration::from_secs(/*secs*/ 5), dropped).await??);
    Ok(())
}

#[tokio::test]
async fn sqlite_lifetime_resource_outlives_cancelled_pool_initialization() -> anyhow::Result<()> {
    let (native_closed, probe, dropped) = lifetime_probe();
    let ready = Arc::new(Notify::new());
    let callback_ready = Arc::clone(&ready);
    let callback_closed = Arc::clone(&native_closed);
    let task = tokio::spawn(async move {
        SqlitePoolOptions::new()
            .max_connections(/*max*/ 1)
            .after_connect(move |connection, _| {
                let ready = Arc::clone(&callback_ready);
                let native_closed = Arc::clone(&callback_closed);
                Box::pin(async move {
                    install_native_close_marker(connection, native_closed).await?;
                    ready.notify_one();
                    std::future::pending::<Result<(), sqlx::Error>>().await
                })
            })
            .connect_with(SqliteConnectOptions::new().retain_until_closed(probe))
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), ready.notified()).await?;
    assert!(!native_closed.load(Ordering::SeqCst));

    task.abort();
    assert!(task.await.is_err_and(|error| error.is_cancelled()));
    assert!(tokio::time::timeout(Duration::from_secs(/*secs*/ 5), dropped).await??);
    Ok(())
}

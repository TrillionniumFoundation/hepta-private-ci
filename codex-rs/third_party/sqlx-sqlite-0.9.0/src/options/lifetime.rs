use super::SqliteConnectOptions;
use std::any::Any;
use std::fmt;
use std::sync::Arc;

#[derive(Clone)]
pub(crate) struct ConnectionLifetimeGuard {
    _retained: Arc<dyn Any + Send + Sync>,
}

impl fmt::Debug for ConnectionLifetimeGuard {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("ConnectionLifetimeGuard")
            .finish_non_exhaustive()
    }
}

impl SqliteConnectOptions {
    /// Retain a resource until every native connection using these options closes.
    ///
    /// Options clones also retain the resource. Each connection owns a clone before
    /// SQLite opens, including when connection initialization is later cancelled.
    /// Resources outlive SQL callbacks and are released only after native close.
    /// If native close fails, they remain retained with the unclosed handle.
    /// This does not call the resource or confer any database access.
    #[must_use]
    pub fn retain_until_closed<T: Send + Sync + 'static>(mut self, retained: T) -> Self {
        self.lifetime_guards.push(ConnectionLifetimeGuard {
            _retained: Arc::new(retained),
        });
        self
    }
}

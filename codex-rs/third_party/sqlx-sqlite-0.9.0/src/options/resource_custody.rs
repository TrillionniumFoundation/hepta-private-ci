//! Retain a caller-owned resource for the actual SQLite handle lifetime.

use super::SqliteConnectOptions;
use crate::error::Error;
use std::fmt;
use std::sync::Arc;
use std::sync::Weak;

#[derive(Clone)]
pub(crate) struct ConnectionResourceCustody(Weak<dyn Send + Sync>);

pub(crate) struct RetainedConnectionResource {
    _resource: Arc<dyn Send + Sync>,
}

impl fmt::Debug for ConnectionResourceCustody {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ConnectionResourceCustody")
            .finish_non_exhaustive()
    }
}

impl ConnectionResourceCustody {
    pub(crate) fn acquire(&self) -> Result<RetainedConnectionResource, Error> {
        let resource = self.0.upgrade().ok_or_else(|| {
            Error::Protocol("SQLite connection resource has been released".to_owned())
        })?;
        Ok(RetainedConnectionResource {
            _resource: resource,
        })
    }
}

impl SqliteConnectOptions {
    /// Retain this exact resource while a connection is being established and
    /// until its SQLite handle closes, even if the awaiting future is dropped.
    ///
    /// Options retain only a weak reference. Cloned options and closed pools
    /// cannot keep the resource alive. Each connection upgrades the reference
    /// before spawning its worker and refuses to connect after it expires.
    /// This supplies resource lifetime only, not permission to use a database.
    pub fn retain_connection_resource<T>(mut self, resource: &Arc<T>) -> Self
    where
        T: Send + Sync + 'static,
    {
        let resource: Arc<dyn Send + Sync> = resource.clone();
        self.resource_custody = Some(ConnectionResourceCustody(Arc::downgrade(&resource)));
        self
    }
}

use crate::AdoptSpec;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
use crate::ProcessDriverError;
use crate::SpawnSpec;

/// A synchronous fence around one bounded process-driver effect.
///
/// Implementations call the closure at most once, only while authorization
/// remains held, and return its exact result. No fallible admission work may
/// follow the closure: a returned process handle must never be discarded by
/// a post-effect authorization failure. Generic methods retain the concrete
/// result type and deliberately do not provide a point-in-time verify API.
pub trait ProcessAdmission: Send + Sync {
    fn dispatch_spawn<T>(
        &self,
        spec: &SpawnSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError>;
    fn dispatch_adopt<T>(
        &self,
        spec: &AdoptSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError>;
    fn dispatch_matrix_spawn<T>(
        &self,
        spec: &MatrixSpawnSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError>;
    fn dispatch_matrix_adopt<T>(
        &self,
        spec: &MatrixAdoptSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError>;
}

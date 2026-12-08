use crate::AdoptSpec;
use crate::Adoption;
use crate::MatrixAdoptSpec;
use crate::MatrixSpawnSpec;
use crate::ProcessAdmission;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::SpawnSpec;
use crate::SpawnedProcess;
use std::sync::Arc;

/// Retains the admission boundary across the actual inner-driver effect.
/// The returned process handle is transferred directly to the Supervisor;
/// admission may not validate or fail after invoking the effect callback.
pub struct AdmissionProcessDriver<D, A> {
    inner: D,
    admission: Option<Arc<A>>,
}

impl<D, A> AdmissionProcessDriver<D, A> {
    pub fn new(inner: D, admission: Arc<A>) -> Self {
        Self {
            inner,
            admission: Some(admission),
        }
    }
    /// Only the preserved legacy daemon entrypoint selects this constructor.
    pub(crate) fn without_fleet(inner: D) -> Self {
        Self {
            inner,
            admission: None,
        }
    }
    pub fn inner(&self) -> &D {
        &self.inner
    }
}

impl<D: ProcessDriver, A: ProcessAdmission> ProcessDriver for AdmissionProcessDriver<D, A> {
    type Process = D::Process;

    fn spawn(
        &mut self,
        spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        let inner = &mut self.inner;
        match &self.admission {
            Some(admission) => admission.dispatch_spawn(spec, || inner.spawn(spec)),
            None => inner.spawn(spec),
        }
    }

    fn adopt(&mut self, spec: &AdoptSpec) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        let inner = &mut self.inner;
        match &self.admission {
            Some(admission) => admission.dispatch_adopt(spec, || inner.adopt(spec)),
            None => inner.adopt(spec),
        }
    }

    fn spawn_matrixd(
        &mut self,
        spec: &MatrixSpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        let inner = &mut self.inner;
        match &self.admission {
            Some(admission) => admission.dispatch_matrix_spawn(spec, || inner.spawn_matrixd(spec)),
            None => inner.spawn_matrixd(spec),
        }
    }

    fn adopt_matrixd(
        &mut self,
        spec: &MatrixAdoptSpec,
    ) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        let inner = &mut self.inner;
        match &self.admission {
            Some(admission) => admission.dispatch_matrix_adopt(spec, || inner.adopt_matrixd(spec)),
            None => inner.adopt_matrixd(spec),
        }
    }
}

#[cfg(test)]
#[path = "admission_driver_tests.rs"]
mod tests;

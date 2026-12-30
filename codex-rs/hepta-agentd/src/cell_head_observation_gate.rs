//! Final real-clock source window check after Cell owner locks and snapshots.
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_neuron::CellExecutionError;
use codex_hepta_neuron::CellUpdateOutcomeV1;
use codex_hepta_neuron::CellUpdatePortV1;
use codex_hepta_neuron::CellUpdateRequestV1;

use super::E;

pub(super) struct SourceWindowPort<'a, P> {
    source: &'a SharedExperienceUseV1,
    port: &'a mut P,
    error: Option<E>,
    invoked: bool,
}

impl<'a, P> SourceWindowPort<'a, P> {
    pub(super) fn new(source: &'a SharedExperienceUseV1, port: &'a mut P) -> Self {
        Self { source, port, error: None, invoked: false }
    }

    pub(super) fn take_error(&mut self) -> Option<E> { self.error.take() }
    pub(super) fn invoked(&self) -> bool { self.invoked }
}

impl<P: CellUpdatePortV1> CellUpdatePortV1 for SourceWindowPort<'_, P> {
    fn propose(&mut self, request: &CellUpdateRequestV1)
        -> Result<CellUpdateOutcomeV1, CellExecutionError>
    {
        // propose_cell_update calls this only after its actual writable-owner
        // and snapshot checks. Their synchronous I/O cannot extend the lease.
        let live = super::now_seconds().and_then(|now| {
            self.source.revalidate_time_window(now).map_err(E::Source)
        });
        if let Err(error) = live {
            self.error = Some(error);
            return Err(CellExecutionError::OwnerUnavailable);
        }
        self.invoked = true;
        self.port.propose(request)
    }
}

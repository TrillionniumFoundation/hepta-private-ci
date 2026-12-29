//! Fault injection confined to tests of the actual runtime-owned admission state.

use super::AgentdState;

#[derive(Clone, Copy, Debug)]
pub(crate) enum MissingRuntimePrerequisite {
    CriticalStores,
    Revocation,
    RequiredPorts,
    AdmissionOpen,
}

pub(crate) fn close_runtime_prerequisite(state: &AgentdState, missing: MissingRuntimePrerequisite) {
    let mut runtime = state.runtime.lock().expect("runtime state");
    let prerequisite = match missing {
        MissingRuntimePrerequisite::CriticalStores => &mut runtime.critical_stores_ready,
        MissingRuntimePrerequisite::Revocation => &mut runtime.revocation_ready,
        MissingRuntimePrerequisite::RequiredPorts => &mut runtime.required_ports_ready,
        MissingRuntimePrerequisite::AdmissionOpen => &mut runtime.admission_open,
    };
    assert!(*prerequisite, "the real startup path must open {missing:?}");
    *prerequisite = false;
}

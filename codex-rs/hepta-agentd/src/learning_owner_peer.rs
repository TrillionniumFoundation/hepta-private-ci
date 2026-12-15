//! Original native evidence-peer descriptor shared by purpose-fixed owner transports.
//! This descriptor grants no transport, signing, storage, or Root authority.

use codex_hepta_types::StableId;

/// Selected by the original host, before transfer of the connected stream and
/// pidfd. Neither a reply nor a model-selected pathname can select this owner.
pub struct LearningIterationEvidencePeerV1 {
    pub pid: u32,
    pub uid: u32,
    pub boot_id: String,
    pub process_start_ticks: u64,
    pub actor_id: StableId,
}

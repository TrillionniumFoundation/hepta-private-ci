#![forbid(unsafe_code)]
use codex_hepta_infer_worker_host::model_worker::GenerationWorkerSessionV1 as Session;

pub fn overlap(session: &mut Session, replacement: Session) -> usize {
    let view = session.observed_path();
    let _ = std::mem::replace(session, replacement);
    view.events().len()
}

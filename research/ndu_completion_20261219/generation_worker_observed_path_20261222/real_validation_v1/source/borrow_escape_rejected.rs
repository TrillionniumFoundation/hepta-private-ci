#![forbid(unsafe_code)]
use codex_hepta_infer_worker_host::model_worker::GenerationWorkerSessionV1 as Session;
use codex_hepta_ndu::GenerationOwnerObservedPathV1;

pub fn escape(session: Session) -> GenerationOwnerObservedPathV1<'static> {
    session.observed_path()
}

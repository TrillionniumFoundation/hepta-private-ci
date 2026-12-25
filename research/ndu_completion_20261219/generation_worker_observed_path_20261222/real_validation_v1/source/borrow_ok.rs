#![forbid(unsafe_code)]
use codex_hepta_infer_worker_host::model_worker::GenerationWorkerSessionV1 as Session;
use codex_hepta_ndu::{GenerationOwnerEventV1, GenerationOwnerObservedPathV1};

pub fn borrowed<'a>(session: &'a Session) -> GenerationOwnerObservedPathV1<'a> {
    session.observed_path()
}

pub fn events<'a>(session: &'a Session) -> &'a [GenerationOwnerEventV1] {
    session.observed_path().events()
}

pub fn mutate_after_last_use(session: &mut Session, replacement: Session) -> usize {
    let view = session.observed_path();
    let count = view.events().len();
    let _ = std::mem::replace(session, replacement);
    count
}

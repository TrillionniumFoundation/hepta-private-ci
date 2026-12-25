#![forbid(unsafe_code)]
use codex_hepta_infer_worker_host::model_worker::GenerationWorkerSessionV1 as Session;

pub fn replace_event(session: &Session) {
    let events = session.observed_path().events();
    events[0] = events[0];
}

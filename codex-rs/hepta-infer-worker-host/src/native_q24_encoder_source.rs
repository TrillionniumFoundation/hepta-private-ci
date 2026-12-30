//! Fresh source-owner reads at the synchronous Encoder/physical-work boundary.
//! The source Store remains a separate authority. Each read uses the original
//! purpose/consumer/workspace/revision receipt; no source lock is invented.
use std::time::{Duration, Instant};
use codex_hepta_memory::CognitiveStore;
use crate::sequence_reader_runtime_v1::unix_ms;
use super::{NativeQ24EncoderErrorV1 as E, NativeQ24EncoderWorkV1, require_live_source};
use super::super::super::NativeReplayTurnV1;

/// A scoped host thread owns the small read-only async executor. This avoids
/// nested block_on/drop-runtime panics and does not rely on the caller runtime
/// making progress while a synchronous SharedEncoderDriver is running.
pub(super) fn revalidate(
    store: &CognitiveStore, replay: &NativeReplayTurnV1,
    deadline: u64, work: &mut NativeQ24EncoderWorkV1,
) -> Result<(), E> {
    let now = unix_ms()?;
    require_live_source(replay, deadline, now)?;
    let started = Instant::now();
    let remaining = Duration::from_millis(deadline - now);
    work.source_owner_checks += 1;
    let result = std::thread::scope(|scope| {
        std::thread::Builder::new().name("hepta-native-source-check".into())
            .spawn_scoped(scope, || {
                let runtime = tokio::runtime::Builder::new_current_thread()
                    .enable_all().build().map_err(E::HostIo)?;
                runtime.block_on(async {
                    let remaining = remaining.checked_sub(started.elapsed())
                        .ok_or(E::Binding("source owner read deadline"))?;
                    tokio::time::timeout(remaining,
                        store.revalidate_shared_experience(replay.source_use()))
                        .await.map_err(|_| E::Binding("source owner read deadline"))??;
                    require_live_source(replay, deadline, unix_ms()?)
                })
            }).map_err(E::HostIo)?
            .join().map_err(|_| E::Binding("source owner check thread failed"))?
    });
    work.source_owner_elapsed_micros = work.source_owner_elapsed_micros.saturating_add(
        u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX));
    result?;
    require_live_source(replay, deadline, unix_ms()?)
}

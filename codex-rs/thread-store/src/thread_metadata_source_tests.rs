use codex_protocol::protocol::SessionSource;
use pretty_assertions::assert_eq;

use super::tests::resume_params;
use super::tests::session_meta;
use super::tests::user_message;
use super::*;

#[test]
fn paginated_resume_preserves_existing_display_source_for_eager_and_lazy_history() {
    for eager in [true, false] {
        let thread_id = ThreadId::new();
        let metadata = codex_state::ThreadMetadataBuilder::new(
            thread_id,
            Default::default(),
            codex_utils_time::Timestamp::now(),
            SessionSource::Custom("stored-display-source".to_string()),
        )
        .build("test-provider");
        let mut meta = session_meta(thread_id);
        meta.meta.history_mode = ThreadHistoryMode::Paginated;
        let history = vec![
            RolloutItem::SessionMeta(meta),
            RolloutItem::EventMsg(EventMsg::UserMessage(user_message("resume preview"))),
        ];
        let mut params = resume_params(thread_id, history.clone());
        if !eager {
            params.history = None;
        }

        let mut sync = ThreadMetadataSync::for_resume(&params, Some(&metadata));
        if !eager {
            // LiveThread loads history after for_resume when it was not supplied.
            sync.record_resume_history(&history);
        }
        let update = sync.take_pending_update().expect("pending metadata update");
        assert_eq!(update.patch.source, None);
        assert_eq!(update.patch.preview.as_deref(), Some("resume preview"));

        // New append facts still use the normal source update path.
        let mut appended = session_meta(thread_id);
        appended.meta.history_mode = ThreadHistoryMode::Paginated;
        appended.meta.source = SessionSource::Custom("new-append-source".to_string());
        let update = sync
            .observe_appended_items(&[RolloutItem::SessionMeta(appended)])
            .expect("appended source update");
        assert_eq!(
            update.patch.source,
            Some(SessionSource::Custom("new-append-source".to_string()))
        );
    }
}

#[test]
fn resume_recovers_canonical_source_without_metadata_and_preserves_legacy_behavior() {
    for (history_mode, existing_metadata) in [
        (ThreadHistoryMode::Paginated, false),
        (ThreadHistoryMode::Legacy, true),
    ] {
        for eager in [true, false] {
            let thread_id = ThreadId::new();
            let metadata = codex_state::ThreadMetadataBuilder::new(
                thread_id,
                Default::default(),
                codex_utils_time::Timestamp::now(),
                SessionSource::Custom("stored-display-source".to_string()),
            )
            .build("test-provider");
            let mut meta = session_meta(thread_id);
            meta.meta.history_mode = history_mode;
            let history = vec![RolloutItem::SessionMeta(meta)];
            let mut params = resume_params(thread_id, history.clone());
            if !eager {
                params.history = None;
            }

            let mut sync =
                ThreadMetadataSync::for_resume(&params, existing_metadata.then_some(&metadata));
            if !eager {
                sync.record_resume_history(&history);
            }
            let update = sync.take_pending_update().expect("pending metadata update");
            assert_eq!(update.patch.source, Some(SessionSource::Exec));
        }
    }
}

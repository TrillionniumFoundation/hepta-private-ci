use pretty_assertions::assert_eq;

use super::*;

#[tokio::test]
async fn bounded_windows_resume_then_revalidate_the_complete_terminal_observation()
-> anyhow::Result<()> {
    let mut replies = stable_replies();
    replies.threads = VecDeque::from([
        history_thread(),
        history_thread(),
        history_thread(),
        history_thread(),
    ]);
    let mut pages = VecDeque::new();
    for index in 0..MAX_RECONCILIATION_PAGES {
        let mut newer = shell();
        newer.id = format!("unrelated-{index}");
        pages.push_back(turn_page(
            vec![newer],
            Some(&format!("cursor-{}", index + 1)),
        ));
    }
    pages.append(&mut replies.turns);
    replies.turns = pages;
    let (bridge, transport) = scripted(replies);
    let next = format!("cursor-{MAX_RECONCILIATION_PAGES}");
    assert_eq!(
        bridge
            .read_persisted_turn_window(&binding(), "persisted-turn", /*cursor*/ None)
            .await?,
        MatrixPersistedTurnWindow::Pending {
            next_cursor: Some(next.clone())
        },
    );
    let mut expected = shell();
    expected.items_view = TurnItemsView::Full;
    expected.items = vec![item("canonical-message", "answer").item];
    assert_eq!(
        bridge
            .read_persisted_turn_window(&binding(), "persisted-turn", Some(&next))
            .await?,
        MatrixPersistedTurnWindow::Complete(Box::new(expected)),
    );
    let replies = transport.0.lock().expect("replies");
    let expected_requests = (0..MAX_RECONCILIATION_PAGES)
        .map(|index| (index != 0).then(|| format!("cursor-{index}")))
        .chain([Some(next.clone()), Some(next)])
        .map(|cursor| ThreadTurnsListParams {
            thread_id: binding().thread_id,
            cursor,
            limit: Some(config().page_size),
            sort_direction: Some(SortDirection::Desc),
            items_view: Some(TurnItemsView::NotLoaded),
        })
        .collect::<Vec<_>>();
    assert_eq!(replies.turn_requests, expected_requests);
    assert_eq!(replies.thread_requests, vec!["canonical-thread"; 4]);
    assert_eq!(replies.item_requests.len(), 2);
    assert!(replies.turns.is_empty() && replies.items.is_empty() && replies.threads.is_empty());
    Ok(())
}

#[tokio::test]
async fn resumed_window_rejects_changed_items_or_terminal_shell() -> anyhow::Result<()> {
    let mut changed_items = stable_replies();
    changed_items.items[1] = item_page(
        vec![item("canonical-message", "changed")],
        /*next*/ None,
    );
    let mut changed_terminal = stable_replies();
    changed_terminal.turns[1].data[0].completed_at = Some(3);
    for replies in [changed_items, changed_terminal] {
        let (bridge, _) = scripted(replies);
        assert!(matches!(
            bridge
                .read_persisted_turn_window(&binding(), "persisted-turn", Some("resume"))
                .await,
            Err(MatrixBridgeError::IncompleteHistory(_))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn progress_rejects_repeated_initial_cursor_and_changed_thread_identity() -> anyhow::Result<()>
{
    let mut replies = stable_replies();
    replies.turns = VecDeque::from([turn_page(vec![], Some("resume"))]);
    let (bridge, _) = scripted(replies);
    assert!(matches!(
        bridge
            .read_persisted_turn_window(&binding(), "persisted-turn", Some("resume"))
            .await,
        Err(MatrixBridgeError::IncompleteHistory(_))
    ));
    let mut replies = stable_replies();
    replies.turns = VecDeque::from([turn_page(vec![], /*next*/ None)]);
    replies.threads[1].thread.id = "different-thread".to_string();
    let (bridge, _) = scripted(replies);
    assert!(matches!(
        bridge
            .read_persisted_turn_window(&binding(), "persisted-turn", Some("resume"))
            .await,
        Err(MatrixBridgeError::Protocol(_))
    ));
    Ok(())
}

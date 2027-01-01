use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::reducer::test_support::ROOT_THREAD_ID;
use crate::reducer::test_support::append_inference_request;
use crate::reducer::test_support::create_started_writer;
use crate::reducer::test_support::message;
use crate::reducer::test_support::start_turn;
use crate::replay_bundle;

#[test]
fn full_snapshot_does_not_reuse_a_fallback_id_again_by_position() -> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let writer = create_started_writer(&temp)?;
    start_turn(&writer, "turn-1")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-1",
        "inference-1",
        vec![message("user", "A"), message("user", "B")],
    )?;
    start_turn(&writer, "turn-2")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-2",
        "inference-2",
        vec![message("user", "B"), message("user", "B")],
    )?;
    start_turn(&writer, "turn-3")?;
    append_inference_request(
        &writer,
        ROOT_THREAD_ID,
        "turn-3",
        "inference-3",
        vec![message("user", "B"), message("user", "B")],
    )?;

    let rollout = replay_bundle(temp.path())?;
    let first = &rollout.inference_calls["inference-1"].request_item_ids;
    let second = &rollout.inference_calls["inference-2"].request_item_ids;
    let third = &rollout.inference_calls["inference-3"].request_item_ids;

    assert_eq!(first.len(), 2);
    assert_eq!(second.len(), 2);
    assert_eq!(second[0], first[1]);
    assert_ne!(second[1], first[0]);
    assert_ne!(second[1], first[1]);
    assert_eq!(third, second);
    assert_eq!(rollout.conversation_items.len(), 3);
    assert_eq!(
        rollout.threads[ROOT_THREAD_ID].conversation_item_ids,
        vec![first[0].clone(), first[1].clone(), second[1].clone()],
    );
    assert_eq!(
        rollout.conversation_items[&second[0]].body,
        rollout.conversation_items[&second[1]].body,
    );
    Ok(())
}

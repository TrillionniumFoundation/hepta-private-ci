//! A scoped wall clock for unit fixtures that already control `Instant`.
//! Filesystem publication, target validation and the original grace stay real.

use std::cell::Cell;
use std::marker::PhantomData;
use std::rc::Rc;
use std::time::Duration;
use std::time::Instant;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;

use crate::ProcessIdentity;
use crate::control::pending::PendingControl;

thread_local! {
    static WALL_CLOCK: Cell<Option<u64>> = const { Cell::new(None) };
}

pub(crate) struct FrozenClock {
    previous: Option<u64>,
    // The override and its reset must stay on the same thread.
    _thread: PhantomData<Rc<()>>,
}

pub(crate) fn freeze_at(unix_ms: u64) -> FrozenClock {
    FrozenClock {
        previous: WALL_CLOCK.with(|clock| clock.replace(Some(unix_ms))),
        _thread: PhantomData,
    }
}

pub(super) fn now() -> Option<u64> {
    WALL_CLOCK.with(Cell::get)
}

impl Drop for FrozenClock {
    fn drop(&mut self) {
        WALL_CLOCK.with(|clock| clock.set(self.previous));
    }
}

#[test]
fn controlled_wall_clock_preserves_the_exact_stop_deadline_and_rollback_guard() -> Result<()> {
    let _clock = freeze_at(/*unix_ms*/ 1_000);
    let dir = tempfile::tempdir()?;
    let agent = AgentId::parse("00000000-0000-4000-8000-000000000001")?;
    let identity = ProcessIdentity::new(/*system_id*/ 41, "controlled-stop-clock")?;
    let instant = Instant::now();
    super::prepare_stop(
        dir.path(),
        &agent,
        /*target_spawn_generation*/ 7,
        &identity,
        /*expected_lifecycle_generation*/ 8,
        Duration::from_millis(/*millis*/ 10),
    )?;
    let original = super::read_control_intent(dir.path())?.expect("prepared Stop");
    assert_eq!(original.requested_unix_ms, 1_000);
    assert_eq!(original.stop_deadline_unix_ms, Some(1_010));
    assert!(matches!(
        super::recover_pending(dir.path(), &agent, /*spawn_generation*/ 7, &identity, instant)?,
        Some(PendingControl::Stop { deadline, .. })
            if deadline == instant + Duration::from_millis(10)
    ));
    {
        let _elapsed = freeze_at(/*unix_ms*/ 1_010);
        assert!(matches!(
            super::recover_pending(dir.path(), &agent, /*spawn_generation*/ 7, &identity, instant)?,
            Some(PendingControl::Stop { deadline, .. }) if deadline == instant
        ));
        assert_eq!(
            super::read_control_intent(dir.path())?,
            Some(original.clone())
        );
    }
    {
        let _rollback = freeze_at(/*unix_ms*/ 999);
        assert!(matches!(
            super::recover_pending(dir.path(), &agent, /*spawn_generation*/ 7, &identity, instant),
            Err(super::DurableControlIntentError::Invalid(message))
                if message.contains("wall-clock rollback")
        ));
    }
    assert_eq!(now(), Some(1_000));
    assert_eq!(super::read_control_intent(dir.path())?, Some(original));
    Ok(())
}

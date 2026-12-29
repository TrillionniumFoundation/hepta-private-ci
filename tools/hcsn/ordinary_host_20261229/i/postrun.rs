
/// Re-read the lifecycle after Replay I/O. Never substitute the pre-append
/// binding if that read fails. The acknowledged write remains recoverable.
fn current_post_run(
    expected: &NativeTerminalRunBindingV1,
    actual: Result<NativeTerminalRunBindingV1, crate::AgentdError>,
) -> Option<NativeTerminalRunBindingV1> {
    actual.ok().filter(|current| current == expected)
}

#[cfg(test)]
mod int02_post_run_091 {
    use super::NativeTerminalRunBindingV1;
    use super::current_post_run;
    use codex_hepta_types::Digest32;

    fn metadata() -> NativeTerminalRunBindingV1 {
        NativeTerminalRunBindingV1 {
            terminal_revision: 7,
            generation: 3,
            authority_epoch: 2,
            fence_digest: Digest32::of_bytes(b"test-only-metadata"),
            deadline_ms: 1_000,
        }
    }

    #[test]
    fn read_failure_never_reuses_prepared_state() {
        let old = metadata();
        let unavailable = crate::AgentdError::Invalid("test-only absent run".into());
        assert!(current_post_run(&old, Err(unavailable)).is_none());
    }

    #[test]
    fn unchanged_metadata_does_not_drop_observation() {
        let old = metadata();
        assert_eq!(current_post_run(&old, Ok(metadata())), Some(old));
    }

    #[test]
    fn each_nonempty_drift_mask_excludes_the_observation() {
        let old = metadata();
        for mask in 1u8..32 {
            let mut new = old.clone();
            if mask & 1 != 0 { new.terminal_revision += 1; }
            if mask & 2 != 0 { new.generation += 1; }
            if mask & 4 != 0 { new.authority_epoch += 1; }
            if mask & 8 != 0 { new.fence_digest = Digest32::of_bytes(b"test-only-different"); }
            if mask & 16 != 0 { new.deadline_ms -= 1; }
            assert!(current_post_run(&old, Ok(new)).is_none());
        }
    }
}

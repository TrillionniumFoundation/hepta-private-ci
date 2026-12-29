
#[cfg(test)]
mod int02_commit_091 {
    use super::CommitPath;
    use super::NativeAppendStageV1 as Stage;
    use super::NativeAppendTraceV1;
    use super::after_checks;
    use super::append_stage;
    use codex_hepta_agentd::NativeObserverTerminalityV1 as Watermark;

    #[test]
    fn no_reply_has_no_observation() {
        let trace = NativeAppendTraceV1::unavailable();
        assert_eq!(trace.stage(), Stage::NoFreshAppendReply);
        assert!(trace.observation().is_none());
    }

    #[test]
    fn postcheck_cannot_collapse_into_clean_ack() {
        let normal = append_stage(CommitPath::Normal, true);
        let changed = append_stage(CommitPath::PostcheckFailed, true);
        assert_eq!(normal, Stage::AcknowledgedAfterChecks);
        assert_eq!(changed, Stage::AcknowledgedPostcheckFailed);
        assert_ne!(normal, changed);
        assert!(after_checks(changed, 1u8).is_none());
    }

    #[test]
    fn unknown_ack_does_not_gain_attribution() {
        let stage = append_stage(CommitPath::Recovered, true);
        assert_eq!(stage, Stage::OtherRecoveredAcknowledgement);
        assert!(after_checks(stage, 1u8).is_none());
    }

    #[test]
    fn unconfirmed_witness_blocks_all_paths() {
        for path in [CommitPath::Normal, CommitPath::Recovered, CommitPath::PostcheckFailed] {
            let stage = append_stage(path, false);
            assert_eq!(stage, Stage::CommittedWitnessUnconfirmed);
            assert!(after_checks(stage, 1u8).is_none());
        }
    }

    #[test]
    fn transport_state_is_distinct_from_signed_watermark() {
        assert_ne!(Stage::LiveObserverPending, Stage::LiveObserverRefused);
        for stage in [Stage::LiveObserverPending, Stage::LiveObserverRefused, Stage::NoFreshAppendReply] {
            assert!(after_checks(stage, Watermark::Terminal).is_none());
        }
    }

    #[test]
    fn transport_ack_does_not_finalize_pending_or_censored() {
        for mark in [Watermark::Pending, Watermark::Censored, Watermark::Terminal] {
            let stage = append_stage(CommitPath::Normal, true);
            assert_eq!(after_checks(stage, mark), Some(mark));
        }
    }
}

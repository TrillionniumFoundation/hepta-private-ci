
    #[test]
    fn idempotent_replay_never_introduces_a_new_observation() {
        use codex_hepta_agentd::NativeAppendDispositionV1::{Appended, IdempotentReplay};
        for path in [CommitPath::Normal, CommitPath::Recovered, CommitPath::PostcheckFailed] {
            for witnessed in [false, true] {
                let stage = append_stage(path, witnessed);
                for mark in [Watermark::Pending, Watermark::Censored, Watermark::Terminal] {
                    assert_eq!(super::fresh_observation(stage, IdempotentReplay, mark), None);
                    let out = super::fresh_observation(stage, Appended, mark);
                    assert_eq!(out.is_some(), witnessed && path == CommitPath::Normal);
                    if let Some(projected) = out {
                        assert_eq!(projected, mark);
                    }
                }
            }
        }
    }

    #[test]
    fn no_reply_preserves_unknown_write_disposition() {
        let trace = NativeAppendTraceV1::unavailable();
        assert_eq!(trace.disposition(), None);
    }

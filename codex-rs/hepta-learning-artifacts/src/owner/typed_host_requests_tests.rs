    use super::*;

    #[test]
    fn shutdown_request_digest_binds_time_and_reason() {
        let request = LearningArtifactShutdownRequestV1 {
            shutdown_id: StableId::new("shutdown".to_owned()).expect("id"),
            reason_digest: Digest32::of_bytes(b"maintenance"),
            requested_at: 10,
        };
        let mut changed = request.clone();
        changed.requested_at += 1;
        assert_ne!(
            digest_learning_artifact_shutdown_request_v1(&request),
            digest_learning_artifact_shutdown_request_v1(&changed)
        );
    }

//! Historical version 23 is a retained Current, not today's version-27 target.

use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn original_current23_preserves_all_records_and_resumes_a_lost_current_ack() {
    for failure in [Failure::None, Failure::LostCurrentAck] {
        let fixture = Fixture::new(
            /*prefix*/ 23,
            LeaseFixture::Active,
            /*corrupt_ledger*/ false,
        )
        .await;
        assert_eq!(fixture.original_ledger.len(), 23);
        assert_eq!(
            fixture.original.head.last_current.schema_digest.as_str(),
            "4241310d3094a566044eb1a2f45ce17fa589663925d67b41b5d88f8010fff61f",
        );
        let original_image = fixture.layout.cognitive_root().join(format!(
            ".hepta-legacy-current-{}.sqlite3",
            fixture.original.head.last_current.state_digest.as_str(),
        ));
        let original_bytes = std::fs::read(&original_image).expect("retained old Current image");
        fixture.peer.fail(failure);
        let result = fixture
            .admit(fixture.original.clone(), /*spawn_generation*/ 7)
            .await;
        let (store, coordinator) = match failure {
            Failure::None => result.expect("complete current transition"),
            Failure::LostCurrentAck => {
                assert!(matches!(
                    result,
                    Err(CognitiveRecoveryError::Indeterminate(_))
                ));
                let current = fixture.peer.receipt();
                assert_eq!(current.head.phase, CognitiveCheckpointPhase::Current);
                assert_ne!(
                    current.head.last_current,
                    fixture.original.head.last_current
                );
                assert!(
                    !fixture
                        .layout
                        .cognitive_root()
                        .join(COGNITIVE_ACTIVE_DB_POINTER)
                        .exists()
                );
                fixture.assert_source_untouched();
                fixture.peer.fail(Failure::None);
                fixture
                    .admit(current, /*spawn_generation*/ 7)
                    .await
                    .expect("exact retained resume")
            }
            _ => unreachable!(),
        };
        fixture.assert_completed(&store).await;
        assert_eq!(
            ledger(&store.pool).await.len(),
            fixture.original_ledger.len() + 4
        );
        assert_eq!(
            std::fs::read(&original_image).expect("old image remains intact"),
            original_bytes
        );
        assert_eq!(
            fixture
                .peer
                .mutation_count(CognitiveCheckpointCommand::PreparePublication),
            1
        );
        assert_eq!(
            fixture
                .peer
                .mutation_count(CognitiveCheckpointCommand::CommitPublication),
            1
        );
        drop(coordinator);
        store.close().await;
    }
}

#[tokio::test]
async fn original_current23_missing_exact_image_cannot_select_the_old_active_file() {
    let fixture = Fixture::new(
        /*prefix*/ 23,
        LeaseFixture::Active,
        /*corrupt_ledger*/ false,
    )
    .await;
    let image = fixture.layout.cognitive_root().join(format!(
        ".hepta-legacy-current-{}.sqlite3",
        fixture.original.head.last_current.state_digest.as_str(),
    ));
    std::fs::remove_file(image).expect("remove only the controlled retained image");
    assert!(
        fixture
            .admit(fixture.original.clone(), /*spawn_generation*/ 7)
            .await
            .is_err()
    );
    assert_eq!(
        fixture
            .peer
            .mutation_count(CognitiveCheckpointCommand::BeginWrites),
        0
    );
    assert_eq!(fixture.peer.receipt(), fixture.original);
    assert!(
        !fixture
            .layout
            .cognitive_root()
            .join(COGNITIVE_ACTIVE_DB_POINTER)
            .exists()
    );
    fixture.assert_source_untouched();
}

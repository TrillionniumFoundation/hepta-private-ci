use super::*;

use pretty_assertions::assert_eq;

#[derive(Clone, Copy, Debug)]
enum SemanticWrite {
    Remember,
    Correct,
    Forget,
}

#[tokio::test]
async fn semantic_rejections_acknowledge_rollback_before_follow_up_mutation()
-> Result<(), Box<dyn std::error::Error>> {
    for operation in [
        SemanticWrite::Remember,
        SemanticWrite::Correct,
        SemanticWrite::Forget,
    ] {
        let temp = TempDir::new()?;
        let verifier: Arc<dyn ProductionAuthorityVerifier> =
            Arc::new(TestVerifier(Arc::new(AtomicBool::new(/*v*/ false))));
        let writer = open(
            &temp,
            authority(/*generation*/ 1),
            verifier,
            "settlement-owner",
            /*generation*/ 1,
        )
        .await;
        let store = writer.store().clone();
        let capability = writer.cognitive_mutation_capability()?;
        let (access, source, draft, facts) = drafts();
        let seed = capability
            .remember_with_kg(&access, &source, &draft, &facts)
            .await?;
        let before = writer.recovery_anchor().await?;
        let later_source = SourceDraft {
            event_key: format!("settlement-{operation:?}"),
            content: match operation {
                SemanticWrite::Remember | SemanticWrite::Correct => source.content.clone(),
                SemanticWrite::Forget => b"explicit forget".to_vec(),
            },
            observed_at_unix_seconds: source.observed_at_unix_seconds + 1,
            ..source.clone()
        };
        let mut later_revision = draft.revision.clone();
        later_revision.valid_from_unix_seconds += 1;
        let duplicate_draft = MemoryDraft {
            revision: later_revision.clone(),
            ..draft.clone()
        };
        let forgotten = ForgetMemoryDraft {
            scope: CognitiveScope::AgentPrivate,
            reason: "explicit forget".to_string(),
            valid_from_unix_seconds: source.observed_at_unix_seconds + 1,
            citations: Vec::new(),
        };
        let rejected = match operation {
            SemanticWrite::Remember => {
                capability
                    .remember_with_kg(&access, &later_source, &duplicate_draft, &facts)
                    .await
            }
            SemanticWrite::Correct => {
                capability
                    .correct_with_kg(
                        &access,
                        &seed.write.memory.id.memory_id,
                        /*expected_revision*/ 2,
                        &later_source,
                        &later_revision,
                        &facts,
                    )
                    .await
            }
            SemanticWrite::Forget => {
                capability
                    .forget_with_kg(
                        &access,
                        &seed.write.memory.id.memory_id,
                        /*expected_revision*/ 2,
                        &later_source,
                        &forgotten,
                    )
                    .await
            }
        };
        assert!(
            matches!(
                &rejected,
                Err(ProductionCognitiveMutationError::Store(
                    CognitiveStoreError::Conflict(_)
                ))
            ),
            "expected the intended {operation:?} domain conflict, got {rejected:?}"
        );
        assert!(
            store.commit_gate.commit_allowed(),
            "acknowledged {operation:?} rollback"
        );
        assert_eq!(
            writer.recovery_anchor().await?,
            before,
            "rejected {operation:?} must not publish source or outbox rows"
        );

        let later_draft = MemoryDraft {
            stable_key: "later-memory".to_string(),
            ..duplicate_draft
        };
        let committed = match operation {
            SemanticWrite::Remember => {
                capability
                    .remember_with_kg(&access, &later_source, &later_draft, &facts)
                    .await?
            }
            SemanticWrite::Correct => {
                capability
                    .correct_with_kg(
                        &access,
                        &seed.write.memory.id.memory_id,
                        /*expected_revision*/ 1,
                        &later_source,
                        &later_revision,
                        &facts,
                    )
                    .await?
            }
            SemanticWrite::Forget => {
                capability
                    .forget_with_kg(
                        &access,
                        &seed.write.memory.id.memory_id,
                        /*expected_revision*/ 1,
                        &later_source,
                        &forgotten,
                    )
                    .await?
            }
        };
        committed.validate()?;
        assert!(store.commit_gate.commit_allowed());
        assert_ne!(writer.recovery_anchor().await?, before);
        drop(capability);
        drop(writer);
        store.close().await;
    }
    Ok(())
}

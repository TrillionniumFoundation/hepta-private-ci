use super::*;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn canonical_windows_root_reads_retained_cold_image_without_mutating_source()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(198);
    let (store, access, _) = seeded(&temp, &owner).await;
    let anchor = store.recovery_anchor().await?;
    let expected = store
        .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, 200)
        .await?;
    let canonical_fleet = temp.path().join("fleet").canonicalize()?;
    let canonical_layout = HeptaFleetRoot::parse(canonical_fleet)?
        .layout()
        .agent(&owner);
    let normalized_root =
        AbsolutePathBuf::try_from(canonical_layout.cognitive_root().to_path_buf())?;
    assert_ne!(canonical_layout.cognitive_root(), normalized_root.as_path());
    store.pool.close().await;
    let before = capture_recovery_tree(canonical_layout.cognitive_root());

    let recovered = CognitiveStore::open_read_only_recovery(
        &canonical_layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
    )
    .await?;
    assert_eq!(recovered.anchor(), &anchor);
    assert_eq!(
        recovered
            .lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, 200)
            .await?,
        expected
    );
    assert_eq!(
        capture_recovery_tree(canonical_layout.cognitive_root()),
        before
    );
    let stranger = CognitiveAccess::agent_private(agent_id(199));
    assert!(matches!(
        recovered
            .lane_c_snapshot(&stranger, &CognitiveScope::AgentPrivate, 200)
            .await,
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    Ok(())
}

#[tokio::test]
async fn canonical_windows_root_recovers_and_reopens_the_original_generation_path()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = TempDir::new()?;
    let owner = agent_id(200);
    let (store, _, _) = seeded(&temp, &owner).await;
    let anchor = store.recovery_anchor().await?;
    let canonical_fleet = temp.path().join("fleet").canonicalize()?;
    let canonical_layout = HeptaFleetRoot::parse(canonical_fleet)?
        .layout()
        .agent(&owner);
    let normalized_root =
        AbsolutePathBuf::try_from(canonical_layout.cognitive_root().to_path_buf())?;
    assert_ne!(canonical_layout.cognitive_root(), normalized_root.as_path());
    let source_path = store.path().to_path_buf();
    store.close().await;
    let source_bytes = std::fs::read(&source_path)?;

    let recovered = CognitiveStore::open_with_recovery(
        &canonical_layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
        &recovery_authority(&owner),
        &RecoveryVerifier,
    )
    .await?;
    assert_eq!(recovered.recovery_anchor().await?, anchor);
    assert_eq!(
        recovered.path().parent(),
        Some(canonical_layout.cognitive_root())
    );
    let recovered_path = recovered.path().to_path_buf();
    assert_eq!(recovered_path.canonicalize()?, recovered_path);
    assert_ne!(recovered_path, source_path);
    assert_eq!(std::fs::read(&source_path)?, source_bytes);
    recovered.close().await;

    let reopened = CognitiveStore::open(&canonical_layout).await?;
    assert_eq!(reopened.path(), recovered_path.as_path());
    assert_eq!(reopened.recovery_anchor().await?, anchor);
    reopened.close().await;
    Ok(())
}

#[tokio::test]
async fn exact_current_cut_recovers_both_native_and_verbatim_root_spellings() {
    for use_verbatim in [false, true] {
        let temp = TempDir::new().expect("temp dir");
        let owner = agent_id(232);
        let (store, _, _) = seeded(&temp, &owner).await;
        let anchor = store
            .recovery_anchor()
            .await
            .expect("trusted current witness");
        store.pool.close().await;
        drop(store);

        let native = AbsolutePathBuf::from_absolute_path(temp.path())
            .expect("absolute owned temporary root")
            .canonicalize()
            .expect("native temporary root")
            .join("fleet");
        let verbatim = native.as_path().canonicalize().expect("verbatim fleet");
        assert_ne!(native.as_path().as_os_str(), verbatim.as_os_str());
        let root = if use_verbatim {
            verbatim
        } else {
            native.as_path().to_path_buf()
        };
        let layout = HeptaFleetRoot::parse(root)
            .expect("owned fleet spelling")
            .layout()
            .agent(&owner);
        let recovered = CognitiveStore::open_with_recovery(
            &layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(&anchor),
            &recovery_authority(&owner),
            &RecoveryVerifier,
        )
        .await
        .expect("original retained recovery admission");
        assert_eq!(
            recovered
                .recovery_anchor()
                .await
                .expect("recovered current witness"),
            anchor
        );
        recovered.pool.close().await;
        drop(recovered);
    }
}

//! Ancestor Artifact withdrawal is independent from all three source policies.
use super::*;
pub async fn qualify(case: &str, gen3: bool) -> TestResult {
    let mut r = gen4_reuse::create(case, false).await?;
    gen4_reuse::read(&mut r, "gen4-clean-before-artifact-veto").await?;
    let f = &mut r.f;
    let before = [
        f.c.memory.memory.current_anchor().await?,
        f.c.fresh.memory.current_anchor().await?,
        f.third.memory.current_anchor().await?,
    ];
    let now = f.c.memory.clock.now_unix_ms()? / 1000;
    if gen3 {
        let dataset = f.c.training.request.dataset_digest;
        f.c.publisher
            .withdraw_selected_dataset(&mut f.c.owner, dataset, now)?;
    } else {
        f.c.publisher.withdraw_parent(&mut f.c.owner, now)?;
    }
    let mut model_entered = false;
    let value = with_current_cell_head_three_source_authority_v1(
        &f.origin,
        &r.request,
        gen4_reuse::owners(
            &f.c.memory,
            &f.c.fresh,
            &f.third,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
        ),
        memory::replay_budget(),
        |entry| -> Result<(), CellHeadPublicationErrorV1> {
            let completed = CompletedCellHeadThreeSourceAuthorityV1::read_completed_for_current(
                &mut f.training.journal,
                &f.training.request,
                f.pins.clone(),
                entry,
                &f.c.owner,
                &f.c.baseline,
                f.c.memory.clock.as_ref(),
            )?;
            let published = completed.read_current_publication(
                entry,
                &f.c.owner,
                &f.publication,
                f.c.memory.clock.as_ref(),
            )?;
            let manifest = &f.publication.admission.validated_manifest.manifest;
            let mut shadow = published.load_shadow(
                entry,
                &f.c.owner,
                File::open(
                    f.c.publisher
                        .snapshot_path(&f.c.owner, now)
                        .map_err(|_| CellHeadPublicationErrorV1::Binding("snapshot"))?,
                )?,
                File::open(f.c.publisher.root.join("payloads").join(format!(
                    "{}-{}.bin",
                    manifest.artifact_id, manifest.bytes_digest
                )))?,
                f.c.memory.clock.as_ref(),
            )?;
            let read = CellHeadParentReadRequestV1 {
                artifact_digest: shadow.binding().spec.artifact_digest,
                binding_digest: shadow.binding().binding_digest,
                successor_work_digest: r.request.successor_work_digest,
            };
            shadow.with_parent(
                entry,
                &f.c.owner,
                f.c.memory.clock.as_ref(),
                &read,
                |v| boundary::persist(&f.c.root, "gen4-should-not-enter-withdrawn", v),
                |_| {
                    model_entered = true;
                },
            )?;
            Ok(())
        },
    )
    .await?;
    let metadata_entered = value.callback_entered;
    let denied = boundary::triple(&f.c.root, "gen4-independent-artifact-veto", value)?;
    save(
        &f.c.root,
        "gen4-artifact-veto-refusal.json",
        &json!({
            "error":format!("{:?}",denied.as_ref().err()),"ancestor":if gen3 {"gen3"} else {"gen1"},
            "metadata_callback_entered":metadata_entered,"model_parent_callback_entered":model_entered
        }),
    )?;
    assert!(metadata_entered);
    assert!(!model_entered);
    assert!(matches!(
        denied,
        Err(CellHeadPublicationErrorV1::Manifest(
            ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert_eq!(
        [
            f.c.memory.memory.current_anchor().await?,
            f.c.fresh.memory.current_anchor().await?,
            f.third.memory.current_anchor().await?
        ],
        before
    );
    gen4_reuse::finish(
        r,
        if gen3 {
            "gen3-artifact-veto"
        } else {
            "gen1-artifact-veto"
        },
    )
    .await
}

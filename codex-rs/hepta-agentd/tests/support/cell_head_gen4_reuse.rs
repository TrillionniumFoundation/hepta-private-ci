//! Current A/B/C grants and original journal/ACK readback after gen4 publication.
use super::*;
pub struct Ready {
    pub f: gen4_fit::Created,
    pub request: CellHeadSourceAuthorityUseRequestV1,
    pub leases: [CellHeadThreeSourceAuthorityLeaseV1; 3],
    pub bindings: [AuthorityLeaseBinding; 3],
}
pub fn owners<'a>(
    a: &'a memory::Memory,
    b: &'a memory::Memory,
    c: &'a memory::Memory,
    leases: [&'a CellHeadThreeSourceAuthorityLeaseV1; 3],
) -> [CellHeadThreeSourceAuthorityOwnerV1<'a>; 3] {
    [
        CellHeadThreeSourceAuthorityOwnerV1 {
            owner: &a.memory,
            lease: leases[0],
        },
        CellHeadThreeSourceAuthorityOwnerV1 {
            owner: &b.memory,
            lease: leases[1],
        },
        CellHeadThreeSourceAuthorityOwnerV1 {
            owner: &c.memory,
            lease: leases[2],
        },
    ]
}
pub async fn create(case: &str, expired: bool) -> TestResult<Ready> {
    let mut f = gen4_fit::create(case, expired).await?;
    if expired {
        boundary::expire(&f.third, "new-c").await?;
    }
    let request = CellHeadSourceAuthorityUseRequestV1 {
        consumer_agent: f.c.request.consumer_agent.clone(),
        consumer_workspace: f.c.request.consumer_workspace.clone(),
        successor_work_digest: d("gen4-parent-observation-no-gen5-fit"),
        required_current_head: f.head,
    };
    let preview = f
        .preview
        .take()
        .ok_or("actual three-source observation absent")?;
    let bindings = cell_head_three_source_authority_use_bindings_v1(&preview, &request)?;
    let memory = [&f.c.memory, &f.c.fresh, &f.third];
    for (i, m) in memory.into_iter().enumerate() {
        successor::issue(
            &m.admin,
            m.clock.as_ref(),
            &format!("gen4-current-source-{i}"),
            bindings[i].clone(),
            120_000,
        )?;
    }
    let leases = [
        CellHeadThreeSourceAuthorityLeaseV1::new(id("gen4-current-source-0"), 1)?,
        CellHeadThreeSourceAuthorityLeaseV1::new(id("gen4-current-source-1"), 1)?,
        CellHeadThreeSourceAuthorityLeaseV1::new(id("gen4-current-source-2"), 1)?,
    ];
    drop(preview);
    save(
        &f.c.root,
        "gen4-new-current-purposes.json",
        &json!({
            "operation_class":bindings[0].operation_class,"distinct_registries":3,
            "old_a_replay_expired":true,"old_b_replay_expired":f.expired_b,"old_c_replay_expired":expired,
            "old_replay_renewed":false,"preview_dropped":true,"current_head":request.required_current_head.to_string()
        }),
    )?;
    Ok(Ready {
        f,
        request,
        leases,
        bindings,
    })
}
pub async fn read(r: &mut Ready, label: &str) -> TestResult {
    let f = &mut r.f;
    let value = with_current_cell_head_three_source_authority_v1(
        &f.origin,
        &r.request,
        owners(
            &f.c.memory,
            &f.c.fresh,
            &f.third,
            [&r.leases[0], &r.leases[1], &r.leases[2]],
        ),
        memory::replay_budget(),
        |entry| -> TestResult<_> {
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
            let now = f.c.memory.clock.now_unix_ms()? / 1000;
            let mut shadow = published.load_shadow(
                entry,
                &f.c.owner,
                File::open(f.c.publisher.snapshot_path(&f.c.owner, now)?)?,
                File::open(f.c.publisher.root.join("payloads").join(format!(
                    "{}-{}.bin",
                    manifest.artifact_id, manifest.bytes_digest
                )))?,
                f.c.memory.clock.as_ref(),
            )?;
            let request = CellHeadParentReadRequestV1 {
                artifact_digest: shadow.binding().spec.artifact_digest,
                binding_digest: shadow.binding().binding_digest,
                successor_work_digest: r.request.successor_work_digest,
            };
            Ok(shadow.with_parent(
                entry,
                &f.c.owner,
                f.c.memory.clock.as_ref(),
                &request,
                |v| boundary::persist(&f.c.root, label, v),
                |parent| {
                    assert_eq!(parent.artifact().head().generation().get(), 4);
                    parent.artifact().to_bytes()
                },
            )?)
        },
    )
    .await?;
    let attempt = boundary::triple(&f.c.root, label, value)??;
    save(
        &f.c.root,
        &format!("{label}-artifact-boundary.json"),
        &json!({
            "source":format!("{:?}",attempt.source_postcheck),"artifact":format!("{:?}",attempt.artifact_postcheck),
            "authority":format!("{:?}",attempt.authority),"candidate_adopted":attempt.candidate_adopted
        }),
    )?;
    attempt.source_postcheck?;
    attempt.artifact_postcheck?;
    assert_eq!(attempt.outcome?, f.candidate);
    assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
    assert!(!attempt.candidate_adopted);
    Ok(())
}
pub async fn finish(r: Ready, scope: &str) -> TestResult {
    let f = r.f;
    assert_eq!(
        std::fs::read(f.c.root.join("fit.journal"))?,
        f.c.old_journal
    );
    assert_eq!(
        std::fs::read(f.c.root.join("independent-control-domain/fit.witness"))?,
        f.c.old_witness
    );
    save(
        &f.c.root,
        "gen4-summary.json",
        &json!({
            "case":scope,"source_domains":3,"actual_fits":3,"actual_publication_requests":4,
            "gen4_fresh_fit":true,"provider_calls":0,"generation":4,
            "original_artifact_owner_reopened":true,"original_c_journal_reopened":true,
            "all_original_memory_owners_retained":true,"full_process_cold":false,
            "gen5_fit":false,"arbitrary_recursive_lineage":false,"independent_evaluation":false,
            "adoption":false,"pouw":false,"settlement":false,"same_authored_numeric_family":true
        }),
    )?;
    f.c.memory.memory.close().await;
    f.c.fresh.memory.close().await;
    f.third.memory.close().await;
    Ok(())
}

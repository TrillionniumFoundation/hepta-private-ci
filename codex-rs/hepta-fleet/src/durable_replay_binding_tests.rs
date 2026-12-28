use super::*;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn original_renewal_readback_binds_the_entire_request_after_later_mutation_and_revocation()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::open(Mutation::Renew).await?;
    let original = fixture.start().await??;
    fixture
        .registry
        .revoke("boundary", /*expected_revision*/ 1, [6; 32])?;
    let next = fixture
        .store
        .allocation_grant(&fixture.grant.allocation_id)
        .await?
        .ok_or("grant")?;
    put_lease(
        &fixture.registry,
        "later",
        FleetAuthorityPort::binding_for_renew(&next, /*expires_at_ms*/ 7_800)?,
    )?;
    fixture
        .store
        .mutate_lease_authorized(
            &fixture.authority,
            "later",
            /*expected_authority_revision*/ 1,
            &next,
            DurableLeaseDispositionV1::Renew {
                expires_at_ms: 7_800,
            },
        )
        .await?;
    let current = fixture
        .store
        .allocation_grant(&fixture.grant.allocation_id)
        .await?;
    assert_eq!(fixture.start().await??, original);
    assert_eq!(
        fixture
            .store
            .mutate_lease_authorized(
                &fixture.authority,
                "boundary",
                /*expected_authority_revision*/ 1,
                &fixture.grant,
                DurableLeaseDispositionV1::Renew {
                    expires_at_ms: 7_400
                },
            )
            .await,
        Err(DurableFleetError::Conflict(fixture.operation_id.clone()))
    );

    let substitutions: [fn(&mut AllocationGrant); 14] = [
        |grant| grant.request_id.push_str("-other"),
        |grant| grant.principal_id.push_str("-other"),
        |grant| grant.host_id.push_str("-other"),
        |grant| grant.failure_domain_id.push_str("-other"),
        |grant| grant.host_generation += 1,
        |grant| grant.authority_epoch += 1,
        |grant| grant.expires_at_ms += 1,
        |grant| grant.semantic_digest = "b".repeat(64),
        |grant| grant.resources.cpu_millis += 1,
        |grant| grant.resources.memory_bytes += 1,
        |grant| grant.resources.accelerator_millis += 1,
        |grant| grant.resources.concurrent_turns += 1,
        |grant| grant.resources.tool_processes += 1,
        |grant| grant.resources.turn_queue_slots += 1,
    ];
    for substitute in substitutions {
        let mut request = fixture.grant.clone();
        substitute(&mut request);
        assert_eq!(
            fixture
                .store
                .mutate_lease_authorized(
                    &fixture.authority,
                    "boundary",
                    /*expected_authority_revision*/ 1,
                    &request,
                    DurableLeaseDispositionV1::Renew {
                        expires_at_ms: 7_500
                    },
                )
                .await,
            Err(DurableFleetError::Conflict(fixture.operation_id.clone()))
        );
    }
    let mut retired_input = fixture.grant.clone();
    retired_input.revoked = true;
    assert_eq!(
        fixture
            .store
            .mutate_lease_authorized(
                &fixture.authority,
                "boundary",
                /*expected_authority_revision*/ 1,
                &retired_input,
                DurableLeaseDispositionV1::Renew {
                    expires_at_ms: 7_500
                },
            )
            .await,
        Err(DurableFleetError::Invalid(
            "invalid allocation generation or state".into()
        ))
    );
    assert_eq!(
        fixture
            .store
            .operation_receipt(&fixture.operation_id)
            .await?,
        Some(original)
    );
    assert_eq!(
        fixture
            .store
            .allocation_grant(&fixture.grant.allocation_id)
            .await?,
        current
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn original_revoke_readback_survives_grant_retirement_without_accepting_another_scope()
-> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::open(Mutation::Revoke).await?;
    let original = fixture.start().await??;
    fixture
        .registry
        .revoke("boundary", /*expected_revision*/ 1, [5; 32])?;
    assert_eq!(
        fixture
            .store
            .allocation_grant(&fixture.grant.allocation_id)
            .await?,
        None
    );
    assert_eq!(fixture.start().await??, original);
    let mut changed = fixture.grant.clone();
    changed.resources.turn_queue_slots += 1;
    assert_eq!(
        fixture
            .store
            .mutate_lease_authorized(
                &fixture.authority,
                "boundary",
                /*expected_authority_revision*/ 1,
                &changed,
                DurableLeaseDispositionV1::Revoke,
            )
            .await,
        Err(DurableFleetError::Conflict(fixture.operation_id.clone()))
    );
    assert_eq!(
        fixture
            .store
            .operation_receipt(&fixture.operation_id)
            .await?,
        Some(original)
    );
    assert_eq!(
        fixture
            .store
            .allocation_grant(&fixture.grant.allocation_id)
            .await?,
        None
    );
    fixture.store.close().await;
    Ok(())
}

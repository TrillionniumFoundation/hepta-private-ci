//! Actual owner composition controls. All identities and pending outcomes are fixtures.
use std::time::Duration;

use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::AuthorityPosture;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use serde_json::json;

#[path = "direct_pair_owner_fixture.rs"]
mod fixture;
#[path = "direct_pair_owner_lifecycle_tests.rs"]
mod lifecycle;
#[path = "direct_pair_owner_test_support.rs"]
pub(super) mod pair;
#[path = "direct_pair_owner_rotation_test_support.rs"]
mod rotation;
use super::support::id;
use fixture::Selection;
use fixture::Setup;
use pair::TestResult;

fn data(
    setup: &mut Setup,
    host: &crate::AgentdDirectPairMemoryHostV1,
) -> TestResult<(
    DirectPairPlanV1,
    DirectPairOriginalV1,
    DirectPairAttestationsV1,
)> {
    let plan = pair::plan(host);
    let original = pair::original(&plan, crate::authbus_ingress::now_ms()? / 1_000);
    let evidence = pair::attest(&plan, &original, |role, payload| {
        Ok(setup.fixture.signing.sign(role, payload))
    })?;
    setup.trace.record(
        "original-validation-inputs",
        pair::original_input_readback(&plan, &original, &evidence)?,
    )?;
    Ok((plan, original, evidence))
}

#[tokio::test]
async fn o01_actual_runtime_borrows_current_writer_with_explicit_dual_clock() -> TestResult<()> {
    let mut setup = Setup::new("O01", Selection::Configured).await?;
    let host = setup.open().await?;
    let source = host.input_for_task(&id("owner-task")).await?;
    assert_eq!(source, setup.source.memory().content.as_bytes());
    let (plan, original, signed) = data(&mut setup, &host)?;
    setup
        .trace
        .record("admit-request", json!({"plan":plan.digest().to_string()}))?;
    let current = host
        .admit(
            &plan,
            pair::artifacts(),
            &signed.generator_plan,
            &signed.evaluator_plan,
        )
        .await?;
    assert_eq!(
        current.verification_time.evidence_unit(),
        DirectPairEvidenceClockUnitV1::AgentdUnixMilliseconds
    );
    assert_eq!(
        current.finished_at_unix_seconds,
        current.verification_time.observation_unix_seconds()
    );
    assert_eq!(
        current.finished_at_unix_seconds,
        current.verification_time.evidence_at() / 1_000
    );
    let distribution = setup
        .fixture
        .learning
        .with_writer(|writer| writer.trust_distribution_digest())?;
    assert_eq!(current.trust_distribution_digest, distribution);
    let compared = pair::compare(&host, &plan, &original, &signed)?;
    let current = host.revalidate_after_comparison(&compared).await?;
    let result = compared.readback();
    assert_eq!(
        result.usability,
        DirectPairUsabilityV1::MissingQualityAndCost
    );
    assert_eq!(result.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((result.observed_pairs, result.missing_pairs), (0, 1));
    assert!(
        result.components.is_empty()
            && !result.production_reward_authorized
            && !result.end_to_end_cost_complete
            && !result.full_lifecycle_net_utility_established
    );
    assert_eq!(
        setup
            .fixture
            .learning
            .with_writer(|writer| writer.snapshot())??
            .records()
            .len(),
        0
    );
    setup.trace.record(
        "pending-comparison-final",
        json!({
            "plan":plan.digest().to_string(), "original":result.original_digest.to_string(),
            "source_binding":current.source_use_binding.to_string(),
            "trust_distribution":current.trust_distribution_digest.to_string(),
            "observation_seconds":current.finished_at_unix_seconds,
            "evidence_milliseconds":current.verification_time.evidence_at(),
            "physical_parent":"NotStarted","physical_candidate":"NotStarted",
            "usability":"MissingQualityAndCost","learning_records":0,
        }),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o02_seconds_milliseconds_interchange_is_refused() -> TestResult<()> {
    let mut setup = Setup::new("O02", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, signed) = data(&mut setup, &host)?;
    let now_ms = crate::authbus_ingress::now_ms()?;
    let compatibility = setup.fixture.learning.with_writer(|writer| {
        writer.with_activated_trust(|trust| {
            verify_direct_pair_observations_v1(
                &plan,
                pair::artifacts(),
                &original,
                &signed,
                trust,
                now_ms / 1_000,
            )
        })
    })?;
    assert!(
        compatibility.is_err(),
        "native millisecond grants cannot be read as second grants"
    );
    pair::compare(&host, &plan, &original, &signed)?;
    let mut milliseconds_as_observation = original.clone();
    milliseconds_as_observation.observed_at = now_ms;
    let wrong_observation = pair::attest(&plan, &milliseconds_as_observation, |role, payload| {
        Ok(setup.fixture.signing.sign(role, payload))
    })?;
    setup.trace.record(
        "negative-millisecond-observation-inputs",
        pair::original_input_readback(&plan, &milliseconds_as_observation, &wrong_observation)?,
    )?;
    assert!(
        pair::compare(
            &host,
            &plan,
            &milliseconds_as_observation,
            &wrong_observation
        )
        .is_err()
    );
    let mut seconds_as_evidence = signed.clone();
    for (evidence, seed) in [
        (&mut seconds_as_evidence.generator_plan, 11),
        (&mut seconds_as_evidence.evaluator_plan, 33),
        (&mut seconds_as_evidence.observer_outcomes, 22),
    ] {
        evidence.issued_at = now_ms / 1_000 - 1;
        evidence.expires_at = now_ms / 1_000 + 30;
        evidence.signature = SigningKey::from_bytes(&[seed; 32])
            .sign(&evidence.signing_bytes())
            .to_bytes();
    }
    setup.trace.record(
        "negative-second-evidence-inputs",
        pair::original_input_readback(&plan, &original, &seconds_as_evidence)?,
    )?;
    assert!(pair::compare(&host, &plan, &original, &seconds_as_evidence).is_err());
    setup.trace.record(
        "interchanges-refused",
        json!({
            "actual_native_ms":now_ms,"derived_observation_seconds":now_ms/1_000,
            "signed_fields_rewritten_only_in_negative_fixture":true,
            "old_seconds_entry_native_evidence":"refused",
            "millisecond_observation":"refused","second_evidence_native_owner":"refused",
        }),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o03_expiry_is_rechecked_before_admission_and_after_comparison() -> TestResult<()> {
    let mut setup = Setup::new("O03", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, mut signed) = data(&mut setup, &host)?;
    let payload = direct_pair_plan_signing_payload_v1(&plan)?;
    let expired = setup.fixture.signing.sign_until(
        LearningEvidenceRoleV1::Generator,
        &payload,
        crate::authbus_ingress::now_ms()? - 1,
    );
    setup.trace.record("expired-generator-input", json!({
        "original_signing_bytes": expired.signing_bytes(), "original_signature": expired.signature.to_vec(),
    }))?;
    assert!(
        host.admit(&plan, pair::artifacts(), &expired, &signed.evaluator_plan)
            .await
            .is_err()
    );
    let expires_at_ms = crate::authbus_ingress::now_ms()?
        .checked_add(200)
        .ok_or("expiry overflow")?;
    signed.observer_outcomes = setup.fixture.signing.sign_until(
        LearningEvidenceRoleV1::Observer,
        &direct_pair_observer_signing_payload_v1(&original)?,
        expires_at_ms,
    );
    setup.trace.record(
        "bounded-expiry-inputs",
        pair::original_input_readback(&plan, &original, &signed)?,
    )?;
    let compared = pair::compare(&host, &plan, &original, &signed)?;
    setup.trace.record(
        "comparison-before-expiry",
        json!({"expires_at_ms":expires_at_ms,"fixed_wait_ms":225}),
    )?;
    tokio::time::sleep(Duration::from_millis(225)).await;
    let after_ms = crate::authbus_ingress::now_ms()?;
    assert!(after_ms >= expires_at_ms);
    let result = host.revalidate_after_comparison(&compared).await;
    assert!(result.is_err());
    setup.trace.record(
        "final-expiry-refused",
        json!({
            "actual_final_ms":after_ms,"expires_at_ms":expires_at_ms,
            "refusal":result.err().map(|error|error.to_string()),"no_resigning_after_wait":true,
        }),
    )?;
    setup.stop().await
}

#[tokio::test]
async fn o04_actual_distribution_rotation_and_revocation_fence_old_results() -> TestResult<()> {
    let mut setup = Setup::new("O04", Selection::Configured).await?;
    let host = setup.open().await?;
    let (plan, original, signed) = data(&mut setup, &host)?;
    let compared = pair::compare(&host, &plan, &original, &signed)?;
    let old = compared.readback().trust_distribution_digest;
    let next = rotation::rotate(&mut setup, rotation::Change::DistributionOnly)?;
    assert_ne!(next, old);
    assert_eq!(
        setup.fixture.learning.trust_digest()?,
        setup.fixture.signing.verifier.trust_digest()
    );
    assert_eq!(host.current(&plan).await?.trust_distribution_digest, next);
    assert!(host.revalidate_after_comparison(&compared).await.is_err());
    let newly_compared = pair::compare(&host, &plan, &original, &signed)?;
    host.revalidate_after_comparison(&newly_compared).await?;
    let revoked = rotation::rotate(&mut setup, rotation::Change::ObserverRevoked)?;
    assert_ne!(revoked, next);
    assert_ne!(
        setup.fixture.learning.trust_digest()?,
        setup.fixture.signing.verifier.trust_digest()
    );
    assert!(pair::compare(&host, &plan, &original, &signed).is_err());
    assert!(
        host.revalidate_after_comparison(&newly_compared)
            .await
            .is_err()
    );
    setup.trace.record(
        "rotation-readback",
        json!({
            "original_distribution":old.to_string(),"successor_distribution":next.to_string(),
            "revoked_distribution":revoked.to_string(),
            "old_comparison_after_distribution_change":"refused",
            "stale_policy_or_revoked_evidence_after_actual_rotation":"refused",
        }),
    )?;
    setup.stop().await
}

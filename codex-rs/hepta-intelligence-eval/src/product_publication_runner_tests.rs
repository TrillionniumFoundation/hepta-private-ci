use super::*;

use pretty_assertions::assert_eq;

use crate::LockedFileProductEvidenceSinkV1;
use crate::ProductPublicationLookupV1;
use crate::product_publication::tests::TempFile;

#[test]
fn real_product_runner_publishes_to_locked_file_and_reconciles_storage()
-> Result<(), Box<dyn std::error::Error>> {
    let mut fixture = fixture();
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold,
        fixture.roles.clone(),
        fixture.sources,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )?;
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        MemoryCas::default(),
        digest("file-publication-holdout-binding"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 1,
            lease_digest: digest("lease-1"),
        },
    )?;
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal = runner.evaluate_temporal_comparison(
        &frozen,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        &mut fixture.provider,
    )?;
    let principal = |name: &str, seed: u8| AuthenticatedPrincipalV1 {
        principal_id: id(name),
        credential_chain_digest: digest(&format!("{name}-credential")),
        signing_key_digest: Digest32::of_bytes(
            &SigningKey::from_bytes(&[seed; 32])
                .verifying_key()
                .to_bytes(),
        ),
        scope_digest: digest("product-eval-scope"),
        authority_epoch: 7,
        authenticated_at: 1,
        expires_at: 100,
    };
    let context = ProductQualificationContextV1 {
        generator: principal("generator", /*seed*/ 41),
        evaluator: principal("evaluator", /*seed*/ 42),
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let bundle = runner.qualification_bundle(&temporal, &context)?;
    let (_, evidence, verifier) = signed_context(&bundle, &fixture.roles);
    let file = TempFile::new();
    let binding = digest("published-products-owner-epoch-7");
    let mut sink = LockedFileProductEvidenceSinkV1::create(file.create()?, binding)?;
    let qualified = runner.qualify_and_persist(
        &temporal,
        &context,
        &evidence,
        ProductTimingEvidenceV1::Qualification,
        &verifier,
        /*now*/ 50,
        &mut sink,
    )?;
    assert_eq!(fixture.provider.release_count, 1);
    qualified.validate_integrity()?;
    assert!(!qualified.authority.grants_any());
    let checkpoint = sink.checkpoint()?;
    let observation = sink.lookup(temporal.execution_digest, &qualified.decision)?;
    let ProductPublicationLookupV1::Published(observation) = observation else {
        return Err("real ProductRunner publication missing".into());
    };
    assert_eq!(
        observation.publication_digest(),
        qualified.publication_digest
    );
    drop(sink);
    let mut recovered =
        LockedFileProductEvidenceSinkV1::recover(file.open()?, binding, checkpoint)?;
    assert_eq!(
        recovered.lookup(temporal.execution_digest, &qualified.decision)?,
        ProductPublicationLookupV1::Published(observation)
    );
    assert_eq!(
        recovered.persist(temporal.execution_digest, &qualified.decision)?,
        qualified.publication_digest
    );
    assert_eq!(recovered.checkpoint()?, checkpoint);
    assert_eq!(fixture.provider.release_count, 1);
    // The original in-process seal remains valid; lookup did not reconstruct it.
    qualified.validate_integrity()?;
    Ok(())
}

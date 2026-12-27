//! Reuse the existing temporary owner stores and test-only trust fixture.
//! These tests do not claim production owner enrollment or invoke HIA.

use super::*;
use crate::NativeGeneratorErrorV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;
use crate::native_generator::prepare_native_generator_v1;

fn with_sources(
    check: impl FnOnce(
        &OwnerSources,
        &DurableLedger,
        &ParameterPlasticityProductRequestV1,
        &LearningEvidenceVerifierV1,
    ),
) {
    let root = tempfile::tempdir().expect("owner root");
    let mut ledger =
        DurableLedger::create(new_file(&root.path().join("ledger")), digest("binding"), 32)
            .expect("ledger");
    ledger
        .append_qualification(
            Digest32::ZERO,
            ledger_decision(digest("plasticity-objective")),
        )
        .expect("record");
    let sources = build_owner_sources(
        root.path(),
        &ledger,
        digest("plasticity-objective"),
        digest("selected-artifact:test"),
    );
    let signing = SigningFixture::new();
    let verifier = signing.verifier(sources.objective_digest);
    let request = signed_request(&sources, &ledger, &signing, &verifier);
    check(&sources, &ledger, &request, &verifier);
}

#[test]
fn native_source_requires_current_real_store_facts_and_original_signatures() {
    with_sources(|sources, ledger, request, verifier| {
        let owners = resolver(sources);
        prepare_native_generator_v1(
            request,
            &sources.artifacts,
            ledger,
            &owners,
            &sources.owner_policy,
            verifier,
            50,
        )
        .expect("source checked through production functions");
        let mut bad = request.clone();
        bad.generator_attestation.signature[0] ^= 1;
        assert!(matches!(
            prepare_native_generator_v1(
                &bad,
                &sources.artifacts,
                ledger,
                &owners,
                &sources.owner_policy,
                verifier,
                50
            ),
            Err(NativeGeneratorErrorV1::Evidence(_))
        ));
        let mut bad = request.clone();
        bad.coverage.owner_frontier_digest = digest("substituted frontier");
        assert!(matches!(
            prepare_native_generator_v1(
                &bad,
                &sources.artifacts,
                ledger,
                &owners,
                &sources.owner_policy,
                verifier,
                50
            ),
            Err(NativeGeneratorErrorV1::Admission(_))
        ));
        *sources.ndu.write().expect("owner lock") = NduProjectionJournalV1::new();
        assert!(matches!(
            prepare_native_generator_v1(
                request,
                &sources.artifacts,
                ledger,
                &owners,
                &sources.owner_policy,
                verifier,
                50
            ),
            Err(NativeGeneratorErrorV1::Admission(_))
        ));
    });
}

struct MissingOwner;
impl PlasticityOwnerEvidenceResolverV1 for MissingOwner {
    fn resolve(
        &self,
        _: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        Err(PlasticityOwnerEvidenceErrorV1::Unavailable)
    }
}

#[test]
fn native_source_missing_owner_and_expired_evidence_never_create_an_execution_plan() {
    with_sources(|sources, ledger, request, verifier| {
        assert!(matches!(
            prepare_native_generator_v1(
                request,
                &sources.artifacts,
                ledger,
                &MissingOwner,
                &sources.owner_policy,
                verifier,
                50
            ),
            Err(NativeGeneratorErrorV1::Admission(
                crate::AgentdPlasticityHostErrorV1::OwnerEvidence(
                    PlasticityOwnerEvidenceErrorV1::Unavailable
                )
            ))
        ));
        let owners = resolver(sources);
        assert!(
            prepare_native_generator_v1(
                request,
                &sources.artifacts,
                ledger,
                &owners,
                &sources.owner_policy,
                verifier,
                1_000
            )
            .is_err()
        );
    });
}

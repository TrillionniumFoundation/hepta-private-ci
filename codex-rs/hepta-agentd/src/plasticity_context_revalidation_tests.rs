//! Original owner-snapshot admission checks, without appending or selecting.
//! Reuses the legacy owner fixture; it is not native CURRENT/adoption evidence.

use super::*;
use crate::plasticity_host::revalidate_agentd_plasticity_request_admission_from_snapshot_v1;
use pretty_assertions::assert_eq;

#[test]
fn read_only_admission_rechecks_exact_baseline_generation_and_owner_expiry() {
    let root = tempfile::tempdir().expect("root");
    let files = runtime_files(root.path());
    let objective = digest("plasticity-objective");
    let mut ledger = DurableLedger::create(
        new_file(&files.ledger),
        digest("context-ledger"),
        /*max_records*/ 32,
    )
    .expect("original qualification ledger");
    ledger
        .append_qualification(Digest32::ZERO, ledger_decision(objective))
        .expect("original qualification Decision");
    let sources = build_owner_sources(
        root.path(),
        &ledger,
        objective,
        digest("selected-artifact:lifetime"),
    );
    let signing = SigningFixture::new();
    let verifier = signing.verifier(objective);
    let request = signed_request(&sources, &ledger, &signing, &verifier);
    let snapshot = ledger.snapshot().expect("snapshot");
    let owner = resolver(&sources);
    let verify = |request: &ParameterPlasticityProductRequestV1, now| {
        revalidate_agentd_plasticity_request_admission_from_snapshot_v1(
            request,
            &sources.artifacts,
            &snapshot,
            &owner,
            &sources.owner_policy,
            now,
        )
    };
    assert_eq!(
        verify(&request, /*now*/ 50).expect("original fresh context"),
        request.admission
    );
    let mut changed = request.clone();
    changed.admission.baseline_id = id("artifact:missing");
    assert!(matches!(
        verify(&changed, /*now*/ 50),
        Err(crate::AgentdPlasticityHostErrorV1::ArtifactMissing)
    ));
    let mut changed = request.clone();
    changed.admission.baseline_generation = generation(/*value*/ 2);
    changed.admission.candidate_generation = generation(/*value*/ 3);
    assert!(matches!(
        verify(&changed, /*now*/ 50),
        Err(crate::AgentdPlasticityHostErrorV1::ArtifactBinding)
    ));
    assert!(verify(&request, /*now*/ 61).is_err());
    assert_eq!(ledger.snapshot().expect("no append"), snapshot);
}

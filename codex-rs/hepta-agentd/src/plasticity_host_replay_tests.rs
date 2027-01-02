use std::error::Error;

use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_plasticity::AppendDisposition;
use codex_hepta_types::Digest32;

use super::SigningFixture;
use super::build_owner_sources;
use super::digest;
use super::ledger_decision;
use super::new_file;
use super::resolver;
use super::runtime_files;
use super::signed_request;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdPlasticityOwnersV1;
use crate::AgentdPlasticityProposalContextV1;
use crate::PlasticityOwnerEvidenceErrorV1;
use crate::bootstrap_agentd_plasticity_writer_v1;
use crate::propose_agentd_plasticity_v1;
use crate::replay_agentd_plasticity_v1;

#[test]
fn retained_replay_rechecks_current_owner_frontier() -> Result<(), Box<dyn Error>> {
    let root = tempfile::tempdir()?;
    let files = runtime_files(root.path());
    let mut ledger = DurableLedger::create(
        new_file(&files.ledger),
        digest("ledger:binding"),
        /*max_records*/ 32,
    )?;
    ledger.append_qualification(
        Digest32::ZERO,
        ledger_decision(digest("plasticity-objective")),
    )?;
    let sources = build_owner_sources(
        root.path(),
        &ledger,
        digest("plasticity-objective"),
        digest("selected-artifact:lifetime"),
    );
    let signing = SigningFixture::new();
    let verifier = signing.verifier(sources.objective_digest);
    let request = signed_request(&sources, &ledger, &signing, &verifier);
    let evidence_resolver = resolver(&sources);
    let owners = || AgentdPlasticityOwnersV1 {
        artifacts: &sources.artifacts,
        ledger: &ledger,
        owner_evidence_resolver: &evidence_resolver,
        owner_evidence_policy: &sources.owner_policy,
    };
    let (mut writer, mut anchor) = bootstrap_agentd_plasticity_writer_v1(
        new_file(&files.parameter_registry),
        new_file(&files.parameter_anchor),
        digest("parameter-registry:scope"),
        /*maximum_records*/ 32,
    )?;
    let original = propose_agentd_plasticity_v1(
        request.clone(),
        AgentdPlasticityProposalContextV1 {
            artifacts: &sources.artifacts,
            ledger: &ledger,
            owner_evidence_resolver: &evidence_resolver,
            owner_evidence_policy: &sources.owner_policy,
            verifier: &verifier,
            writer: &mut writer,
            anchor_store: &mut anchor,
        },
        /*now*/ 50,
    )?;
    let replayed = replay_agentd_plasticity_v1(
        request.clone(),
        owners(),
        &verifier,
        &mut writer,
        &mut anchor,
        /*now*/ 51,
    )?;
    assert_eq!(replayed.registry.disposition, AppendDisposition::Unchanged);
    assert_eq!(
        replayed.registry.frame_digest,
        original.registry.frame_digest
    );
    let frontier = writer.current_anchor()?;

    // The signed roles remain valid until 90, but these owner receipts expire at 60.
    assert!(matches!(
        replay_agentd_plasticity_v1(
            request,
            owners(),
            &verifier,
            &mut writer,
            &mut anchor,
            /*now*/ 61
        ),
        Err(AgentdPlasticityHostErrorV1::OwnerEvidence(
            PlasticityOwnerEvidenceErrorV1::Stale
        ))
    ));
    assert_eq!(writer.record_count()?, 1);
    assert_eq!(writer.current_anchor()?, frontier);
    assert_eq!(anchor.anchor(), frontier);
    Ok(())
}

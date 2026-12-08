//! Exact descriptive payload and real Generator-custody mechanics only.
//! Artificial pins below are not a Dataset, encoder or admitted source.
use super::*;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn pins() -> Result<DecisionPins> {
    Ok(DecisionPins {run:StableId::new("authored-decision-mechanism")?,plan:Digest32::of_bytes(b"authored plan"),
        objective:Digest32::of_bytes(b"mechanism only"),workload:Digest32::of_bytes(b"no executed task"),
        semantic:Digest32::of_bytes(b"authored semantic fixture"),policy:Digest32::of_bytes(b"frozen test rule"),
        selected:StableId::new("program.right")?,propensity:ProbabilityQ32::from_raw(3_u64<<30)?,masses:[1_u64<<30,3_u64<<30,0]})
}
#[test]
fn research_payload_binds_complete_abstain_support_exact_mu_and_native_canonical_order() -> Result<()> {
    let mut pins=pins()?;let generator=StableId::new("authored-generator")?;
    let original=decision(&pins,generator.clone())?;
    assert_eq!(original.candidate_ids.iter().map(StableId::as_str).collect::<Vec<_>>(),behavior::ACTIONS);
    assert_eq!((original.selected_candidate_id.as_str(),original.selected_propensity.raw()),("program.right",3_u64<<30));
    let payload=decision_signing_payload_v2(&original)?;
    let mut canonical=original.clone();canonical.candidate_ids.sort();
    assert_eq!(decision_signing_payload_v2(&canonical)?,payload);
    canonical.candidate_ids.retain(|id|id.as_str()!="abstain");
    assert!(decision_signing_payload_v2(&canonical).is_err());
    pins.propensity=ProbabilityQ32::ONE;assert!(decision(&pins,generator.clone()).is_err());
    pins.propensity=ProbabilityQ32::from_raw(3_u64<<30)?;
    pins.semantic=Digest32::of_bytes(b"different original entropy or feature source");
    assert_ne!(decision_signing_payload_v2(&decision(&pins,generator.clone())?)?,payload);
    pins.selected=StableId::new("abstain")?;pins.propensity=ProbabilityQ32::ZERO;
    assert!(decision(&pins,generator).is_err());Ok(())
}

#[test]
fn actual_research_generator_keeps_original_signature_after_archive_failure_and_rejects_rebinding() -> Result<()> {
    use codex_hepta_contracts::HostAuthorityClockPolicyV1;
    use codex_hepta_learning_ledger::{LearningEvidenceRoleV1,LedgerWitnessFrontier};
    let directory=tempfile::tempdir()?;let path=std::fs::canonicalize(directory.path())?;
    let mut pins=pins()?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:path.join("data"),custody_directory:path.join("custody")},
        namespace:"research:exact-research-generator".into(),purpose_digest:pins.objective,objective_digest:pins.objective,
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {
            maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let semantic=b"authored signature mechanism only; no actual feature/model/source permission".to_vec();
    pins.semantic=Digest32::of_bytes(&semantic);
    let journal=files::create_directory(&namespace._custody,"authored-decision-material")?;
    files::write_new(&journal,"DECISION-SEMANTIC-SOURCE.bin",&semantic)?;
    let mut material=ResearchReadoutDecisionMaterialV1 {pins,semantic,journal,roots:namespace.roots.clone(),
        learning:namespace.learning.clone(),clock:namespace.clock.clone()};
    let generator=namespace.research_readout_generator(&material,/*lifetime_ms*/60_000)?;
    files::write_new(&material.journal,"RESEARCH-DECISION-GENERATOR.json",b"preexisting original; never overwrite")?;
    let captured=generator.capture_unadmitted(&material)?;
    captured.generator_current?;assert!(captured.original_archive.is_err());
    namespace.learning.try_with_writer(|writer| -> Result<()> {
        writer.verifier().verify(LearningEvidenceRoleV1::Generator,&captured.original,
            &decision_signing_payload_v2(&captured.decision)?,namespace.clock.now_unix_ms()?)?;
        assert_eq!(writer.witness_frontier()?,LedgerWitnessFrontier::empty());Ok(())
    })??;
    assert_eq!(files::read(&material.journal,"RESEARCH-DECISION-GENERATOR.json",1024)?,b"preexisting original; never overwrite");
    material.pins.selected=StableId::new("program.left")?;material.pins.propensity=ProbabilityQ32::from_raw(1_u64<<30)?;
    assert!(generator.capture_unadmitted(&material).is_err());
    assert_eq!(captured.decision.selected_candidate_id.as_str(),"program.right");Ok(())
}

#[test]
fn actual_learned_decision_ack_survives_archive_failure_without_second_append() -> Result<()> {
    use codex_hepta_contracts::HostAuthorityClockPolicyV1;
    use crate::registered_software_outcome::fresh::ReadoutDecisionSourceEntryV1;
    let directory=tempfile::tempdir()?;let path=std::fs::canonicalize(directory.path())?;let mut pins=pins()?;
    let namespace=ResearchLearningNamespaceV1::create(NewResearchLearningNamespaceV1 {
        paths:ResearchLearningPathsV1 {data_directory:path.join("data"),custody_directory:path.join("custody")},
        namespace:"research:learned-ack-mechanism-only".into(),purpose_digest:pins.objective,objective_digest:pins.objective,
        authority_lifetime_ms:300_000,clock_policy:HostAuthorityClockPolicyV1 {
            maximum_anchor_age:Duration::from_secs(300),maximum_wall_clock_skew:Duration::from_secs(5)},
    })?;
    let semantic=b"authored ledger capture fixture; no actual model or admitted Replay".to_vec();pins.semantic=Digest32::of_bytes(&semantic);
    let journal=files::create_directory(&namespace._custody,"authored-append-material")?;
    files::write_new(&journal,"DECISION-SEMANTIC-SOURCE.bin",&semantic)?;
    let material=ResearchReadoutDecisionMaterialV1 {pins,semantic,journal,roots:namespace.roots.clone(),
        learning:namespace.learning.clone(),clock:namespace.clock.clone()};
    let signed=namespace.research_readout_generator(&material,/*lifetime_ms*/60_000)?.capture_unadmitted(&material)?;
    signed.generator_current?;signed.original_archive?;
    let mut actual=None;
    namespace.learning.try_with_writer(|writer| -> Result<()> {
        let mut wrong=signed.decision.clone();wrong.selected_propensity=ProbabilityQ32::ONE;
        let entry=ReadoutDecisionSourceEntryV1::for_authored_ledger_mechanism(writer,namespace.clock.now_unix_ms()?)?;
        assert!(entry.verify_generator(&wrong,&signed.original).is_err());
        entry.capture(&signed.decision,&signed.original,&mut actual)?;
        actual.as_ref().ok_or("original capture absent")?.checked_original()?;
        let second=ReadoutDecisionSourceEntryV1::for_authored_ledger_mechanism(writer,namespace.clock.now_unix_ms()?)?;
        assert!(second.capture(&signed.decision,&signed.original,&mut actual).is_err());
        assert_eq!(writer.snapshot()?.records().len(),1);Ok(())
    })??;
    let actual=actual.ok_or("actual append return missing")?;let before=actual.report();
    files::write_new(&material.journal,"DECISION-APPEND-RETURN.json",b"original occupied archive")?;
    assert!(files::write_new(&material.journal,"DECISION-APPEND-RETURN.json",&serde_json::to_vec(&before)?).is_err());
    actual.checked_original()?;assert_eq!(actual.report(),before);
    assert_eq!(actual.acknowledged_history()?.append.event_digest.to_string(),before["original_append"]["event_sha256"]);
    assert_eq!(actual.original().decision.selected_candidate_id.as_str(),"program.right");Ok(())
}

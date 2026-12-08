//! Authored source protocol fixtures; this does not execute Python or a model.
use super::*;
use crate::{RegisteredSoftwareProcessConfigV1, RegisteredVerificationIntentV1, RegisteredVerificationPlanV1};
use crate::registered_verification_perception::RegisteredPerceptionContractV1;
use std::path::Path;

#[test]
fn fixed_program_plan_binds_complete_feature_basis_request_and_private_implementation() -> Result<()> {
    let directory=tempfile::tempdir()?;
    let root=directory.path();
    let package=Path::new("experiments/verification_cell_verify1");
    std::fs::create_dir_all(root.join(package))?;
    std::fs::create_dir(root.join("attempts"))?;
    let mut fixture=Fixture::new()?;
    let mut manifest:BTreeMap<String,String>=serde_json::from_slice(&fixture.manifest)?;
    for name in ["software_action.py","software_service.py","software_readouts.py","model_heads.py"] {
        manifest.insert(package.join(name).to_string_lossy().into_owned(),Digest32::of_bytes(b"authored nonexecuted source fixture").to_string());
    }
    for (path,pin) in &mut manifest {
        std::fs::write(root.join(path),b"authored nonexecuted source fixture")?;
        *pin=Digest32::of_bytes(b"authored nonexecuted source fixture").to_string();
    }
    fixture.manifest=public_canonical_bytes(&serde_json::to_value(&manifest)?)?;
    let mut feature_plan:Value=serde_json::from_slice(&fixture.plan)?;
    for (path,pin) in &manifest {
        let name=Path::new(path).file_name().ok_or("fixture filename")?.to_str().ok_or("fixture UTF8")?;
        if feature_plan["source_sha256"].get(name).is_some() {
            feature_plan["source_sha256"][name]=serde_json::json!(pin);
        }
    }
    fixture.plan=serde_json::to_vec(&feature_plan)?;
    let mut response:Value=serde_json::from_slice(&fixture.response)?;
    response["journal_id"]=serde_json::json!(Digest32::of_bytes(&fixture.plan).to_string());
    fixture.plan.push(b'\n'); fixture.response=serde_json::to_vec(&response)?;
    let workload=serde_json::to_vec(&serde_json::json!({"schema":"hepta.registered-software-workload.v1",
        "source_sha256":{"software_action.py":manifest["experiments/verification_cell_verify1/software_action.py"],
            "software_tasks.py":manifest["experiments/verification_cell_verify1/software_tasks.py"]},
        "episodes":[{"episode_id":"unit-episode","public_request":fixture.request}]}))?;
    std::fs::write(root.join("WORKLOAD.json"),&workload)?;
    let plan=RegisteredVerificationPlanV1::for_frozen_features(RegisteredSoftwareProcessConfigV1 {
        python:root.join("not-executed-python"),project_root:root.to_path_buf(),workload:root.join("WORKLOAD.json"),
        attempts_root:root.join("attempts"),maximum_elapsed:std::time::Duration::from_secs(5),
    },RegisteredVerificationIntentV1 {
        subject:codex_hepta_contracts::AgentId::parse("00000000-0000-4000-8000-000000000763")?,
        run_id:fixture.request.request_id.clone(),episode_id:"unit-episode".into(),objective:Digest32::of_bytes(b"authored objective"),
        workload:Digest32::of_bytes(&workload),sources:manifest.iter().map(|(path,pin)|Ok((path.into(),pin.parse()?))).collect::<Result<_>>()?,
    },&fixture.basis)?;
    let observed=fixture.decode()?;
    plan.require_features(&observed)?;
    let declared:Value=serde_json::from_slice(plan.source_bytes())?;
    assert_eq!((&declared["schema"],declared.get("semantic_checkpoint_sha256")),
        (&serde_json::json!("hepta.explicit-frozen-feature-registered-verification-plan.v1"),None));
    let legacy=RegisteredPerceptionContractV1::Legacy {checkpoint:fixture.basis.digest(),encoder:fixture.basis.encoder().clone()};
    assert!(legacy.require_features(&fixture.request,&observed).is_err());
    manifest.insert("experiments/verification_cell_verify1/software_action.py".into(),Digest32::of_bytes(b"substituted actor").to_string());
    fixture.manifest=public_canonical_bytes(&serde_json::to_value(&manifest)?)?;
    assert!(plan.require_features(&fixture.decode()?).is_err());
    let mut changed_request=fixture.request.clone();changed_request.request_id="foreign-task".into();
    let contract=RegisteredPerceptionContractV1::Frozen {basis:fixture.basis.clone(),implementation:observed.implementation_manifest().to_vec()};
    assert!(contract.require_features(&changed_request,&observed).is_err());
    let mut foreign_encoder=fixture.basis.encoder().clone();foreign_encoder.model_revision="c".repeat(40);
    let contract=RegisteredPerceptionContractV1::Frozen {basis:FrozenSoftwareFeatureBasisV1::new(foreign_encoder,fixture.basis.base_digest()?)?,implementation:observed.implementation_manifest().to_vec()};
    assert!(contract.require_features(&fixture.request,&observed).is_err());
    // Real independently enrolled custody signs only this authored protocol
    // fixture's exact Decision. No program execution or observed label follows.
    use crate::RegisteredVerificationGeneratorV1;
    use codex_hepta_contracts::AuthorityClock;
    use std::sync::Arc;
    let namespace=Arc::new(crate::ResearchLearningNamespaceV1::create(crate::NewResearchLearningNamespaceV1 {
        paths:crate::ResearchLearningPathsV1 {data_directory:root.join("namespace-data"),custody_directory:root.join("namespace-custody")},
        namespace:"research:fixed-generator-protocol-test".into(),purpose_digest:Digest32::of_bytes(b"actual fixed generator mechanics"),
        objective_digest:plan.intent.objective,authority_lifetime_ms:300_000,
        clock_policy:codex_hepta_contracts::HostAuthorityClockPolicyV1 {
            maximum_anchor_age:std::time::Duration::from_secs(300),maximum_wall_clock_skew:std::time::Duration::from_secs(5)},
    })?);
    let plan=Arc::new(plan);
    let generator=Arc::new(namespace.generator(plan.clone(),&observed,60_000)?);
    let decision=crate::registered_fixed_decision::original_fixed_decision(&plan,observed.source_digest(),&generator.principal())?;
    let now=namespace.clock().now_unix_ms()?;
    let signed=generator.sign_decision(&decision,now)?;
    assert_eq!(generator.sign_decision(&decision,now)?,signed);
    let mut wrong=decision.clone();wrong.selected_candidate_id=codex_hepta_types::StableId::new("program.right")?;
    assert!(generator.sign_decision(&wrong,now).is_err());
    let mut wrong=decision.clone();wrong.candidate_ids.pop();
    assert!(generator.sign_decision(&wrong,now).is_err());
    let (effect,issuer)=namespace.create_fixed_program_effect(plan.clone(),&observed,generator.clone())?;
    let absent_binding=codex_hepta_contracts::FinalUseBinding {subject_id:plan.intent.subject.to_string(),destination_id:"not-an-acknowledged-task".into(),
        request_sha256:[1;32],scope_sha256:[2;32],payload_sha256:[3;32]};
    assert!(issuer.signed_grant(&absent_binding).is_err());
    let original=namespace.learning()?.try_with_writer(|writer| -> Result<_> {
        let predecessor=writer.snapshot()?.head_digest;
        writer.append_decision(predecessor,decision.clone(),&signed,namespace.clock().now_unix_ms()?)?;
        let original=writer.historical_decision_receipt(predecessor,&decision,&signed)?.ok_or("actual original Decision acknowledgement absent")?;
        assert_eq!(original.state,codex_hepta_learning_ledger::HistoricalAppendStateV1::WitnessAcknowledged);
        // The real append normalizes the producer's [left,right,abstain]
        // representation. Fresh Dataset admission must use this stored form.
        let records=writer.records()?;
        let stored=records.iter().find(|record|record.event_digest==original.append.event_digest)
            .ok_or("actual appended fixed Decision absent")?;
        let codex_hepta_learning_ledger::LedgerEvent::AuthenticatedDecisionV2(stored)=&stored.event else {
            return Err("actual appended fixed Decision changed its event type".into());
        };
        assert_eq!(decision.candidate_ids.iter().map(|id|id.as_str()).collect::<Vec<_>>(),
            vec!["program.left","program.right","abstain"]);
        assert_eq!(stored.candidate_ids.iter().map(|id|id.as_str()).collect::<Vec<_>>(),
            vec!["abstain","program.left","program.right"]);
        assert!(crate::registered_fixed_decision::has_canonical_fixed_candidates(&stored.candidate_ids));
        assert_eq!(stored.selected_candidate_id,decision.selected_candidate_id);
        assert_eq!(stored.selected_propensity,decision.selected_propensity);
        assert_eq!(stored.support_digest,decision.support_digest);
        let mut missing=stored.candidate_ids.clone();missing.pop();
        let mut duplicated=stored.candidate_ids.clone();duplicated[0]=duplicated[1].clone();
        let mut noncanonical=stored.candidate_ids.clone();noncanonical.reverse();
        for malformed in [missing,duplicated,noncanonical] {
            assert!(!crate::registered_fixed_decision::has_canonical_fixed_candidates(&malformed));
        }
        Ok(original)
    })??;
    let evidence=observed.activations()[0].evidence_digest();
    let request=crate::RegisteredSoftwareActionRequestV1 {schema:"hepta.registered-software-action.v1".into(),run_id:plan.intent.run_id.clone(),
        action_id:decision.record_id.to_string(),episode_id:plan.intent.episode_id.clone(),candidate_id:"program.left".into(),
        public_evidence_sha256:evidence.to_string(),policy_receipt_sha256:original.append.event_digest.to_string()};
    let binding=codex_hepta_contracts::FinalUseBinding {subject_id:plan.intent.subject.to_string(),
        destination_id:format!("registered-pure-software:{}",plan.intent.workload),
        request_sha256:Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(request)?)?).into_array(),
        scope_sha256:plan.basis().effect_scope().into_array(),payload_sha256:evidence.into_array()};
    let grant=issuer.signed_grant(&binding)?;
    assert_eq!(issuer.signed_grant(&binding)?,grant);
    let mut wrong=binding.clone();wrong.payload_sha256[0]^=1;
    assert!(issuer.signed_grant(&wrong).is_err());
    let token=codex_hepta_contracts::claim_final_use(&effect,&grant,&binding)?;
    assert!(matches!(codex_hepta_contracts::claim_final_use(&effect,&grant,&binding),Err(codex_hepta_contracts::FinalUseError::AlreadyClaimed)));
    drop(token); // No dispatch: this is an authority fixture, not a program run.
    assert!(namespace.create_fixed_program_effect(plan,&observed,generator).is_err());
    Ok(())
}

//! Real Registry and absolute clock, but artificial scalar/source bindings.
//! These tests do not construct a product Dataset or run a program/model.
use super::*;
use crate::registered_software_outcome::fresh::ReadoutNumericalSourceEntryV1;
use codex_hepta_contracts::{AuthorityClock,SystemAuthorityClock};
use codex_hepta_contracts::authority_lease::{AuthorityLeaseRegistry,AuthorityLeaseFrontier};
use pretty_assertions::assert_eq;
use std::cell::Cell;

fn fixture(lifetime:u64) -> Result<(tempfile::TempDir,AuthorityLeaseRegistry,DecisionReadoutModelUseV1,AuthorityLease)> {
    let directory=tempfile::tempdir()?;
    let admin=AuthorityLeaseRegistry::open_state_dir(&directory.path().join("registry"),"decision-mechanism".into(),AuthorityLeaseFrontier::for_empty_epoch(1)?)?;
    let now=SystemAuthorityClock.now_unix_ms()?;
    let lease=AuthorityLease {schema_version:1,lease_id:"decision-model-mechanism".into(),authority_epoch:1,revision:1,
        binding:AuthorityLeaseBinding {principal_id:"research:decision-mechanism".into(),operation_class:OPERATION.into(),
            destination_id:DESTINATION.into(),scope_sha256:[51;32],payload_sha256:[52;32]},
        issued_at_unix_ms:now,expires_at_unix_ms:now+lifetime};
    let source=AuthorityLease {lease_id:"decision-source-mechanism".into(),binding:AuthorityLeaseBinding {
        operation_class:"Replay-mechanism".into(),..lease.binding.clone()},expires_at_unix_ms:now+30_000,..lease.clone()};
    admin.put_lease(lease.clone(),0)?;admin.put_lease(source.clone(),0)?;
    let permission=DecisionReadoutModelUseV1 {verifier:admin.verifier(),lease,plan:Digest32::of_bytes(b"no task"),
        feature_source:Digest32::of_bytes(b"no feature"),source_originals:Digest32::of_bytes(b"no product source"),source_evidence:Digest32::of_bytes(b"no proof")};
    Ok((directory,admin,permission,source))
}

#[test]
fn research_decision_does_not_accept_a_ranking_only_operation_or_destination() -> Result<()> {
    let (_directory,_admin,mut permission,_source)=fixture(30_000)?;
    let binding=permission.lease.binding.clone();let calls=Cell::new(0_u32);
    for operation in [true,false] {
        if operation {permission.lease.binding.operation_class="cell.fresh-readout.single-head.ranking-numerical-use.v1".into();}
        else {permission.lease.binding.destination_id="hepta.agentd.fresh-software-readout-research-ranking-proposal.v1".into();}
        let error=permission.compute(||{calls.set(calls.get()+1);Ok(6_u64)}).err().ok_or("rebound numerical authority entered")?;
        assert_eq!(error.downcast_ref::<AuthorityLeaseError>(),Some(&AuthorityLeaseError::BindingMismatch));
        permission.lease.binding=binding.clone();
    }
    assert_eq!(calls.get(),0);Ok(())
}

#[test]
fn decision_model_window_is_rechecked_after_actual_source_refresh_wait() -> Result<()> {
    let (_directory,admin,permission,source)=fixture(5_000)?;let verifier=admin.verifier();
    let source_entries=Cell::new(0_u32);let calls=Cell::new(0_u32);
    let current=|| -> Result<u64> {
        source_entries.set(source_entries.get()+1);
        std::thread::sleep(std::time::Duration::from_millis(permission.lease.expires_at_unix_ms.saturating_sub(SystemAuthorityClock.now_unix_ms()?)+20));
        let token=verifier.verify_use(&source.lease_id,source.revision,&source.binding)?;
        verifier.with_verified_use(token,&source.binding,||())?;Ok(SystemAuthorityClock.now_unix_ms()?)
    };
    let source_entry=ReadoutNumericalSourceEntryV1::new(&current);
    let mode=NumericalUse::Decision(&permission);
    let error=mode.compute_with_source(&source_entry,||Ok(()),|_|{calls.set(calls.get()+1);Ok(6_u64)}).err().ok_or("expired model reached scalar")?;
    assert_eq!(error.downcast_ref::<AuthorityLeaseError>(),Some(&AuthorityLeaseError::Expired));
    assert_eq!((source_entries.get(),calls.get()),(1,0));Ok(())
}

#[test]
fn decision_model_revoke_refuses_future_entry_without_losing_returned_scalar() -> Result<()> {
    let (_directory,admin,permission,_source)=fixture(30_000)?;let calls=Cell::new(0_u32);
    let returned=permission.compute(|| {
        calls.set(calls.get()+1);let value=vec![2_u64*3];
        admin.revoke(&permission.lease.lease_id,1,[53;32])?;Ok(value)
    })?;
    assert_eq!(returned,vec![6]);assert_eq!(calls.get(),1);
    assert_eq!(permission.check_current().err().and_then(|e|e.downcast_ref::<AuthorityLeaseError>().copied()),Some(AuthorityLeaseError::RevisionMismatch));
    let latest=admin.read_revocation(&permission.lease.lease_id)?.ok_or("actual decision revoke absent")?;
    assert_eq!(latest.revocation.lease_revision,2);
    assert_eq!(permission.verifier.verify_use(&permission.lease.lease_id,2,&permission.lease.binding).err(),Some(AuthorityLeaseError::Revoked));
    assert!(permission.compute(||{calls.set(calls.get()+1);Ok(6_u64)}).is_err());assert_eq!(calls.get(),1);Ok(())
}

#[test]
fn actual_dispatch_witness_survives_a_failed_create_only_admission_write() -> Result<()> {
    let (directory,_admin,permission,_source)=fixture(30_000)?;
    let path=directory.path().join("existing-original-admission");std::fs::write(&path,b"retained original")?;
    let token=permission.verifier.verify_use(&permission.lease.lease_id,permission.lease.revision,&permission.lease.binding)?;
    let captured=OriginalDecisionModelDispatchV1 {returned:dispatch_authority_lease_with_witness(
        &permission.verifier,token,&permission.lease.binding,|_| -> Result<()> {
            std::fs::OpenOptions::new().write(true).create_new(true).open(&path)?;Ok(())
        })};
    assert!(captured.checked().is_err());
    let (callback,witness)=captured.returned.as_ref().map_err(|e|*e)?;
    assert_eq!(callback.as_ref().err().and_then(|e|e.downcast_ref::<std::io::Error>()).map(std::io::Error::kind),Some(std::io::ErrorKind::AlreadyExists));
    assert_eq!(witness.boundary,codex_hepta_contracts::VerifiedUseBoundaryV1::DispatchEntry);
    witness.validate()?;
    assert_eq!(captured.report()["actual_witness"],serde_json::to_value(witness)?);
    assert_eq!(std::fs::read(&path)?,b"retained original");Ok(())
}

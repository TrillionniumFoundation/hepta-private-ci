mod credit {
use crate::{owners,TestResult};
use codex_hepta_learning_ledger::*;
use codex_hepta_types::{Digest32,FixedQ32};
use std::fs::{File,OpenOptions};
use std::path::{Path,PathBuf};

pub type Actual=Vec<(Digest32,Digest32)>;

fn sign(signing:&owners::Signing,b:&CreditAllocationBatchV1,
        now:u64,role:LearningEvidenceRoleV1)->TestResult<SignedLearningEvidenceV1>{
    let receipt=finalize_credit_batch(b.clone(),now)?;
    signing.sign(role,&credit_batch_signing_payload_v2(b,receipt.batch_digest))
}

fn state(path:&Path)->TestResult<(Digest32,Digest32)>{
    let file=|s:&str| -> TestResult<Digest32> {
        let p=path.join(s);
        if p.symlink_metadata()?.file_type().is_symlink() || p.metadata()?.len()>8*1024*1024 {
            return Err("unexpected fixture file".into());
        }
        Ok(Digest32::of_bytes(&std::fs::read(p)?))
    };
    Ok((file("ledger")?,file("witness")?))
}

pub fn exercise(path:&Path, trust:ActivatedLearningTrustV1, signing:&owners::Signing,
    prior:Vec<LedgerRecord>,actual:Actual)->TestResult<()>{
    use LearningEvidenceRoleV1::{CreditAllocator,Observer};
    eprintln!("Step31N");
    assert_eq!(actual.len(),2);
    assert_ne!(actual[0].1,actual[1].1);
    assert_eq!(prior.len(),4);
    let binding=owners::digest("native-ledger-binding");
    let rw=|name:&str|OpenOptions::new().read(true).write(true).open(path.join(name));
    let witness=LedgerWitnessStore::recover(rw("witness")?,binding)?;
    let anchor=witness.frontier()?.anchor;
    assert_eq!(anchor.sequence,4);
    assert_eq!(anchor.chain_digest,prior[3].chain_digest);
    let ledger=DurableLedger::recover(rw("ledger")?,binding,64,LedgerRecovery::Acknowledged(anchor))?;
    let dir=owners::open_directory(path)?;
    let mut writer=LedgerWriter::from_durable(ledger,witness,trust,&dir,&dir)?;
    assert_eq!(writer.records()?,prior);
    assert_eq!(writer.verifier().trust_digest(),signing.verifier.trust_digest());
    let mut head=anchor.chain_digest;
    let mut history=vec![];
    let mut reports=vec![];
    for (i,(response,weights)) in actual.into_iter().enumerate(){
        eprintln!("Step32N");
        let decision=&prior[i*2];
        let outcome=&prior[i*2+1];
        let LedgerEvent::AuthenticatedDecisionV2(d)=&decision.event else{return Err("decision".into())};
        let LedgerEvent::AuthenticatedOutcomeV2(o)=&outcome.event else{return Err("outcome".into())};
        let LedgerEvent::AuthenticatedOutcomeV2(other)=&prior[(1-i)*2+1].event else{return Err("other".into())};
        assert_eq!(d.episode_id,o.episode_id);
        assert_ne!(o.episode_id,other.episode_id);
        assert_eq!(o.value,Some(FixedQ32::ONE));
        let mut bytes=b"fixture.numeric-match-only.v1\0".to_vec();
        for hash in [decision.event_digest,outcome.event_digest,o.support_digest,response,weights] {
            bytes.extend_from_slice(hash.as_array());
        }
        let batch=CreditAllocationBatchV1 {
            batch_id:owners::id(&format!("credit-generation-{}",i+1))?,
            episode_id:o.episode_id.clone(),outcome_id:o.outcome_id.clone(),
            allocator:signing.principals[3].clone(),terminal_outcome:o.value.unwrap(),
            allocations:vec![CreditAllocationV1{target_id:owners::id(&weights.to_string())?,credit:o.value.unwrap()}],
            conservation_residual:FixedQ32::ZERO,support_digest:Digest32::of_bytes(&bytes),finalized:true,
        };
        let now=owners::now_ms()?;
        let evidence=sign(signing,&batch,now,CreditAllocator)?;
        let before=state(path)?;
        let len=4+i;
        assert_eq!(writer.records()?.len(),len);
        assert_eq!(writer.historical_credit_receipt(head,&batch,&evidence)?,None);
        let reject=|writer:&mut LedgerWriter,prior,bundle:CreditAllocationBatchV1,auth:&SignedLearningEvidenceV1|
            ->TestResult<()>{
            assert!(writer.append_credit_batch(prior,bundle,auth,now).is_err());
            assert_eq!(state(path)?,before);
            assert_eq!(writer.records()?.len(),len);
            Ok(())
        };
        eprintln!("Step33N");
        reject(&mut writer,head,batch.clone(),&sign(signing,&batch,now,Observer)?)?;
        let mut changed=batch.clone();
        changed.allocations[0].target_id=owners::id("unbound-weights")?;
        reject(&mut writer,head,changed,&evidence)?;
        let mut bad=evidence.clone();
        bad.signature[0]^=1;
        reject(&mut writer,head,batch.clone(),&bad)?;
        let mut balance=batch.clone();
        balance.conservation_residual=FixedQ32::ONE;
        assert!(finalize_credit_batch(balance.clone(),now).is_err());
        reject(&mut writer,head,balance,&evidence)?;
        reject(&mut writer,Digest32::ZERO,batch.clone(),&evidence)?;
        let mut alien=batch.clone();
        alien.episode_id=other.episode_id.clone();
        let other_auth=sign(signing,&alien,now,CreditAllocator)?;
        reject(&mut writer,head,alien,&other_auth)?;
        let mut reward=batch.clone();
        reward.allocations[0].credit=FixedQ32::ZERO;
        reward.terminal_outcome=FixedQ32::ZERO;
        let other_auth=sign(signing,&reward,now,CreditAllocator)?;
        reject(&mut writer,head,reward,&other_auth)?;
        eprintln!("Step34N");
        let append=writer.append_credit_batch(head,batch.clone(),&evidence,owners::now_ms()?)?;
        assert_eq!(append.disposition,AppendDisposition::Appended);
        assert_eq!(append.sequence.get(),(len+1) as u64);
        let after=state(path)?;
        assert_ne!(after.0,before.0);
        assert_ne!(after.1,before.1);
        let idempotent=writer.append_credit_batch(head,batch.clone(),&evidence,owners::now_ms()?)?;
        assert_eq!(idempotent.disposition,AppendDisposition::IdempotentReplay);
        assert_eq!(idempotent.event_digest,append.event_digest);
        let mut duplicate=batch.clone();
        duplicate.batch_id=owners::id("credit-duplicate")?;
        let dupe=sign(signing,&duplicate,now,CreditAllocator)?;
        assert!(writer.append_credit_batch(append.chain_digest,duplicate,&dupe,owners::now_ms()?).is_err());
        assert_eq!(writer.records()?.len(),len+1);
        assert_eq!(state(path)?,after);
        let records=writer.records()?;
        let LedgerEvent::CreditBatchV2(c)=&records[len].event else{return Err("missing credit".into())};
        assert_eq!(c.outcome_id,o.outcome_id);
        assert_eq!(c.episode_id,o.episode_id);
        assert_eq!(c.allocator_id,signing.principals[3].principal_id);
        assert_eq!(c.allocations.len(),1);
        assert_eq!(c.allocations[0].target_artifact_id,batch.allocations[0].target_id);
        assert_eq!(c.allocations[0].credit,c.terminal_outcome);
        assert_eq!(c.conservation_residual,FixedQ32::ZERO);
        assert_eq!(c.support_digest,batch.support_digest);
        reports.push(serde_json::json!({
            "decision":decision.event_digest.to_string(),"outcome":outcome.event_digest.to_string(),
            "support":o.support_digest.to_string(),"response":response.to_string(),"weights":weights.to_string(),
            "credit_support":c.support_digest.to_string(),"credit":append.event_digest.to_string(),
            "parent":head.to_string(),"head":append.chain_digest.to_string(),
            "value_q32":c.terminal_outcome.raw(),"allocated_q32":c.allocations[0].credit.raw(),
            "residual_q32":c.conservation_residual.raw(),
        }));
        history.push((head,batch,evidence,append.event_digest));
        head=append.chain_digest;
    }
    eprintln!("Step35N");
    let closed=state(path)?;
    for (pre,batch,evidence,digest) in history{
        let receipt=writer.historical_credit_receipt(pre,&batch,&evidence)?.ok_or("missing history")?;
        assert_eq!(receipt.state,HistoricalAppendStateV1::WitnessAcknowledged);
        assert_eq!(receipt.append.event_digest,digest);
    }
    drop(writer);
    assert_eq!(state(path)?,closed);
    eprintln!("Step36N");
    let output=std::process::Command::new(std::env::current_exe()?)
        .args(["--ignored","--exact","--test-threads=1","credit::closed_ledger"])
        .env_clear().env("HOME",std::env::temp_dir()).env("TMPDIR",std::env::temp_dir())
        .env("INT02_CREDIT_PATH",path).env("INT02_CREDIT_HEAD",head.to_string())
        .env("INT02_CREDIT_PREFIX",anchor.chain_digest.to_string())
        .output()?;
    if !output.status.success() || !String::from_utf8_lossy(&output.stdout).contains("1 passed; 0 failed;"){
        return Err("cold ledger inspection failed".into());
    }
    assert_eq!(state(path)?,closed);
    let root=PathBuf::from(std::env::var_os("INT02_CASE_DIR").ok_or("absent fixture")?);
    let file=OpenOptions::new().write(true).create_new(true).open(root.join("credit.json"))?;
    serde_json::to_writer(file,&serde_json::json!({"rows":reports,"ledger":closed.0.to_string(),
        "witness":closed.1.to_string(),"frontier":head.to_string()}))?;
    Ok(())
}

#[test]
#[ignore = "requires a fresh isolated six-record fixture"]
fn closed_ledger()->TestResult<()>{
    let home=std::env::temp_dir().canonicalize()?;
    let path=PathBuf::from(std::env::var_os("INT02_CREDIT_PATH").ok_or("absent path")?).canonicalize()?;
    if !path.starts_with(&home)||path.file_name()!=Some(std::ffi::OsStr::new("learning")){
        return Err("unexpected private ledger".into());
    }
    let before=state(&path)?;
    let binding=owners::digest("native-ledger-binding");
    let witness=LedgerWitnessStore::recover(File::open(path.join("witness"))?,binding)?;
    let anchor=witness.frontier()?.anchor;
    assert_eq!(anchor.sequence,6);
    assert_eq!(anchor.chain_digest.to_string(),std::env::var("INT02_CREDIT_HEAD")?);
    let file=||File::open(path.join("ledger"));
    let old=LedgerAnchor{sequence:4,chain_digest:std::env::var("INT02_CREDIT_PREFIX")?.parse()?};
    assert!(matches!(inspect_ledger(file()?,binding,64,old),Err(DurableLedgerError::UnwitnessedTail)));
    let view=inspect_ledger(file()?,binding,64,anchor)?;
    assert_eq!(view.head_digest,anchor.chain_digest);
    assert_eq!(view.records().len(),6);
    for i in 0..2 {
        let LedgerEvent::AuthenticatedOutcomeV2(o)=&view.records()[i*2+1].event else{return Err("outcome".into())};
        let LedgerEvent::CreditBatchV2(c)=&view.records()[4+i].event else{return Err("credit".into())};
        assert_eq!(c.episode_id,o.episode_id);
        assert_eq!(c.outcome_id,o.outcome_id);
        assert_eq!(o.value,Some(c.terminal_outcome));
        assert_eq!(c.allocations.len(),1);
        assert_eq!(c.allocations[0].credit.raw()+c.conservation_residual.raw(),c.terminal_outcome.raw());
    }
    assert_eq!(state(&path)?,before);
    Ok(())
}
}

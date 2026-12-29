    // Test host continuation. Intent pins are supplied by the independent controller.
    // The recovering journal is never an authority for an anchor or a state snapshot.
    let action = a[9].as_str();
    let recovery = matches!(action, "resume" | "link" | "legacy");
    let shadow = action == "shadow";
    if a.len()!=13 || (!shadow && start+1!=stop)
        || (shadow && start!=0) || !(shadow || recovery || matches!(action,"advance"|"crash")) {
        return Err("unsupported phase".into());
    }
    let journal = directory.join("journal");
    let rolling = |count:u64| events.iter().take(count as usize)
                                    .fold(Digest32::ZERO,|acc,v|prefix(acc,v));
    if start>0 {
        store.reopen(start,&a[7],rolling(start))?;
    } else if a[7]!="new" {return Err("missing initial floor".into());}
    let mut expected = None;
    if !shadow && action!="legacy" {
        let mut pending=Store{directory:directory.join("intent"),identity,
            current:None,frozen:store.frozen.clone(),prepared:None,calls:0,interrupt:false};
        pending.reopen(stop,&a[10],rolling(stop))?;
        expected=pending.current;
        if recovery {store.prepared=Some(pending.frozen);}
        let destination=directory.join(format!("{stop}.frame"));
        if destination.exists() && (!recovery ||
              Digest32::of_bytes(&fs::read(destination)?).to_string()!=a[10]) {
            return Err("unexpected destination".into());
        }
    }
    let shared=Shared::new(std::cell::RefCell::new(store));
    let witness=Witness(shared.clone());
    let mut f=OpenOptions::new().read(true).write(true)
        .create_new(start==0 && !recovery).open(&journal)?;
    if !shadow && action!="legacy" {
        // Compare the exact *same descriptor* before giving it to any recovery path.
        // The test harness provides exclusive single-writer access for this whole run.
        let len = f.metadata()?.len();
        if len > 1<<20 {return Err("journal over cap".into());}
        let actual=Digest32::of_reader(&mut f,len)?;
        if actual.to_string()!=a[if recovery {12} else {11}] {
            return Err("journal differs from external prefix".into());
        }
        f.rewind()?;
    }
    let runtime=if let Some(anchor)=witness.current()?{
        NeuronRuntime::recover(f,native,scope(),32,cfg.clone(),anchor,witness.clone())?
    }else if recovery && action!="legacy" {
        let first = expected.ok_or("independent first intent missing")?;
        NeuronRuntime::recover_bootstrap_anchored(f,native,scope(),32,cfg.clone(),first,witness.clone())?
    }else{
        NeuronRuntime::bootstrap(f,native,scope(),32,cfg.clone(),witness.clone())?
    };
    let ctrl=Control{model:network,heads,cfg,store:shared.clone()};
    let mut owner=AgentdNeuronOwner::new(runtime,ctrl);
    if recovery {
        if action=="legacy" {return Err("unexpected unguarded recovery".into());}
        if witness.current()?!=expected || owner.runtime().current_anchor()?!=expected
            || shared.borrow().calls!=0 || shared.borrow().prepared.is_some() {
            return Err("unconfirmed witness".into());
        }
    } else {
        for seq in start+1..=stop {
            let checkpoint=witness.current()?.map_or(Digest32::ZERO,|q|q.checkpoint_digest);
            let e=input(seq,checkpoint,events[(seq-1) as usize].clone(),generation);
            let out=owner.tick(e)?;
            if !out.tick.abstain || !out.signal.abstain || out.signal.authority.grants_any() {
                return Err("unexpected authority".into());
            }
            if out.tick.checkpoint_after!=witness.current()?.ok_or("missing anchor")?.checkpoint_digest {
                return Err("checkpoint mismatch".into());
            }
        }
        if !shadow && witness.current()?!=expected {return Err("intent mismatch".into());}
    }
    let final_anchor = owner.runtime().current_anchor()?.ok_or("empty runtime")?;
    assert_eq!(final_anchor.sequence,stop);
    let mark = Digest32::of_bytes(&fs::read(directory.join(format!("{stop}.frame")))?);
    let body = Digest32::of_bytes(&fs::read(&journal)?);
    if !shadow && (mark.to_string()!=a[10] || body.to_string()!=a[12]) {
        return Err("postcondition".into());
    }
    println!("checked {stop} {mark} {body} {} {} {identity}",final_anchor.checkpoint_digest,shared.borrow().calls);
    Ok(())
}

// Synchronize precisely with a parent SIGKILL. No panic/unwind or graceful shutdown.
fn barrier(source:&std::path::Path, phase:&str) -> Result<(),std::io::Error>{
    if std::env::args().nth(9).as_deref()==Some(phase){
        std::io::stdout().flush()?;
        let mut signal=File::create_new(source.join("waiting"))?;
        signal.write_all(phase.as_bytes())?;
        signal.sync_all()?;
        loop {std::thread::park();}
    }
    Ok(())
}

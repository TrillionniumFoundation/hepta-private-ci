    let action=a[9].as_str();
    let recover=matches!(action,"resume"|"link");
    if a.len()!=12 || generation!=1 || stop<=start ||
        (recover && stop!=start+1) ||
        !(recover || matches!(action,"advance"|"crash"|"before"|"refuse")) {
        return Err("unsupported turn".into());
    }
    let prefix_at=|k:u64|events.iter().take(k as usize).fold(Digest32::ZERO,|prev,x|prefix(prev,x));
    if start>0 {
        store.reopen(start,&a[7],prefix_at(start))?;
    } else if a[7]!="new" {return Err("invalid floor".into());}
    let mut approved=None;
    if recover {
        let mut pending=Store{directory:directory.join("intent"),identity,current:None,
            frozen:store.frozen.clone(),prepared:None,calls:0,interrupt:false,permit:None};
        pending.reopen(stop,&a[10],prefix_at(stop))?;
        approved=pending.current;
        store.prepared=Some(pending.frozen);
        store.permit=Some((a[10].clone(),a[11].clone()));
        let final_path=directory.join(format!("{stop}.frame"));
        if final_path.exists() && Digest32::of_bytes(&fs::read(final_path)?).to_string()!=a[10] {
            return Err("unconfirmed destination".into());
        }
    }
    let shared=Shared::new(std::cell::RefCell::new(store));
    let witness=Witness(shared.clone());
    let mut f=OpenOptions::new().read(true).write(true)
        .create_new(start==0 && !recover).open(directory.join("journal"))?;
    let len=f.metadata()?.len();
    if len>1<<20 || Digest32::of_reader(&mut f,len)?.to_string()!=a[11] {
        return Err("wrong externally committed journal".into());
    }
    f.rewind()?;
    let runtime=if let Some(old)=witness.current()?{
        NeuronRuntime::recover(f,native,scope(),32,cfg.clone(),old,witness.clone())?
    } else if recover {
        let first=approved.ok_or("first seal required")?;
        NeuronRuntime::recover_bootstrap_anchored(f,native,scope(),32,cfg.clone(),first,witness.clone())?
    } else {
        NeuronRuntime::bootstrap(f,native,scope(),32,cfg.clone(),witness.clone())?
    };
    let ctrl=Control{model:network,heads,cfg,store:shared.clone()};
    let mut owner=AgentdNeuronOwner::new(runtime,ctrl);
    if recover {
        if owner.runtime().current_anchor()?!=approved || witness.current()?!=approved ||
           shared.borrow().calls!=0 || shared.borrow().prepared.is_some() {
            return Err("wrong restored state".into());
        }
        show(&directory,stop,approved.ok_or("missing restored state")?,0)?;
    }else{
        for seq in start+1..=stop {
            let checkpoint=witness.current()?.map_or(Digest32::ZERO,|q|q.checkpoint_digest);
            let e=input(seq,checkpoint,events[(seq-1) as usize].clone(),generation);
            let out=owner.tick(e)?;
            if !out.tick.abstain || !out.signal.abstain || out.signal.authority.grants_any() {
                return Err("unexpected authority".into());
            }
            let confirmed=witness.current()?.ok_or("missing confirmed state")?;
            if out.tick.checkpoint_after!=confirmed.checkpoint_digest ||
                    owner.runtime().current_anchor()?!=Some(confirmed) {
                return Err("wrong confirmed state".into());
            }
            show(&directory,seq,confirmed,shared.borrow().calls)?;
        }
    }
    Ok(())
}

fn show(dir:&std::path::Path,seq:u64,anchor:JournalAnchor,calls:u64)->std::io::Result<()>{
    let f=Digest32::of_bytes(&fs::read(dir.join(format!("{seq}.frame")))?);
    let j=Digest32::of_bytes(&fs::read(dir.join("journal"))?);
    println!("confirmed {seq} {f} {j} {} {calls}",anchor.checkpoint_digest);
    std::io::stdout().flush()
}

fn stop_here(phase:&str)->std::io::Result<()>{
    if std::env::args().nth(9).as_deref()==Some(phase){
        println!("paused {phase}");
        std::io::stdout().flush()?;
        loop {std::thread::park();}
    }
    Ok(())
}

// Threat boundary: the supervisor trusts this process for its actual hidden
// vector and recurrence. Head arithmetic and the entire sparse side are external.
fn obtain_permit(s:&Store,r:&NeuronFeatureRequestV1,h:&[i64],scores:&[i64],next:&Frame)
    ->Result<(String,String),NeuronModelError>{
    let sequence=s.current.map_or(1,|q|q.sequence+1);
    let words:Vec<_>=next.values.iter().map(|v|v.to_bits()).collect();
    println!("intent {sequence} {} {} {:?}|{:?}|{:?}|{:?}",
             s.identity,r.input_digest,h,scores,s.frozen.forecast,words);
    std::io::stdout().flush().map_err(|_|NeuronModelError::Unavailable)?;
    let mut line=String::new();
    std::io::stdin().read_line(&mut line).map_err(|_|NeuronModelError::Unavailable)?;
    let grant:Vec<_>=line.split_whitespace().collect();
    if grant.len()!=3 || grant[0]!="durable" ||
        !grant[1..].iter().all(|x|x.len()==64 && x.bytes().all(|c|c.is_ascii_hexdigit())) {
        return Err(NeuronModelError::Rejected);
    }
    stop_here("before").map_err(|_|NeuronModelError::Unavailable)?;
    Ok((grant[1].to_owned(),grant[2].to_owned()))
}

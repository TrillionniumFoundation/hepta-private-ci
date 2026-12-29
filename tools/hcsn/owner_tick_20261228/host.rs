//! CLI research host using an unchanged pinned AgentdNeuronOwner.
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32,Generation,StableId};
use std::fs::{self,File,OpenOptions};
use std::io::{Read,BufReader,Write};
use std::error::Error;
mod model {include!("model.rs");include!("state.rs");}
use model::{Affine,Model};
mod neuron_runtime;
use neuron_runtime::AgentdNeuronOwner;
const Q:i64=1<<24;
mod witness;
use witness::{Frame,Store,Shared,Witness};
include!("settings.rs");
include!("control.rs");

fn main()->Result<(),Box<dyn Error>>{
    let a:Vec<String>=std::env::args().collect();
    let d:usize=a[1].parse()?;
    let n:usize=a[2].parse()?;
    assert!(matches!((d,n),(1024,24)|(2048,30)|(2560,38)));
    let directory=std::path::PathBuf::from(&a[3]);
    let path=directory.join("weight.f32");
    let size=path.metadata()?.len();
    assert_eq!(size as usize,4*((32+1)*d+4*n*(d+1)*d+28*(d+1)));
    let start:u64=a[5].parse()?;
    let stop:u64=a[6].parse()?;
    let generation:u64=a[8].parse()?;
    assert!(start<=stop && stop<=32 && generation>0);
    let bytes=fs::read(directory.join("events.i64"))?;
    assert_eq!(bytes.len(),stop as usize*256);
    let events:Vec<Vec<i64>>=bytes.chunks_exact(256).map(|row|row.chunks_exact(8)
        .map(|x|i64::from_le_bytes(x.try_into().unwrap())).collect()).collect();
    let mut file=File::open(&path)?;
    let digest=Digest32::of_reader(&mut file,size)?;
    assert_eq!(format!("{digest}"),a[4]);
    use std::io::Seek;
    file.rewind()?;
    let mut weights=BufReader::new(file);
    let network=Model::load(&mut weights,d,n);
    let mut headbytes=Vec::new();
    let mut heads=Vec::new();
    for _ in 0..7 {
        let layer=Affine::read(&mut weights,4,d);
        headbytes.extend(layer.weights.iter().chain(&layer.bias).flat_map(|z|z.to_le_bytes()));
        heads.push(layer);
    }
    assert_eq!(weights.read(&mut [0;1])?,0);
    let head=Digest32::of_bytes(&headbytes);
    let runtime_path=std::env::current_exe()?;
    let code=Digest32::of_reader(File::open(&runtime_path)?,runtime_path.metadata()?.len())?;
    let native=native_config(head,Generation::new(generation)?);
    let cfg=runtime_config(&native,digest,Digest32::of_parts(&[b"full32",digest.as_array()]),code);
    let identity=Digest32::of_parts(&[b"hcsn-snapshot-v1",digest.as_array(),native.digest()?.as_array(),
        code.as_array(),subject_hash().as_array(),objective().as_array(),&generation.to_le_bytes()]);
    let initial=Frame{values:network.snapshot(),forecast:[0;8],prefix:Digest32::ZERO};
    let mut store=Store{directory:directory.clone(),identity,current:None,frozen:initial,prepared:None,calls:0,interrupt:false};
    let journal=directory.join("journal");
    if start>0 {
        store.reopen(start,&a[7],events.iter().take(start as usize).fold(Digest32::ZERO,|acc,v|prefix(acc,v)))?;
    } else if a[7]!="new" {return Err("unknown initial state".into());}
    let shared=Shared::new(std::cell::RefCell::new(store));
    let witness=Witness(shared.clone());
    let f=OpenOptions::new().read(true).write(true).create_new(start==0).open(journal)?;
    let runtime=if let Some(anchor)=witness.current()?{
        NeuronRuntime::recover(f,native,scope(),32,cfg.clone(),anchor,witness.clone())?
    }else{
        NeuronRuntime::bootstrap(f,native,scope(),32,cfg.clone(),witness.clone())?
    };
    let ctrl=Control{model:network,heads,cfg,store:shared.clone()};
    let mut owner=AgentdNeuronOwner::new(runtime,ctrl);
    for seq in start+1..=stop{
        let checkpoint=witness.current()?.map_or(Digest32::ZERO,|q|q.checkpoint_digest);
        let e=input(seq,checkpoint,events[(seq-1) as usize].clone(),generation);
        let mut bad=e.clone();
        bad.subject_id=StableId::new("other")?;
        assert!(owner.tick(bad).is_err());
        if seq>1{
            let mut late=e.clone();
            late.monotonic_time_micros-=1000;
            assert!(owner.tick(late).is_err());
        }
        assert_eq!(shared.borrow().calls,seq-start-1);
        if seq==3{
            shared.borrow_mut().interrupt=true;
            assert!(matches!(owner.tick(e.clone()),Err(NeuronRuntimeError::WitnessAfterCommit{..})));
            assert_eq!(witness.current()?.unwrap().sequence,2);
            let mut different=e.clone();
            different.tick_id=StableId::new("unrelated")?;
            assert!(matches!(owner.tick(different),Err(NeuronRuntimeError::PendingReconciliation)));
        }
        let out=owner.tick(e.clone())?;
        assert!(out.tick.abstain && out.signal.abstain && !out.signal.authority.grants_any());
        assert_eq!((out.tick.confidence_ppm,out.tick.ood_ppm),(0,1_000_000));
        assert_eq!(out.model_runtime.weights_digest,digest);
        assert!(owner.tick(e).is_err());
        assert_eq!(shared.borrow().calls,seq-start);
        let anchor=witness.current()?.unwrap();
        assert_eq!(Some(anchor),owner.runtime().current_anchor()?);
        assert_eq!(out.tick.checkpoint_after,anchor.checkpoint_digest);
        let committed=fs::read(directory.join(format!("{seq}.frame")))?;
        println!("commit {seq} {} {} {} {} {} {}",anchor.checkpoint_digest,Digest32::of_bytes(&committed),
            out.tick.prediction_error_q24,out.tick.resource_receipt.execution_micros,
            out.model_runtime.resident_bytes,out.tick.activation_digest);
    }
    println!("done {start} {stop} {identity} {code}");
    Ok(())
}

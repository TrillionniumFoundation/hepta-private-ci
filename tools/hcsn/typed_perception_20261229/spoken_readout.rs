//! Real typed test owner, projected features only. The oracle is independent.
use super::*;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;
use std::path::Path;
use std::time::Instant;
const U:i64=1<<20;
const WIDTH:usize=11;
const INPUT:usize=256;
const FRAMES:usize=360*4;

struct SpeechEncoder;
impl CellInputEncoderV1<HcsnEventConfigV1> for SpeechEncoder {
 fn encode(&self,req:&CellEncodingRequestV1<'_,HcsnEventConfigV1>)->Result<CellEncodedInputV1,CellExecutionError>{
    if req.observation.len()!=INPUT*4 {return Err(CellExecutionError::InvalidInput)}
    let mut y=Vec::with_capacity(INPUT);
    for word in req.observation.chunks_exact(4) {
        let v=i64::from(u32::from_le_bytes(checked(word.try_into())));
        if !(0..=2*U).contains(&v){return Err(CellExecutionError::InvalidInput)}
        y.push((v-U)*16);
    }
    Ok(CellEncodedInputV1 {encoder_digest:req.encoder_digest,feature_vector_q24:y,
        consumed_bytes:req.observation.len(),truncated_bytes:0})
 }
}

fn distances(x:&[i64], head:&[i64]) -> Result<[i64;40],NeuronModelError>{
    if x.len()!=INPUT || head.len()!=40*INPUT ||
       x.iter().any(|v| !(-Q..=Q).contains(v) || v%16!=0) ||
       head.iter().any(|v| !(0..=12*U).contains(v)) {
        return Err(NeuronModelError::Rejected);
    }
    let mut ds=[0;40];
    for (j,row) in head.chunks_exact(INPUT).enumerate(){
        // Each squared term <= (12*2^20)^2 and total < 2^56.
        ds[j]=row.iter().zip(x).map(|(w,v)|{
            let delta=6*(v/16+U)-w;
            delta*delta
        }).sum();
    }
    Ok(ds)
}

fn margins(ds:[i64;40])->[i64;WIDTH]{
    let mut best=[i64::MAX;10];
    for (j,v) in ds.into_iter().enumerate(){best[j/4]=best[j/4].min(v);}
    let mut y=[0;WIDTH];
    for (j,own) in best.iter().enumerate(){
        let mut other=i64::MAX;
        for (i,&z) in best.iter().enumerate(){if i!=j {other=other.min(z);}}
        // Independent i128 rational vs the reduced HIA quotient.
        let d=i128::from(other-own);
        let denom=i128::from(6*U).pow(2);
        let scale=i128::from(8*Q);
        let a=((d.abs()*scale+denom/2)/denom).min(scale);
        y[j]=(a*d.signum()) as i64;
    }
    y
}

struct ReaderPort {
    head:Vec<i64>,
    cfg:NeuronRuntimeConfigV1,
    last:[i64;WIDTH],
    micros:Vec<u64>,
}
impl NeuronInferenceControlPort for ReaderPort {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)
        -> Result<NeuronFeatureReceiptV1,NeuronModelError> {
        let t=Instant::now();
        let c=&self.cfg;
        if r.model_id!=c.model_id || r.encoder_digest!=c.encoder_digest ||
           r.head_digest!=c.head_digest || r.weights_digest!=c.weights_digest ||
           r.expected_output_width as usize!=WIDTH {
            return Err(NeuronModelError::Rejected);
        }
        let ds=distances(&r.feature_vector_q24,&self.head)?;
        self.last=margins(ds);
        let us=t.elapsed().as_nanos().div_ceil(1000).max(1) as u64;
        self.micros.push(us);
        build_neuron_feature_receipt_v1(r,NeuronModelRuntimeTupleV1 {
            model_id:c.model_id.clone(), model_manifest_digest:c.model_manifest_digest,
            weights_digest:c.weights_digest, tokenizer_digest:c.tokenizer_digest,
            preprocessor_digest:c.preprocessor_digest,quantization_digest:c.quantization_digest,
            runtime_digest:c.runtime_digest,device_digest:c.device_digest,
        },NeuronFeatureObservationV1 {
            encoder_digest:c.encoder_digest,head_digest:c.head_digest,
            drive_q24:self.last.to_vec(),prediction_q24:vec![0;WIDTH],
            queue_age_micros:0,latency_micros:us,
            // Numerical payload accounting only, not process RSS.
            observed_memory_bytes:(self.head.len()*8) as u64,
            transient_allocation_bytes:((40+10+3*WIDTH)*8) as u64,
            status:NeuronFeatureTerminalStatusV1::Succeeded,
        }).map_err(|_| NeuronModelError::Rejected)
    }
}

fn check_file(dir:&Path,name:&str,n:usize,hash:&str)->Vec<u8>{
    let b=checked(std::fs::read(dir.join(name)));
    assert_eq!(b.len(),n);
    assert_eq!(Digest32::of_bytes(&b).to_string(),hash);
    b
}

fn run_model(tag:&str, pins:[&str;5]){
 let root=checked(std::env::var("HCSN_PROJECTED_ROOT"));
 let dir=Path::new(&root).join(tag);
 let [features,oracle,centroids,stream,physical]=pins;
 let obs=check_file(&dir,"inputs.bin",FRAMES*1024,features);
 let expected=check_file(&dir,"reference.bin",FRAMES*444,oracle);
 let bank=check_file(&dir,"head.bin",40*INPUT*8,centroids);
 let source=check_file(&dir,"stream.bin",32,stream);
 let physical_digest=Digest32::from_array(checked(source.as_slice().try_into()));
 assert_eq!(physical_digest.to_string(),physical);
 let mut identity=b"spoken.v1.projection.q20.centroids6.margin8.dt91.dt135".to_vec();
 identity.extend_from_slice(&source);
 identity.extend_from_slice(Digest32::of_bytes(&bank).as_array());
 let mut base=definition_event();
 base.bundle_digest=Digest32::of_bytes(&identity);
 base.state_schema_digest=d("HCSN.dual.clock.eleven.width.eight.words.q30");
 base.max_input_bytes=1024;
 base.max_resident_bytes=1<<20;
 base.native.model_digest=Digest32::of_bytes(&bank);
 base.native.width=WIDTH;
 base.native.normalization_digest=d("two.dct8.unit.q20.shifted");
 base.runtime.model_manifest_digest=base.bundle_digest;
 base.runtime.weights_digest=physical_digest;
 base.runtime.head_digest=base.native.model_digest;
 base.runtime.native_config_digest=checked(base.native.digest());
 base.runtime.encoder_digest=d("perception.dct8x16.x2.leu32.q20");
 base.runtime.normalization_digest=base.native.normalization_digest;
 base.runtime.input_feature_dimension=INPUT;
 base.runtime.state_width=WIDTH;
 base.runtime.resource_envelope.p95_latency_micros=250_000;
 base.runtime.resource_envelope.p99_latency_micros=1_000_000;
 base.candidates=(0..WIDTH).map(|j|CellCandidateV1 {
    candidate_id:if j==10{id("abstain")}else{id(&format!("digit-{j}"))},
    activation_index:j,
    kind:if j==10{CellCandidateKindV1::Abstain}else{CellCandidateKindV1::Action}
 }).collect();
 let mut model=ReaderPort {
    head:bank.chunks_exact(8).map(|b|i64::from_le_bytes(checked(b.try_into()))).collect(),
    cfg:base.runtime.clone(),last:[0;WIDTH],micros:Vec::with_capacity(FRAMES)
 };
 let (mut role,profile)=super::super::super::roles::describe(&base,CellRoleV1::Representation);
 role.capability_profile.update_mode=CellUpdateModeV1::InferenceOnly;
 let cfg=checked(base.bind_role(CellFamilyV1::Perception,&scope("run1"),role,profile));
 let encoder=CellRoleEncoderV1(&SpeechEncoder);
 let start=Instant::now();
 let mut choices=Vec::with_capacity(FRAMES);
 let mut bytes=0usize;
 let mut reopened=0;

 for i in 0..360 {
    let fixture=Fixture::new();
    let mut owner=checked(open_typed(&fixture,cfg.clone()));
    for j in 0..4 {
        let k=4*i+j;
        let now=(j as u64+1)*2_000_000;
        let mut input=request(&format!("obs-{k}"),now,0);
        input.deadline_micros=now+1_000_000;
        input.observation=obs[k*1024..(k+1)*1024].to_vec();
        input.candidates=cfg.candidates.iter().map(|c|CellCandidateMaskV1{
           candidate_id:c.candidate_id.clone(),allowed:true
        }).collect();
        let decision=commit(&mut owner,&cfg,&encoder,&mut model,input);
        let snapshot=checked(owner.snapshot(&scope("run1")));
        let state=snapshot.checkpoint.as_ref().unwrap_or_else(||panic!("missing state"));
        assert_eq!(state.sequence(),j as u64+1);
        assert_eq!(state.digest(),decision.checkpoint_after);
        assert_eq!(state.state_q30().len(),WIDTH);
        assert_eq!(decision.authority,AuthorityPosture::DENY_ALL);
        assert!(!decision.deadline_exceeded);
        assert_eq!(decision.cost.consumed_input_bytes,1024);
        assert_eq!(decision.cost.truncated_input_bytes,0);
        assert_eq!(decision.cost.checkpoint_bytes,600);
        let frame=&expected[k*444..(k+1)*444];
        let word=|pos:usize|u32::from_le_bytes(checked(frame[pos*4..(pos+1)*4].try_into()));
        for (h,signal) in state.signals_q24().enumerate(){
            assert_eq!(model.last[h],i64::from(word(h*10) as i32));
            for m in 0..8{assert_eq!(state.state_q30()[h][m],word(h*10+1+m));}
            assert_eq!(signal,i64::from(word(h*10+9) as i32));
        }
        let selected=cfg.candidates.iter().position(|c|c.candidate_id==decision.selected_candidate)
            .unwrap_or_else(||panic!("unknown decision"));
        assert_eq!(selected,word(110) as usize);
        choices.push(selected as u8);
        if j%2==1{
            drop(owner);
            let log=checked(std::fs::read(fixture.0.join(JOURNAL_FILE)));
            owner=checked(open_typed(&fixture,cfg.clone()));
            assert_eq!(snapshot,checked(owner.snapshot(&scope("run1"))));
            assert_eq!(log,checked(std::fs::read(fixture.0.join(JOURNAL_FILE))));
            if j==3 {bytes+=log.len();}
            reopened+=1;
        }
    }
 }
 let wall=start.elapsed().as_micros();
 assert_eq!(model.micros.len(),FRAMES);
 assert_eq!(reopened,720);
 model.micros.sort_unstable();
 let p=|n:usize|model.micros[(FRAMES*n).div_ceil(100)-1];
 println!("HCSN,{tag},{FRAMES},{reopened},{bytes},{wall},{},{},{},{},{}",p(50),p(95),p(99),p(100),Digest32::of_bytes(&choices));
}

#[test]
fn invalid_head_grid_and_tie_rejection(){
    let mut x=vec![0;INPUT];
    let mut h=vec![6*U;40*INPUT];
    assert_eq!(margins(checked(distances(&x,&h))),[0;WIDTH]);
    x[0]=1;
    assert!(distances(&x,&h).is_err());
    x[0]=Q+16;
    assert!(distances(&x,&h).is_err());
    x[0]=0;
    h[0]=12*U+1;
    assert!(distances(&x,&h).is_err());
    assert!(distances(&x,&h[1..]).is_err());
}

#[test]
fn projected_0_1b(){run_model("0.1B",["1c22b68fafb54c73b3cc0fdf601a87c3edacaab01f77558695f1429880d0827a","a9539aa8a03732a584b333989d43e6f0652d399bd72afb61faf1fa79674cd9f2","0bbc87d9ed369147445386ce2b76f5ad277ee71634cb73467d71d8c223614635","b0ccb691d6d30463459a52fcbbf9212bb0c00d8d5fdac52248207a1a89966fc3","a0f6aebc5584e6dfc89e4c23de3c7af024dab4515ffc78bb85eddfbd41129eca"]);}

#[test]
fn projected_0_5b(){run_model("0.5B",["85ecd856381a4bb399895ecc098e7938f070325c49a1616c04ad0708535923c8","49d4fca82915f28dc7a49366d39d98c9495fccce1f16273c994cf2691750a708","85e5b405bce09198a190e7401e70680d21a4a294b3d0ce3d62ded46911c12612","77eacff1fa3fccb6b5ca709b9dbe9a6337b654fb9c3160cb47eb2029f516a7a5","e37d5c0381f4dcdf7fdad3d2a3ca958b1ee7f4b7f0136094ddd8dc01278b54a4"]);}

#[test]
fn projected_1b(){run_model("1B",["0d3cad835fac4f2bc777fd1c4e71fa9f03dadb36fdb1d14e65f0cf95de244bd2","4c14ec265ee75d564d57935a443b22856b0da75a3ade875782c84836c7b352fa","d52190016944e5b0dc1b4be46e840cf1af71fdf842bbadd82fc687b324955d23","eeb2db8b806ae3a79c3ca0924b6a36fbb02dea530a75280417a77a20584a7278","460582ee4c9795bc4a8103e26544b4bccd129b5087468dcbe14134ce5dfe5878"]);}

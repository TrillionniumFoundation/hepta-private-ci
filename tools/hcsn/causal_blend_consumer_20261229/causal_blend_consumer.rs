//! Offline codex-hepta-intelligence integration test. No production dependency changes.
use codex_hepta_learning_artifacts as art;
use art::LearningIterationObservationV1 as Obs;
use art::LearningIterationCoordinatorV1 as Coordinator;
use art::CellParameterBundleOwnerV1 as Owner;
use art::CellParameterBundleV1 as Parameters;
use art::CellCompatibilityBundleV1 as Bundle;
use art::CellParameterBundleReceiptV1 as Ack;
use codex_hepta_neuron::*;
use codex_hepta_infer_core::{
    NeuronFeatureObservationV1, NeuronFeatureReceiptV1, NeuronFeatureRequestV1,
    NeuronFeatureTerminalStatusV1,
    build_neuron_feature_receipt_v1,verify_neuron_feature_receipt_v1,
};
use codex_hepta_infer_core::NeuronModelRuntimeTupleV1;
use codex_hepta_types::{AuthorityPosture,Digest32,Generation,StableId};
use std::fs;
use std::io::Write;
use std::process::{self,Command,Stdio};
use std::time::{Duration,Instant};

const Q:i64=1<<24;

fn checked<T,E:std::fmt::Debug>(v:Result<T,E>)->T {v.expect("offline fixture")}
fn id(s:&str)->StableId {checked(StableId::new(s))}
fn sha(b:&[u8])->Digest32 {Digest32::of_bytes(b)}
fn d(s:&str)->Digest32 {sha(s.as_bytes())}
fn gen_of(n:u64)->Generation {checked(Generation::new(n))}
fn join(tag:&str,parts:&[Digest32])->Digest32 {
    let mut b=tag.as_bytes().to_vec();
    for part in parts {b.extend_from_slice(part.as_array());}
    sha(&b)
}
fn put(name:&str,raw:&[u8]){
    let mut out=checked(fs::OpenOptions::new().write(true).create_new(true).open(name));
    checked(out.write_all(raw));checked(out.sync_all());
}
fn read(name:&str)->Vec<u8>{checked(fs::read(name))}


struct Rows<'a>(&'a [u8]);
impl<'a> Rows<'a> {
    fn take(&mut self, n:usize)->&'a [u8] {
        let (x, rest)=self.0.split_at(n);
        self.0=rest;
        x
    }
    fn byte(&mut self)->usize {self.take(1)[0] as usize}
    fn two(&mut self)->usize {u16::from_be_bytes(self.take(2).try_into().unwrap()) as usize}
    fn pin(&mut self)->Digest32 {
        let text=self.take(32).iter().map(|c|format!("{c:02x}")).collect::<String>();
        let pin:Digest32=text.parse().expect("digest");
        assert!(!pin.is_zero());
        pin
    }
}

#[derive(Default)]
struct Evidence {
    brier:[f64;2], missed:[usize;2], fp:[usize;2], added:Vec<usize>, saved:usize,
}
impl Evidence {
    fn verdict(&self)->Evaluation {
        if self.brier[1] < self.brier[0] && self.added.is_empty() && self.missed[1]<=self.missed[0] {
            Evaluation::Qualified
        } else {Evaluation::NoUpdate}
    }
}

struct Event(Vec<i64>);

impl Event {
    fn bytes(&self)->Vec<u8> { self.0.iter().flat_map(|v|v.to_be_bytes()).collect() }
}
impl CellInputEncoderV1 for Event {
    fn encode(&self,r:&CellEncodingRequestV1<'_>)->Result<CellEncodedInputV1,CellExecutionError>{
        if self.0.len()!=40 || r.observation!=self.bytes().as_slice() ||
           !self.0[..32].iter().all(|v|(-Q..=Q).contains(v)) {
            return Err(CellExecutionError::EncodingMismatch);
        }
        Ok(CellEncodedInputV1{encoder_digest:r.encoder_digest,feature_vector_q24:self.0.clone(),
                                consumed_bytes:r.observation.len(),truncated_bytes:0})
    }
}

struct PhysicalPort<'a> {
    runtime: &'a NeuronRuntimeConfigV1,
    expected: &'a Event,
    model: &'a Track,
    state: Vec<[i64;2]>,
    generation: usize,
    scores: Option<[f32;28]>,
    saved: Option<NeuronFeatureReceiptV1>,
    lose_reply: bool,

}

impl NeuronInferenceControlPort for PhysicalPort<'_> {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)
        ->Result<NeuronFeatureReceiptV1,NeuronModelError>{
        let c=self.runtime;
        if self.saved.is_some() || self.scores.is_some()
            || r.generation!=c.generation || r.model_id!=c.model_id
            || r.encoder_digest!=c.encoder_digest || r.weights_digest!=c.weights_digest
            || r.head_digest!=c.head_digest || r.expected_output_width!=8
            || r.feature_vector_q24!=self.expected.0 || r.feature_vector_q24.len()!=40 {
            return Err(NeuronModelError::Rejected);
        }
        let runtime=NeuronModelRuntimeTupleV1{
            model_id:c.model_id.clone(), model_manifest_digest:c.model_manifest_digest,
            weights_digest:c.weights_digest, tokenizer_digest:c.tokenizer_digest,
            preprocessor_digest:c.preprocessor_digest, quantization_digest:c.quantization_digest,
            runtime_digest:c.runtime_digest,device_digest:c.device_digest,
        };
        let scores=self.model.run(&r.feature_vector_q24[..32],&mut self.state,self.generation);
        self.scores=Some(scores);
        let observation=NeuronFeatureObservationV1{
            encoder_digest:c.encoder_digest,head_digest:c.head_digest,
            drive_q24:scores[..8].iter().map(|s|(*s*Q as f32).round() as i64).collect(),
            prediction_q24:r.feature_vector_q24[32..].to_vec(),
            // These four values are the host test policy's fixture fields only.
            observed_memory_bytes:4096, transient_allocation_bytes:4096,
            queue_age_micros:3,latency_micros:20,status:NeuronFeatureTerminalStatusV1::Succeeded,
        };
        let receipt=checked(build_neuron_feature_receipt_v1(r,runtime,observation));
        assert_eq!(receipt.authority,AuthorityPosture::DENY_ALL);
        let mut wrong=r.clone();
        wrong.feature_vector_q24[8]^=1;
        assert!(verify_neuron_feature_receipt_v1(&wrong,&receipt).is_err());
        self.saved=Some(receipt.clone());
        if self.lose_reply {return Err(NeuronModelError::Indeterminate);}
        Ok(receipt)
    }
}



#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct ModelId { core: Digest32, head: Digest32, weights: Digest32 }

// The input model is immutably borrowed for the lifetime of the inspected identities.
struct Loaded<'a> { model:&'a Track, ids:[ModelId;2] }


#[derive(Clone, Debug, Eq, PartialEq)]
struct Memory { pairs: Vec<[i64;2]>, previous: [i64;8] }

impl Memory {
    fn cold(_m:&Track)->Self { Self { pairs:vec![[0,0];9],previous:[0;8] } }

    fn bytes(&self)->Vec<u8> {
        let mut b = Vec::with_capacity(8*self.pairs.len()+32);
        for &n in self.pairs.iter().flatten() {
            assert!((0..=Q).contains(&n));
            b.extend_from_slice(&(n as u32).to_be_bytes());
        }
        for n in self.previous {
            assert!((-8*Q..=8*Q).contains(&n));
            b.extend_from_slice(&(n as i32).to_be_bytes());
        }
        b
    }

}

struct Session<'a> {
    model:&'a Track, index:usize, def:CellDefinitionV1, input:CellStepInputV1,
    owner:CellPartitionOwnerV1, memory:Memory,
}

impl Session<'_> {
    fn tick(&mut self,t:usize,event:&[i64;32])->(CellDecisionReceiptV1,[f32;28]) {
        let mut values=event.to_vec();
        values.extend_from_slice(&self.memory.previous);
        let encoder=Event(values);
        let mut req=self.input.clone();
        req.operation_id=id(&format!("handoff:{t}"));
        let now=10+10*t as u64;
        req.monotonic_micros=now;
        req.observation=encoder.bytes();
        for c in &mut req.candidates {c.allowed=c.candidate_id==id("abstain");}
        let step=checked(enter_cell_step(&self.def,&self.owner,&encoder,req.clone(),now));
        let CellStepEntryV1::Ready(prepared)=step else {panic!("early replay")};
        let mut port=PhysicalPort { runtime:&self.def.runtime, expected:&encoder, model:self.model,
            state:self.memory.pairs.clone(), generation:self.index, scores:None, saved:None,
            lose_reply:false };
        let mut clock=now;
        let value=checked(infer_cell_with_clock(*prepared,&mut self.owner,&mut port,||{clock+=1;clock}));
        let proposal=checked(decide_cell(value,now+4));
        let receipt=checked(commit_cell_step(&mut self.owner,proposal,now+5));
        assert_eq!(receipt.authority,AuthorityPosture::DENY_ALL);
        assert_eq!(receipt.selected_candidate,id("abstain"));
        assert_eq!(receipt.representation.prediction_q24.as_slice(),self.memory.previous.as_slice());
        let retry=checked(enter_cell_step(&self.def,&self.owner,&encoder,req,now+6));
        let CellStepEntryV1::Replayed(saved)=retry else {panic!("duplicate execution")};
        assert_eq!(*saved,receipt);
        let scores=port.scores.expect("physical execution");
        let y=scores.map(|v|(v*Q as f32).round() as i64);
        assert_eq!(receipt.representation.drive_q24.as_slice(),&y[..8]);
        self.memory.pairs=port.state;
        for i in 0..4 {
            self.memory.previous[i]=2*y[8+i]-Q;
            self.memory.previous[i+4]=y[4+i];
        }
        (receipt,scores)
    }
}


struct Edit(Option<Digest32>);
impl CellUpdatePortV1 for Edit {
    fn propose(&mut self,r:&CellUpdateRequestV1)->Result<CellUpdateOutcomeV1,CellExecutionError> {
        let Some(target)=self.0 else {return Ok(CellUpdateOutcomeV1::NoUpdate)};
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id:r.proposal_id.clone(),base_bundle_digest:r.base_bundle_digest,
            dataset_digest:r.dataset_digest,credit_profile_digest:r.credit_profile_digest,
            trainable_mask_digest:r.trainable_mask_digest,candidate_artifact_digest:target,
            candidate_generation:r.candidate_generation,changed_parameters:r.trainable_parameters.clone(),
            executed_steps:1,elapsed_micros:1,peak_working_bytes:256,
            authority:AuthorityPosture::DENY_ALL,
        })))
    }
}




fn definition(key:ModelId,b:&Bundle)->CellDefinitionV1{
    let c=&b.components;
    assert_eq!(key.head,c.heads);
    let native=SparseConfig{model_digest:key.head,normalization_digest:c.normalizer,
        generation:b.generation,width:8,top_k:1,temporal_decay_q24:Q/2,inhibition_gain_q24:Q,
        inhibition:vec![],activity_decay_q24:0,target_activity_q24:Q/8,threshold_rate_q24:Q/8,
        threshold_min_q24:-Q,threshold_max_q24:Q,eligibility_decay_q24:Q/2};
    let runtime=NeuronRuntimeConfigV1{
        config_id:id("config"),generation:native.generation,model_id:id("hcsn:full"),
        model_manifest_digest:key.core,encoder_digest:c.encoder,head_digest:key.head,
        weights_digest:key.weights,tokenizer_digest:c.tokenizer,preprocessor_digest:d("raw32"),
        quantization_digest:c.numeric_profile,runtime_digest:d("recorded:cpu"),device_digest:d("cpu"),
        normalization_digest:c.normalizer,native_config_digest:checked(native.digest()),
        input_feature_dimension:40,state_width:8,modulator_dimension:1,
        calibration:NeuronCalibrationProfileV1{calibration_artifact_digest:c.calibration,
            ood_artifact_digest:d("ood"),generation:native.generation,valid_from_sequence:1,
            expires_after_sequence:32,zero_confidence_error_q24:16*Q,maximum_in_domain_error_q24:8*Q,
            minimum_confidence_ppm:500_000,maximum_ood_ppm:500_000,minimum_active_ppm:100_000,
            maximum_active_ppm:300_000,maximum_projection_count:8,measured_ece_ppm:1000,
            maximum_ece_ppm:50_000,measured_false_acceptance_ppm:1000,maximum_false_acceptance_ppm:20_000},
        resource_envelope:NeuronResourceEnvelopeV1{p95_latency_micros:1000,p99_latency_micros:2000,
            transient_allocation_bytes:16384,checkpoint_bytes:8192,write_amplification_ppm:4_000_000},
    };
    CellDefinitionV1{cell_id:id("cell"),bundle_digest:checked(b.digest()),state_schema_digest:c.state_schema,
        runtime,native,candidates:vec![
            CellCandidateV1{candidate_id:id("inspect"),activation_index:0,kind:CellCandidateKindV1::Action},
            CellCandidateV1{candidate_id:id("abstain"),activation_index:4,kind:CellCandidateKindV1::Abstain}],
        max_input_bytes:320,max_queue_age_micros:1000,max_resident_bytes:16384}
}
fn partition(run:&str)->art::CellStatePartitionV1{
    art::CellStatePartitionV1{principal_id:id("principal"),agent_id:id("agent"),cell_id:id("cell"),run_id:id(run)}
}
fn cold<'a>(model:&Loaded<'a>,idx:usize,b:&Bundle,run:&str,frontier:Digest32)->Session<'a>{
    let def=definition(model.ids[idx],b);
    let p=partition(run);
    let scope=CellScopeV1{agent_id:p.agent_id,cell_id:p.cell_id,run_id:p.run_id,principal_digest:d("principal")};
    let input=CellStepInputV1{scope:scope.clone(),source_frontier:frontier,operation_id:id("start"),
        objective_digest:d("objective"),ndu_snapshot_digest:d("test:ndu"),monotonic_micros:10,
        deadline_micros:500,observation:vec![],candidates:def.candidates.iter().map(|x|
            CellCandidateMaskV1{candidate_id:x.candidate_id.clone(),allowed:x.candidate_id==id("abstain")}).collect()};
    let mut owner=checked(CellPartitionOwnerV1::new(1,16));
    checked(owner.admit(scope,&def,frontier,1));
    Session{model:model.model,index:idx,def,input,owner,memory:Memory::cold(model.model)}
}


fn object(name:&str,hash:Digest32,bytes:usize)->art::CasArtifactRefV1{
    art::CasArtifactRefV1{artifact_id:id(name),content_digest:hash,encoded_size_bytes:bytes as u64,
        manifest_digest:d(&format!("hcsn.object.v1:{name}:{hash}:{bytes}")),
        compatibility_digest:d(&format!("hcsn.object.v1:{name}:{bytes}"))}
}

fn parameters(m:&Track,k:usize,parent:Option<&Parameters>)->Parameters{
    let base=object("codebook",m.pins[0],4*(4*m.width+1));
    let input=object("adapter",m.pins[1],4*32*m.width);
    let head=object("readout",sha(&m.artifact[k]),m.artifact[k].len());

    let component=|name:&str,a:art::CasArtifactRefV1,clone:bool|art::CellComponentRefV1{
        component_id:id(name),mode:if clone {art::CellComponentModeV1::Cloned}
            else {art::CellComponentModeV1::Reinitialized},
        source_artifact_digest:clone.then_some(a.content_digest),
        compatibility_digest:a.compatibility_digest,artifact:a};
    let title=if k==0 {"bundle:g1"} else {"bundle:g2"};
    let mut p=Parameters{bundle_id:id(title),identity:art::CellIdentityV1{
        cell_id:id("cell"),child_id:id(title),scope_digest:d("principal:agent:cell"),
        generation:gen_of(k as u64+1),lineage_digest:Digest32::ZERO},
        parent_predecessor:parent.map(|a|art::CellBundlePredecessorV1{
            bundle_id:a.bundle_id.clone(),bundle_digest:a.bundle_digest,
            generation:a.identity.generation,lineage_digest:a.identity.lineage_digest}),
        shared_base:base.clone(),adapter:component("input",input.clone(),parent.is_some()),
        head:component("readout",head.clone(),false),state_schema_digest:d("prefix9.previous8"),
        optimizer_lineage_digest:d(if k==0 {"direct-genesis"}else{RULE}),
        artifact_manifest:checked(art::CellArtifactManifestV1::from_entries(id(title),vec![base,input,head])),
        rollback_target:None,bundle_digest:Digest32::ZERO};
    checked(p.seal());checked(p.validate());p
}
fn compatible(p:&Parameters,previous:Option<&Bundle>,dataset:Digest32,profile:Digest32)->Bundle{
    let before=previous.map(|b|checked(b.digest()));
    Bundle{artifact_id:p.bundle_id.clone(),generation:p.identity.generation,
        components:art::CellBundleComponentsV1{
            base:p.shared_base.content_digest,organ_adapter:None,cell_adapter:Some(p.adapter.artifact.content_digest),
            heads:p.head.artifact.content_digest,composition:d("recorded28.dual-head"),
            encoder:d("raw32.previous8"),tokenizer:d("numeric"),normalizer:d("identity"),
            calibration:d("test:calibration"),numeric_profile:d("FP32.Q24"),output_schema:d("drive8.pred8"),
            state_schema:p.state_schema_digest,state_semantics:d("prefix9.previous8")},
        rollback_predecessor:before,
        training_lineage:before.map(|source_bundle|art::CellTrainingLineageV1{
            source_bundle,dataset,update_rule:d(if p.rollback_target.is_some(){"rollback"}else{RULE}),
            evaluation_profile:profile})}
}

fn receipt(r:&CellDecisionReceiptV1)->Digest32{
    assert_eq!(r.authority,AuthorityPosture::DENY_ALL);
    assert_eq!(r.selected_candidate,id("abstain"));
    join("cell.consumer.receipt.v1",&[r.scope.digest(),r.source_frontier,r.bundle_digest,
        r.semantic_request_digest,r.operation_digest,r.checkpoint_before,r.checkpoint_after,r.model_output_digest])
}
fn begin(b:&Bundle,task:Digest32,selected:Digest32,profile:Digest32)
    ->(Coordinator,art::FrozenLearningScopeV2){
    let req=art::LearningIterationRequestV1{
        operation_id:id("candidate"),principal_id:id("principal"),agent_id:id("agent"),
        cell_id:id("cell"),source_run_id:id("source"),completed_task_receipt:task,
        selected_artifact_digest:selected,evaluation_profile:profile,selected_bundle:b.clone(),
        envelope:art::IterationEnvelopeV1{envelope_id:id("offline"),base_commit:d("f49b329c"),
            base_tree:d("0a492d6f"),objective_digest:d("objective"),grammar_digest:d("HCSN"),
            maximum_files:1,maximum_diff_bytes:65536,maximum_candidates:1,
            maximum_parallel_sandboxes:1,expiry_unix_seconds:1000},
        budget:art::LearningIterationBudgetV1{maximum_dataset_rows:1,maximum_dataset_bytes:16384,
            maximum_training_steps:1,maximum_training_milliseconds:1,maximum_artifact_bytes:65536}};
    let actors=art::LearningIterationOwnersV1{
        evidence_trust_digest:d("local-fixture:no-external-authority"),experience:id("experience"),
        dataset:id("dataset"),trainer:id("trainer"),evaluator:id("evaluation"),
        proposal:id("proposal"),selector:id("selector"),next_use_observer:id("observer")};
    let mut wrong=actors.clone();wrong.evaluator=actors.trainer.clone();
    assert!(matches!(Coordinator::new(req.clone(),wrong),Err(art::LearningIterationError::OwnerConflict)));
    let scope=checked(art::FrozenLearningScopeV2::freeze(&req,&actors,art::LearningUpdateScopeV2::Cell,d(RULE)));
    let c=checked(checked(Coordinator::new(req,actors)).with_frozen_scope(scope.clone()));
    (c,scope)
}
fn observation(c:&Coordinator,o:Obs,proof:Digest32)->art::LearningIterationReceiptV1{
    let s=c.snapshot();
    art::LearningIterationReceiptV1{operation_id:s.request.operation_id.clone(),
        predecessor:s.head_digest,actor_id:s.owners.owner(o.stage()).clone(),evidence_digest:proof,
        observed_unix_seconds:s.receipts.len() as u64+1,observation:o}
}
fn emit(c:&mut Coordinator,o:Obs,proof:Digest32){
    let next=observation(c,o,proof);
    let mut wrong=next.clone();wrong.actor_id=id("unknown");
    let before=c.snapshot().clone();
    assert_eq!(c.record(wrong,50),Err(art::LearningIterationError::WrongOwner));
    assert_eq!(*c.snapshot(),before);
    let head=checked(c.record(next.clone(),50));
    assert_eq!(head,sha(&checked(art::learning_iteration_receipt_signing_bytes_v1(&next))));
    assert_eq!(checked(c.record(next,50)),head);
}
fn suggest(source:&Session<'_>,dataset:Digest32,weights:Digest32)->Digest32{
    let name=id("hcsn.pred.guarded.readout");
    let mut mask=b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(name.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(name.as_str().as_bytes());
    let request=CellUpdateRequestV1{proposal_id:id("candidate"),scope:source.input.scope.clone(),
        base_bundle_digest:source.def.bundle_digest,source_frontier:source.input.source_frontier,
        dataset_digest:dataset,dataset_bytes:source.memory.bytes().len() as u64,
        credit_profile_digest:d("local-fixture:no-credit"),trainable_mask_digest:sha(&mask),
        trainable_parameters:vec![name],from_generation:gen_of(1),candidate_generation:gen_of(2),
        budget:CellUpdateBudgetV1{maximum_dataset_bytes:16384,maximum_steps:1,
            maximum_elapsed_micros:1,maximum_working_bytes:256}};
    let result=checked(propose_cell_update(&source.def,&source.owner,&mut Edit(Some(weights)),&request));
    let CellUpdateOutcomeV1::Candidate(candidate)=result else {panic!("missing candidate")};
    assert_eq!(candidate.candidate_artifact_digest,weights);
    assert_eq!(candidate.authority,AuthorityPosture::DENY_ALL);
    join("proposal",&[candidate.base_bundle_digest,candidate.dataset_digest,candidate.trainable_mask_digest,weights])
}
fn current(owner:&Owner,r:&Ack,p:&Parameters,b:&Bundle)->bool{
    owner.replay_receipt(r).is_ok() && owner.head_digest()==r.head_digest &&
    owner.current()==Some(p) && p.validate().is_ok() && r.bundle_digest==p.bundle_digest &&
    p.identity.generation==b.generation && p.bundle_id==b.artifact_id &&
    p.shared_base.content_digest==b.components.base && p.head.artifact.content_digest==b.components.heads &&
    Some(p.adapter.artifact.content_digest)==b.components.cell_adapter &&
    p.state_schema_digest==b.components.state_schema && r.authority==AuthorityPosture::DENY_ALL
}
fn reset(m:&Track,old:&Bundle,new:&Bundle,run:&str)->art::CellBundleCutoverPlanV1{
    let checkpoint=sha(&Memory::cold(m).bytes());
    let make=|t|art::prepare_cell_bundle_cutover_v1(id(run),id("state-owner"),partition(run),old,new,t);
    assert_eq!(make(art::CellStateTransitionV1::Preserve{checkpoint}),
        Err(art::CellBundleError::IncompatiblePreservedState));
    checked(make(art::CellStateTransitionV1::Reset{initializer:d("HCSN:cold:v1"),target_checkpoint:checkpoint}))
}

use art::LearningEvaluationDispositionV1 as Evaluation;
const RULE:&str="hcsn.paired.half.project.v1";
const EXAMPLE:&str="blend_consumer";
const ROLE:&str="HCSN_BLEND_CHILD";
const ARCHIVE:&str="fa59b52f17577b4b2897b94e4225098905eaf977e4962501c54ec07e2d40c2b5";

// Q24 ready-state update and independent one-step counts on the observed prefix only.
fn expert(prefix:&[u8],method:u8)->f64 {
    assert!(!prefix.is_empty() && prefix.iter().all(|t|*t<=1));
    if method==2 {
        let now=*prefix.last().unwrap();
        let mut count=0; let mut failures=0;
        for w in prefix.windows(2) {
            if w[0]==now {count+=1;if w[1]==0 {failures+=1;}}
        }
        return 1.0-(0.5+failures as f64)/(1.0+count as f64);
    }
    assert_eq!(method,1);
    let mut weights=[0.55,0.30,0.10,0.05];
    let low=[0.002,0.02,0.15,0.65];
    let high=[0.45,0.80,0.85,0.998];
    let pi=[0.01,0.10,0.50,0.99];
    let offset=[1575485_i64,1599078,1703936,1832387];
    let encode=|p:f64|((0.375+p/16.0)*Q as f64+0.5).floor() as i64;
    let decode=|a:i64|((a as f64/Q as f64-0.375)*16.).clamp(0.,1.);
    let mut a=pi.map(encode);
    for &bit in prefix {
        for k in 0..4 {
            let p=decode(a[k]);
            let mass=p*if bit==0 {high[k]}else{1.-high[k]};
            let likelihood=mass+(1.-p)*if bit==0 {low[k]}else{1.-low[k]};
            weights[k]*=likelihood;
            a[k]=(3*encode(mass/likelihood)+2)/4+offset[k];
        }
        let total=weights.iter().sum::<f64>();
        for w in &mut weights {*w/=total;}
    }
    1.-(0..4).map(|k|weights[k]*(low[k]+(high[k]-low[k])*decode(a[k]))).sum::<f64>()
}
fn quant(p:f64)->i64 {
    assert!((0.0..=1.0).contains(&p));
    (p*Q as f64+0.5).floor() as i64
}
fn qpair(parent:f64,side:f64,cost:usize)->[i64;2] {
    let x=quant(parent);let z=(x+quant(side)+1)/2;
    let u=match cost {1=>Q/2-1,5=>5*Q/6,_=>panic!("cost")};
    [z,if x<=u {z.min(u)}else{z.max(u+1)}]
}
fn fpair(parent:f64,side:f64,cost:usize)->[f32;2] {
    let raw=((parent+f64::from(side as f32))*0.5) as f32;
    let u=match cost {1=>0x3effffff,5=>0x3f555555,_=>panic!("cost")};
    let ceil=f32::from_bits(u);
    [raw,if parent<=f64::from(ceil){raw.min(ceil)}else{raw.max(f32::from_bits(u+1))}]
}
struct Panel {cost:usize,groups:usize,streams:Vec<(usize,Vec<u8>)>}
impl Panel {
    fn read(r:&mut Rows<'_>,cost:usize)->Self {
        assert_eq!(r.byte(),cost);
        let groups=r.byte();
        let streams=(0..r.byte()).map(|_|{
            let group=r.byte();let n=r.byte();let bits=r.take(n.div_ceil(8));
            assert!(group<groups && n>if cost==1 {4}else{8});
            (group,(0..n).map(|i|(bits[i/8]>>(i%8))&1).collect())
        }).collect();
        Self{cost,groups,streams}
    }
}
struct Audit {allow:bool,strict:bool,bytes:Vec<u8>}
fn evaluate(data:&Panel, raw:&[u8], method:u8, expected:&[u8], audit:&mut Audit) {
    let warm=if data.cost==1 {4}else{8};
    let mut r=Rows(raw);
    let mut pairs=Vec::new();
    for (group,bits) in &data.streams {
        let mut cases=Vec::new();
        for i in warm..bits.len() {
            let p=f64::from(f32::from_be_bytes(checked(r.take(4).try_into())));
            cases.push((p,expert(&bits[..i],method),bits[i]));
        }
        pairs.push((*group,cases));
    }
    assert!(r.0.is_empty());
    let mut proof=Rows(expected);
    for integer in [false,true] {
        let mut trace=Vec::new();
        let mut e=Evidence::default();
        let mut counts=vec![0;data.groups];
        let mut losses=vec![[0.0;2];data.groups];
        for (g,cases) in &pairs {
            let mut sq=[0.0;2];
            for &(p,side,y) in cases {
                let scores=if integer {
                    let pair=qpair(p,side,data.cost);
                    for value in pair {trace.extend_from_slice(&value.to_le_bytes());}
                    [quant(p) as f64/Q as f64,pair[1] as f64/Q as f64]
                } else {
                    let pair=fpair(p,side,data.cost);
                    for value in pair {trace.extend_from_slice(&value.to_le_bytes());}
                    [p,f64::from(pair[1])]
                };
                let alarm=scores.map(|z|if data.cost==1 {z<0.5}else{6.*(1.-z)>=1.});
                assert_eq!(alarm[0],alarm[1]);
                for j in 0..2 {
                    if y==0 && !alarm[j] {e.missed[j]+=1;}
                    if y==1 && alarm[j] {e.fp[j]+=1;}
                    sq[j]+=(scores[j]-y as f64).powi(2);
                }
            }
            counts[*g]+=1;
            for j in 0..2 {losses[*g][j]+=sq[j]/cases.len() as f64;}
        }
        for g in 0..data.groups {
            assert!(counts[g]>0);
            for j in 0..2 {e.brier[j]+=losses[g][j]/counts[g] as f64/data.groups as f64;}
        }
        let pin=proof.pin();
        assert_eq!(sha(&trace),pin,"paired forecast mismatch");
        audit.bytes.extend_from_slice(pin.as_array());
        for b in e.brier {
            let want=f64::from_be_bytes(checked(proof.take(8).try_into()));
            assert!((b-want).abs()<1e-13);
            audit.bytes.extend_from_slice(&b.to_be_bytes());
        }
        let n=proof.two();let f=proof.two();
        assert_eq!(e.missed,[n,n]);assert_eq!(e.fp,[f,f]);assert_eq!(e.saved,0);
        for count in [n,f] {audit.bytes.extend_from_slice(&(count as u64).to_be_bytes());}
        audit.allow &= e.verdict()==Evaluation::Qualified;
        audit.strict &= e.verdict()==Evaluation::Qualified && e.brier[0]>e.brier[1]+0.01;
    }
    assert!(proof.0.is_empty());
}

#[derive(Clone)]
struct Track {
    width:usize,pins:[Digest32;4],artifact:[Vec<u8>;2],
    workflows:[Digest32;3],input:[[u8;9];3],frames:[[[f32;28];9];3],selected:usize,
}
impl Track {
    fn key(&self,index:usize)->ModelId {
        let head=sha(&self.artifact[index]);
        ModelId{core:self.pins[3],head,weights:join("composite",&[self.pins[3],head])}
    }
    fn loaded(&self)->Loaded<'_>{Loaded{model:self,ids:[self.key(0),self.key(1)]}}
    fn run(&self,raw:&[i64],state:&mut [[i64;2]],index:usize)->[f32;28] {
        // The body outputs are recorded. Only the new head and Cell run in this process.
        let n=state.iter().position(|x|x[1]==0).expect("frame");
        let bits=&self.input[self.selected];
        for i in 0..n {assert_eq!(state[i],[bits[i] as i64,1]);}
        assert_eq!(raw[0],(2*(bits[n] as i64)-1)*Q);
        assert!(raw[1..].iter().all(|x|*x==0));
        state[n]=[bits[n] as i64,1];
        let mut frame=self.frames[self.selected][n];
        let method=self.artifact[index][0];
        if method!=0 {
            let cost=if self.selected==2 {5}else{1};
            let side=expert(&bits[..=n],method);
            frame[8]=qpair(frame[8] as f64,side,cost)[1] as f32/Q as f32;
        }
        frame
    }
}
fn fixture(which:usize,method:u8)->(Track,Audit){
    assert!(which<3 && (1..=2).contains(&method));
    let hex=format!("{}{}",include_str!("blend_a.hex").trim(),include_str!("blend_b.hex").trim());
    assert_eq!(hex.len(),99376);
    let raw:Vec<u8>=hex.as_bytes().chunks_exact(2).map(|x|checked(u8::from_str_radix(
         checked(std::str::from_utf8(x)),16))).collect();
    assert_eq!(sha(&raw).to_string(),ARCHIVE);
    let mut r=Rows(&raw);
    assert_eq!(r.take(8),b"HCSNBM01");
    let archive=r.pin();let kernel=r.pin();
    let mut workflows=[Digest32::ZERO;3];
    let mut input=[[0_u8;9];3];
    for i in 0..3 {workflows[i]=r.pin();input[i].copy_from_slice(r.take(9));}
    assert_ne!(workflows[0],workflows[1]);assert_ne!(workflows[0],workflows[2]);
    assert_ne!(workflows[1],workflows[2]);
    let panels=[Panel::read(&mut r,1),Panel::read(&mut r,5)];
    let mut selected=None;
    let mut audit=Audit{allow:true,strict:true,bytes:b"BLENDEVAL1".to_vec()};
    audit.bytes.extend_from_slice(sha(&raw).as_array());
    for i in 0..3 {
        let width=r.two();
        assert_eq!(width,[1024,2048,2560][i]);
        let pins:[Digest32;4]=std::array::from_fn(|_|r.pin());
        let frames=std::array::from_fn(|_|std::array::from_fn(|_|std::array::from_fn(|_|
            f32::from_be_bytes(checked(r.take(4).try_into())))));
        if which==i {
            let artifact=[0,method].map(|kind|{
                let mut b=vec![kind];
                b.extend_from_slice(b"BLEND-Q24-v1");
                for hash in [pins[2],pins[3],kernel,archive] {b.extend_from_slice(hash.as_array());}
                b
            });
            audit.bytes.extend_from_slice(sha(&artifact[1]).as_array());
            selected=Some(Track{width,pins,artifact,input,workflows,frames,selected:0});
        }
        for panel in &panels {
            let scores=r.take(if panel.cost==1 {4*256}else{4*2918});
            for candidate in [1,2] {
                let expected=r.take(104);
                if which==i && method==candidate {evaluate(panel,scores,method,expected,&mut audit);}
            }
        }
    }
    assert!(r.0.is_empty());
    audit.bytes.extend_from_slice(&[audit.allow as u8,audit.strict as u8]);
    (selected.unwrap(),audit)
}

fn observed<'a>(m:&'a Track,b:&Bundle,k:usize,run:&str,frontier:Digest32)
    ->(Session<'a>,CellDecisionReceiptV1,Vec<u32>){
    let bound=join("archive.request",&[m.workflows[m.selected],frontier,d(run)]);
    let mut dst=cold(&m.loaded(),k,b,run,bound);
    let mut bits=vec![];
    let mut last=None;
    for i in 0..9 {
        let mut input=[0_i64;32];input[0]=(2*m.input[m.selected][i] as i64-1)*Q;
        let (r,output)=dst.tick(i,&input);
        let parent=m.frames[m.selected][i];
        for j in 0..28 {
            if k==0 || j!=8 {assert_eq!(output[j].to_bits(),parent[j].to_bits());}
        }
        if let Some(old)=bits.last() {
            assert_eq!(r.representation.prediction_q24[0],2*quant(f32::from_bits(*old) as f64)-Q);
        }
        bits.push(output[8].to_bits());
        assert_eq!(r.bundle_digest,checked(b.digest()));
        last=Some(r);
    }
    let record=last.unwrap();
    let original=m.frames[m.selected][7][8];
    if k==1 {
        assert_ne!(bits[7],original.to_bits(),"unchanged probe");
        assert_ne!(record.representation.prediction_q24[0],2*quant(original as f64)-Q);
    }
    (dst,record,bits)
}
fn checked_load(m:&Track,k:usize,bytes:&[u8])->bool{
    k<2 && bytes==m.artifact[k].as_slice() && sha(bytes)==m.key(k).head
}
fn consume(m:&Track,owner:&Owner,ack:&Ack,p:&Parameters,b:&Bundle,from:Option<&Bundle>,
           which:usize,run:&str,selection:Digest32)->(Digest32,CellDecisionReceiptV1,Vec<u32>){
    assert!(current(owner,ack,p,b));
    let mut z=m.clone();z.selected=which;
    let k=(0..2).find(|&j|z.key(j).head==p.head.artifact.content_digest).unwrap();
    let data=read(if k==0 {"original"} else {"recipe"});
    assert!(checked_load(&z,k,&data));assert!(!checked_load(&z,1-k,&data));
    let mut changed=data.clone();changed[0]^=1;
    assert!(!checked_load(&z,k,&changed));
    z.artifact[k]=data;
    let initial=sha(&Memory::cold(&z).bytes());
    let proof=join("offline.readback",&[ack.head_digest,ack.bundle_digest,checked(b.digest()),
                selection,initial,z.workflows[which],z.key(k).weights,d(run)]);
    if let Some(old)=from {
        let plan=reset(&z,old,b,run);
        let report=art::CellBundleCutoverReceiptV1{operation_id:id(run),state_owner:id("state-owner"),
            state_partition_digest:partition(run).digest(),plan_digest:plan.plan_digest(),
            observed_bundle:checked(b.digest()),observed_generation:b.generation,
            observed_checkpoint:initial,owner_receipt_digest:proof};
        let mut stale=report.clone();stale.observed_checkpoint=sha(b"old");
        assert_eq!(art::validate_cell_bundle_readback_v1(&plan,&stale),
            Err(art::CellBundleError::WrongOwnerReceipt));
        checked(art::validate_cell_bundle_readback_v1(&plan,&report));
    }
    let (_,last,bits)=observed(&z,b,k,run,selection);
    assert_eq!(last.authority,AuthorityPosture::DENY_ALL);
    (proof,last,bits)
}

// Store the canonical receipt bytes alongside immutable head identifiers. On reopen,
// regenerate typed observations, compare every byte and recheck the external tip.
fn cut(c:&Coordinator,owner:&Owner,extra:&[Digest32])->Vec<u8>{
    let s=c.snapshot();
    let mut out=b"HCSNCUT1".to_vec();
    out.extend_from_slice(owner.head_digest().as_array());
    out.extend_from_slice(s.head_digest.as_array());
    out.extend_from_slice(&(owner.records().len() as u32).to_be_bytes());
    for bundle in owner.records() {out.extend_from_slice(bundle.bundle_digest.as_array());}
    out.extend_from_slice(&(s.receipts.len() as u32).to_be_bytes());
    for r in &s.receipts {
        let bytes=checked(art::learning_iteration_receipt_signing_bytes_v1(r));
        out.extend_from_slice(&(bytes.len() as u32).to_be_bytes());
        out.extend_from_slice(&bytes);
    }
    for digest in extra {out.extend_from_slice(digest.as_array());}
    out
}
fn save_or_reconcile(tag:&str,step:usize,phase:usize,control:bool,payload:&[u8]){
    let path=format!("{tag}-{}",u8::from(control));
    if step==phase {put(&path,payload);}
    assert_eq!(read(&path).as_slice(),payload);
}
fn one(m:&Track,audit:&Audit,phase:usize,control:bool){
    let update=if control {audit.strict}else{audit.allow};
    let evaluation=sha(&audit.bytes);
    let profile=join(if control {"margin.01"}else{"prior.history.verdict"},
        &[d(ARCHIVE),sha(&m.artifact[1]),d("both.panels.both.encodings.1.5")]);
    let original=parameters(m,0,None);
    let candidate=parameters(m,1,Some(&original));
    let base=compatible(&original,None,Digest32::ZERO,profile);
    let mut owner=checked(Owner::new(original.identity.scope_digest));
    let first=checked(owner.append(Digest32::ZERO,original.clone()));
    let (source,done,_)=observed(m,&base,0,"source",join("source",&[first.head_digest,profile]));
    let task=receipt(&done);
    let dataset=sha(&source.memory.bytes());
    let episode=join("episode",&[task,dataset]);
    let child=compatible(&candidate,Some(&base),dataset,profile);
    let new=checked(child.digest());
    let (mut flow,scope)=begin(&base,task,m.key(0).weights,profile);
    emit(&mut flow,Obs::Experience{episode_digest:episode,completed_task_receipt:task},task);
    emit(&mut flow,Obs::Dataset{snapshot_digest:dataset,episode_digest:episode,
        withdrawal_frontier:source.input.source_frontier,rows:1,bytes:source.memory.bytes().len() as u64},dataset);
    emit(&mut flow,Obs::Training{candidate:Box::new(child.clone()),steps:1,milliseconds:1,
        artifact_bytes:m.artifact[1].len() as u64},m.key(1).weights);
    let disposition=if update {Evaluation::Qualified}else{Evaluation::NoUpdate};
    emit(&mut flow,Obs::Evaluation{candidate_bundle:new,evaluation_profile:profile,disposition},evaluation);
    let (ack,selected,b)=if update {
        let proposal=suggest(&source,dataset,m.key(1).weights);
        emit(&mut flow,Obs::Proposal{candidate_bundle:new,proposal_id:id("candidate"),
            composition_digest:proposal,disposition:art::LearningProposalDispositionV1::UpdateCandidates},proposal);
        assert_eq!(owner.append(Digest32::ZERO,candidate.clone()),Err(art::CellParameterBundleErrorV1::CasConflict));
        let r=checked(owner.append(first.head_digest,candidate.clone()));
        assert_eq!(checked(owner.append(first.head_digest,candidate.clone())).disposition,
            art::CellParameterBundleAppendDispositionV1::IdempotentReplay);
        assert!(!current(&owner,&first,&original,&base));
        (r,&candidate,&child)
    }else{
        let wrong=observation(&flow,Obs::Selection{candidate_bundle:new,selection_digest:evaluation},evaluation);
        assert_eq!(flow.record(wrong,50),Err(art::LearningIterationError::ContextMismatch));
        assert_eq!(flow.disposition(),art::LearningIterationDispositionV1::NoUpdate);
        (first.clone(),&original,&base)
    };
    assert_eq!(flow.next_task_bundle(),Some(b));
    let chosen=checked(b.digest());
    let selection=join("offline.select",&[ack.head_digest,ack.bundle_digest,chosen,evaluation,profile]);
    emit(&mut flow,Obs::Selection{candidate_bundle:chosen,selection_digest:selection},selection);
    save_or_reconcile("ready",1,phase,control,&cut(&flow,&owner,&[selection]));
    if phase==1 {return;}
    let mut flow=checked(checked(Coordinator::from_snapshot(flow.snapshot().clone())).with_frozen_scope(scope.clone()));
    assert_eq!(flow.next_stage(),Some(art::LearningIterationStageV1::NextUse));
    let mut appended=vec![];
    for (which,run) in [(1,"next-short"),(2,"next-long")] {
        let (proof,observed,outputs)=consume(m,&owner,&ack,selected,b,update.then_some(&base),which,run,selection);
        let committed=receipt(&observed);
        if which==1 {
            let next=|tag:&str| if update {
                Obs::NextUse{candidate_bundle:chosen,state_partition:partition(tag),
                    checkpoint_digest:observed.checkpoint_after,selection_digest:selection,
                    committed_step_receipt:committed,state_cutover_receipt:proof}
            }else{
                Obs::RetainedModelNextUse{retained_bundle:chosen,state_partition:partition(tag),
                    checkpoint_digest:observed.checkpoint_after,selection_digest:selection,
                    committed_step_receipt:committed,task_owner_publication:proof}
            };
            let bad=observation(&flow,next("source"),proof);
            assert_eq!(flow.record(bad,50),Err(art::LearningIterationError::ContextMismatch));
            emit(&mut flow,next(run),proof);
        }
        appended.extend([proof,committed,sha(&outputs.iter().flat_map(|x|x.to_be_bytes()).collect::<Vec<_>>())]);
    }
    let flow=checked(checked(Coordinator::from_snapshot(flow.snapshot().clone())).with_frozen_scope(scope));
    assert_eq!(flow.disposition(),art::LearningIterationDispositionV1::UsedByNextTask);
    assert_eq!(flow.snapshot().receipts.len(),if update {7}else{6});
    save_or_reconcile("used",2,phase,control,&cut(&flow,&owner,&appended));
    if phase==2 {return;}
    if update {
        assert_eq!(owner.rollback_to_old_bundle(first.head_digest,&original.bundle_id,id("stale")),
                   Err(art::CellParameterBundleErrorV1::CasConflict));
        let rollback=checked(owner.rollback_to_old_bundle(ack.head_digest,&original.bundle_id,id("return")));
        assert_eq!(checked(owner.rollback_to_old_bundle(ack.head_digest,&original.bundle_id,id("return"))).disposition,
                   art::CellParameterBundleAppendDispositionV1::IdempotentReplay);
        let restored=owner.current().unwrap();
        assert_eq!(restored.identity.generation,gen_of(3));
        assert_eq!(restored.head.artifact,original.head.artifact);
        assert!(owner.replay_receipt(&ack).is_ok());
        assert!(!current(&owner,&ack,&candidate,&child));
        let old=compatible(restored,Some(&child),dataset,profile);
        for (which,run) in [(1,"undo-short"),(2,"undo-long")] {
            let pick=join("offline.return",&[rollback.head_digest,checked(old.digest()),d(run)]);
            let (proof,r,out)=consume(m,&owner,&rollback,restored,&old,Some(&child),which,run,pick);
            assert_eq!(out,m.frames[which].iter().map(|row|row[8].to_bits()).collect::<Vec<_>>());
            appended.extend([proof,receipt(&r)]);
        }
    }
    assert_eq!(owner.records().len(),if update {3}else{1});
    save_or_reconcile("return",3,phase,control,&cut(&flow,&owner,&appended));
}
fn anchor(phase:usize)->Digest32{
    let mut v=vec![sha(&read("evaluation"))];
    if phase>=1 {
        v.extend([sha(&read("original")),sha(&read("recipe"))]);
        for name in &["ready","used","return"][..phase] {
            for i in 0..2 {v.push(sha(&read(&format!("{name}-{i}"))));}
        }
    }
    join("offline.controller",&v)
}
fn child(which:usize,method:u8,phase:usize){
    assert!(phase<=3);
    if phase>0 {
        let expected=checked(std::env::var("HCSN_BLEND_ANCHOR"));
        assert_eq!(anchor(phase-1).to_string(),expected);
        if phase>1 {assert_ne!(anchor(phase-2).to_string(),expected);}
    }
    let (model,audit)=fixture(which,method);
    if phase==0 {put("evaluation",&audit.bytes);return;}
    assert_eq!(read("evaluation"),audit.bytes);
    if phase==1 {
        put("original",&model.artifact[0]);put("recipe",&model.artifact[1]);
    }
    assert!(checked_load(&model,0,&read("original")));
    assert!(checked_load(&model,1,&read("recipe")));
    for margin in [false,true] {one(&model,&audit,phase,margin);}
    assert!(audit.allow && !audit.strict,"unexpected eligibility");
}
#[test]
fn blend_consumer(){
    if let Ok(role)=std::env::var(ROLE){
        let root=checked(std::env::current_dir());
        assert_eq!(root.parent(),Some(checked(std::env::temp_dir().canonicalize()).as_path()));
        assert!(root.file_name().and_then(|s|s.to_str()).unwrap().starts_with("hcsn-blend-"));
        let fields=role.split('-').map(|s|checked(s.parse::<usize>())).collect::<Vec<_>>();
        assert_eq!(fields.len(),3);
        child(fields[0],checked(fields[1].try_into()),fields[2]);
        process::exit(60+fields[2] as i32);
    }
    let mut commits=Vec::new();
    for which in 0..3 {
        for method in [1,2] {
            let tmp=checked(tempfile::Builder::new().prefix("hcsn-blend-").tempdir());
            let dir=tmp.path();
            let mut pin=String::new();
            for phase in 0..4 {
                let mut task=checked(Command::new(checked(std::env::current_exe()))
                    .args(["--exact",EXAMPLE,"--test-threads=1","--nocapture"]).current_dir(dir)
                    .env_clear().env("TMPDIR",checked(std::env::temp_dir().canonicalize()))
                    .env(ROLE,format!("{which}-{method}-{phase}")).env("HCSN_BLEND_ANCHOR",&pin)
                    .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::inherit()).spawn());
                let deadline=Instant::now()+Duration::from_secs(120);
                loop {
                    if let Some(status)=checked(task.try_wait()){
                        assert_eq!(status.code(),Some(60+phase as i32));break;
                    }
                    if Instant::now()>=deadline {let _=task.kill();let _=task.wait();panic!("blend timeout");}
                    std::thread::sleep(Duration::from_millis(10));
                }
                let get=|name:&str|sha(&checked(fs::read(dir.join(name))));
                let mut hashes=vec![get("evaluation")];
                if phase>0{
                    hashes.extend([get("original"),get("recipe")]);
                    for name in &["ready","used","return"][..phase] {
                        for i in 0..2 {hashes.push(get(&format!("{name}-{i}")));}
                    }
                }
                let next=join("offline.controller",&hashes);
                assert_ne!(pin,next.to_string());
                pin=next.to_string();
                commits.push(next);
            }
            println!("BLEND width={} expert={} accepted=1 margin_rejected=1 tasks=2 generation=3",
                     [1024,2048,2560][which],if method==1 {"four"}else{"jeffreys"});
        }
    }
    assert_eq!(commits.len(),24);
    println!("BLEND_COMPLETE processes=24 accepted=6 margin_rejected=6 reverted=6 authority=DENY_ALL head={}",
             join("summary",&commits));
}

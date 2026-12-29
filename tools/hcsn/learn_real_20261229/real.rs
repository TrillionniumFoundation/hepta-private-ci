//! Replay the captured Q24 hidden vectors through seven F32 head matrices.
//! No full HCSN recurrent trunk or externally authorized operation runs here.
use super::*;
use crate::q61_learning::{Part,Role};
use codex_hepta_types::{CellRoleV1,Generation};
use pretty_assertions::assert_eq;

const WIDTH:usize=1024;
const ROW:usize=1025;
const HEAD:usize=28;
const LANE:usize=8;
const TAU:u64=3_600_000_000;
type Owner=CellOwnerJournalV1<FileAnchorWitnessStore,Role>;
type Query=CellHistoricalCheckpointQueryV1;

fn join(domain:&str,data:&[Digest32])->Digest32 {
    let mut bytes=domain.as_bytes().to_vec();
    for v in data {bytes.extend_from_slice(v.as_array());}
    Digest32::of_bytes(&bytes)
}

struct Reader<'a>(&'a [u8]);
impl Reader<'_> {
    fn bytes(&mut self,n:usize)->Vec<u8> {
        let (front,tail)=self.0.split_at(n);
        self.0=tail;
        front.to_vec()
    }
    fn next<const N:usize>(&mut self)->[u8;N] {
        let (front,tail)=self.0.split_at(N);
        self.0=tail;
        checked(front.try_into())
    }
    fn q(&mut self)->i64 {
        let x=i64::from(i32::from_le_bytes(self.next()));
        assert!(x.abs()<=8*Q);
        x
    }
}

fn floats(row:&[f32])->Vec<u8> {
    row.iter().flat_map(|v|v.to_le_bytes()).collect()
}

fn decode(bytes:&[u8])->Vec<f32> {
    let mut blocks=bytes.chunks_exact(4);
    let row:Vec<_>=blocks.by_ref().map(|b|f32::from_le_bytes(checked(b.try_into()))).collect();
    assert!(blocks.remainder().is_empty() && row.iter().all(|x|x.abs()<=8.0));
    row
}

fn q24(x:f32)->i64 {
    assert!(x.abs()<=8.0);
    (f64::from(x)*Q as f64).round_ties_even() as i64
}

fn product(h:&[i64],row:&[i64])->i64 {
    assert!(h.len()==WIDTH && row.len()==ROW);
    let mut total=i128::from(row[WIDTH])*i128::from(Q);
    for (a,b) in h.iter().zip(row) {total+=i128::from(*a)*i128::from(*b);}
    let value=checked(i64::try_from(total/i128::from(Q)));
    assert!(value.abs()<=8*Q);
    value
}

struct Frame {
    j:usize,t:u64,y:u8,vec_id:usize,reference:Vec<i64>,
}

fn features(y:u8,j:usize)->Vec<i64> {
    assert!(y<=1 && j<16);
    let obs=[2*i64::from(y)-1,(j%3) as i64-1,2*(j%2) as i64-1,i64::from(j%5==0)];
    let mut raw:Vec<f32>=obs.iter().map(|v|*v as f32).collect();
    raw.extend(obs.iter().map(|v|v.abs() as f32));
    raw.extend((0..4).map(|k|((3*j+7*k)%17) as f32/16.0));
    raw.extend((0..4).map(|k|if j%7!=0 && (j+k)%3!=0 {1.0}else{0.0}));
    let mut result:Vec<_>=raw.iter().copied().map(q24).collect();
    result.extend(raw.iter().map(|x|q24((1.0-x*x).sqrt())));
    result
}

struct Encoder;
impl CellInputEncoderV1<TemporalTraceConfigV2> for Encoder {
    fn encode(&self,q:&CellEncodingRequestV1<'_,TemporalTraceConfigV2>)
        -> Result<CellEncodedInputV1,CellExecutionError>
    {
        if q.observation.len()!=34 || q.observation[0]>1 || q.observation[1]>=16 {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(CellEncodedInputV1 {
            encoder_digest:q.encoder_digest,consumed_bytes:34,truncated_bytes:0,
            feature_vector_q24:features(q.observation[0],q.observation[1] as usize),
        })
    }
}

fn hidden_id(h:&[i64])->Digest32 {
    Digest32::of_bytes(&h.iter().flat_map(|x|x.to_le_bytes()).collect::<Vec<_>>())
}

fn tick(p:&Part,f:&Frame,h:&[i64])->CellStepInputV1 {
    let mut input=request(&format!("event-{}",f.j),f.t,f.y);
    input.observation.push(f.j as u8);
    input.observation.extend_from_slice(hidden_id(h).as_array());
    input.scope=p.scope.clone();
    input.source_frontier=p.source_frontier;
    input
}

struct Replay<'a> {
    frames:&'a [Frame],dictionary:&'a [Vec<i64>],
    weights:Digest32,head:Digest32,manifest:Digest32,
    rows:Vec<Vec<i64>>,previous:Vec<i64>,calls:usize,
    inputs:Vec<u8>,
}

impl NeuronInferenceControlPort for Replay<'_> {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)
        ->Result<NeuronFeatureReceiptV1,NeuronModelError>
    {
        let f=&self.frames[self.calls];
        if r.head_digest!=self.head || r.weights_digest!=self.weights ||
            r.expected_output_width!=HEAD || r.feature_vector_q24!=features(f.y,f.j)
        {return Err(NeuronModelError::Rejected);}
        for v in &r.feature_vector_q24 {self.inputs.extend_from_slice(&v.to_le_bytes());}
        let h=&self.dictionary[f.vec_id];
        let drive:Vec<_>=self.rows.iter().map(|row|product(h,row)).collect();
        self.calls+=1;
        let old=std::mem::replace(&mut self.previous,drive.clone());
        // Resource values belong to the isolated journal fixture; they are not
        // measurements of either the full HCSN trunk or an online owner.
        build_neuron_feature_receipt_v1(
            r,NeuronModelRuntimeTupleV1 {
                model_id:r.model_id.clone(),model_manifest_digest:self.manifest,
                weights_digest:self.weights,tokenizer_digest:d("tokenizer"),
                preprocessor_digest:d("preprocessor"),quantization_digest:d("quantization"),
                runtime_digest:d("runtime"),device_digest:d("device"),
            },NeuronFeatureObservationV1 {
                encoder_digest:r.encoder_digest,head_digest:self.head,
                drive_q24:drive,prediction_q24:old,
                observed_memory_bytes:4096,transient_allocation_bytes:4096,
                queue_age_micros:3,latency_micros:20,status:NeuronFeatureTerminalStatusV1::Succeeded,
            }
        ).map_err(|_|NeuronModelError::Rejected)
    }
}

fn partition(index:usize,version_id:u64,backbone:Digest32,rows:&[f32],lineage:Digest32)->Part {
    let mut base=definition_v2();
    let version=checked(Generation::new(version_id));
    let scope=scope(&format!("trace-{index}-gen-{version_id}"));
    let head=Digest32::of_bytes(&floats(rows));
    let weights=join("hcsn-q24-replay/1",&[backbone,head]);
    base.native.model_digest=head;
    base.native.generation=version;
    base.native.width=HEAD;
    base.native.time_constant_micros=TAU;
    base.runtime.generation=version;
    base.runtime.calibration.generation=version;
    base.runtime.state_width=HEAD;
    base.runtime.input_feature_dimension=32;
    base.runtime.encoder_digest=d("owner-lane-zero-observation-and-hidden-digest");
    base.runtime.weights_digest=weights;
    base.runtime.head_digest=head;
    base.runtime.model_manifest_digest=join("replayed-seven-heads/1",&[weights,head]);
    base.runtime.native_config_digest=checked(base.native.digest());
    base.bundle_digest=join("replayed-seven-head-bundle/1",&[weights,scope.digest(),lineage]);
    base.state_schema_digest=d("temporal-v2-seven-heads");
    let (mut typed,profile)=super::super::super::roles::describe(&base,CellRoleV1::Predictor);
    typed.scope_digest=scope.digest();
    typed.lineage_digest=lineage;
    Part {definition:checked(base.bind_role(CellFamilyV1::Prediction,&scope,typed,profile)),
          scope,source_frontier:d("frontier"),writer_epoch:version_id}
}

fn open(f:&Fixture,p:&Part)->Owner {
    checked(Owner::open(f.file("real"),f.witness(),vec![p.clone()],64))
}

struct Segment {
    history:CellWitnessedHistoryV1<Role>,queries:Vec<Query>,inputs:Vec<u8>,
}

fn segment(log:&Fixture,p:&Part,frames:&[Frame],dictionary:&[Vec<i64>],
           rows:&[f32],initial:Vec<i64>,expected:&[Vec<i64>],states:&[Vec<i128>])->Segment {
    let runtime=&p.definition.runtime;
    let mut control=Replay {
        frames,dictionary,weights:runtime.weights_digest,head:runtime.head_digest,
        manifest:runtime.model_manifest_digest,calls:0,previous:initial.clone(),
        rows:rows.chunks_exact(ROW).map(|row|row.iter().copied().map(q24).collect()).collect(),
        inputs:vec![],
    };
    assert_eq!(Digest32::of_bytes(&floats(rows)),runtime.head_digest);
    let mut owner=open(log,p);
    assert_eq!(checked(owner.snapshot(&p.scope)).revision,0);
    let mut queries=vec![];
    let mut prior=Digest32::ZERO;
    for (k,f) in frames.iter().enumerate() {
        let request=tick(p,f,&dictionary[f.vec_id]);
        let receipt=commit(&mut owner,&p.definition,&CellRoleEncoderV1(&Encoder),&mut control,request);
        assert!(!receipt.authority.grants_any() && !receipt.deadline_exceeded);
        assert_eq!(receipt.checkpoint_before,prior);
        assert_eq!(&receipt.representation.drive_q24,&expected[k]);
        assert_eq!(&receipt.representation.prediction_q24,if k==0 {&initial}else{&expected[k-1]});
        prior=receipt.checkpoint_after;
        let proof=checked(owner.witnessed_checkpoint(&p.scope,&receipt.operation_id,receipt.semantic_request_digest));
        let cp=proof.partition_snapshot.checkpoint.as_ref().unwrap();
        assert_eq!(cp.trace_q61(),states[k].as_slice());
        assert_eq!(cp.sequence(),k as u64+1);
        assert_eq!(cp.monotonic_micros(),f.t);
        queries.push(Query {scope:p.scope.clone(),operation_id:receipt.operation_id.clone(),
            semantic_request_digest:receipt.semantic_request_digest,commit_frame_anchor:proof.shared_frame_anchor});
    }
    assert_eq!(control.calls,8);
    let last=checked(owner.snapshot(&p.scope));
    drop(owner);
    let mut owner=open(log,p);
    assert_eq!(last,checked(owner.snapshot(&p.scope)));
    let history=checked(owner.witnessed_history(&queries));
    assert_eq!(history.observed_current_head,queries[7].commit_frame_anchor);
    for (k,f) in frames.iter().enumerate() {
        let r=&history.checkpoints[k].receipt;
        let req=tick(p,f,&dictionary[f.vec_id]);
        assert_eq!(checked(canonical_cell_step_request_digest_v1(&p.definition,&req)),r.semantic_request_digest);
        let now=req.monotonic_micros;
        let replay=checked(enter_cell_step(&p.definition,&owner,&CellRoleEncoderV1(&Encoder),req,now));
        let CellStepEntryV1::Replayed(original)=replay else {panic!("missing replay")};
        assert_eq!(&*original,r);
    }
    assert_eq!(control.calls,8);
    Segment {history,queries,inputs:control.inputs}
}

fn credit(p:&Part,frames:&[Frame],hist:&CellWitnessedHistoryV1<Role>,arm:usize)
    -> FrozenTemporalCreditProposalV1 {
    assert_eq!(frames.len(),8);
    let h=&hist.checkpoints;
    assert_eq!(h.len(),8);
    assert_eq!(hist.observed_current_head,h[7].commit_frame_anchor);
    let contract=TemporalCreditContractV1 {
        owner_scope_digest:p.scope.digest(),model_digest:p.definition.runtime.model_manifest_digest,
        generation:1,cutoff_sequence:8,maximum_feedback_lag:1,decay_q24:Q,
        trust_region:PlasticityTrustRegionV1 {
            learning_rate_q24:Q/8,maximum_group_delta_q24:Q/4,maximum_global_l1_q24:Q/2,
        },
    };
    let groups=[
        ParameterGroupMapV1 {group_id:id("bias"),eligibility_projection_q24:vec![Q,0],modulator_projection_q24:vec![Q]},
        ParameterGroupMapV1 {group_id:id("scale"),eligibility_projection_q24:vec![0,Q],modulator_projection_q24:vec![Q]},
    ];
    let mut actions=vec![];
    let mut feedback=vec![];
    for k in 0..7 {
        let r=&h[k].receipt;
        let next=&h[k+1].receipt;
        let cp=h[k].partition_snapshot.checkpoint.as_ref().unwrap();
        assert_eq!(cp.digest(),r.checkpoint_after);
        assert_eq!(r.checkpoint_after,next.checkpoint_before);
        assert_eq!(r.scope,p.scope);
        assert_eq!(r.bundle_digest,p.definition.bundle_digest);
        let slow=cp.trace_q24().nth(LANE).unwrap().clamp(0,Q);
        let raw=r.representation.drive_q24[LANE].clamp(0,Q);
        let eligibility=match arm {4=>0,5=>2*raw-Q,_=>2*slow-Q};
        let source=join("real-action/1",&[hist.journal_header_digest,
            h[k].commit_frame_anchor.checkpoint_digest,r.semantic_request_digest,r.checkpoint_after]);
        actions.push(TemporalEligibilityActionV1 {
            action_id:r.operation_id.clone(),owner_scope_digest:p.scope.digest(),
            model_digest:contract.model_digest,source_receipt_digest:source,action_checkpoint_digest:cp.digest(),
            generation:1,sequence:cp.sequence(),split:TemporalSplitV1::Training,
            eligibility_q24:vec![Q,eligibility],
        });
        if arm==3 {continue;}
        // Reverse is a counterfactual control at the closed cutoff, never an
        // online receipt. Its digest explicitly includes the substituted pair.
        let from=if arm==1 {6-k}else{k};
        let signal=i64::from(frames[from+1].y)*Q-h[from].receipt.representation.drive_q24[LANE].clamp(0,Q);
        let identity=join(&format!("real-feedback-arm-{arm}"),&[
            source,next.semantic_request_digest,h[from].receipt.checkpoint_after,
            h[from+1].receipt.semantic_request_digest]);
        feedback.push(TemporalFeedbackV1 {
            action_id:r.operation_id.clone(),owner_scope_digest:p.scope.digest(),
            model_digest:contract.model_digest,source_receipt_digest:source,action_checkpoint_digest:cp.digest(),
            feedback_receipt_digest:identity,generation:1,available_sequence:cp.sequence()+1,
            split:TemporalSplitV1::Training,modulator_q24:vec![if arm==2 {-signal}else{signal}],
        });
    }
    let compute=|fb:&[TemporalFeedbackV1]|accumulate_frozen_temporal_credit_q24(
        &actions,fb,&groups,contract,TemporalCreditArmV1::Routed);
    let result=checked(compute(&feedback));
    assert!(!result.authority.grants_any());
    assert_eq!(result.matched_feedback_count,if arm==3 {0}else{7});
    assert_eq!(result.unobserved_action_count,if arm==3 {7}else{0});
    assert_eq!(result.group_deltas[0].group_id,id("bias"));
    assert_eq!(result.group_deltas[1].group_id,id("scale"));
    if arm==0 {
        let mut corrupt=feedback.clone();
        corrupt[6].available_sequence=9;
        assert!(compute(&corrupt).is_err());
        let mut corrupt=feedback.clone();
        corrupt[0].split=TemporalSplitV1::FrozenEvaluation;
        assert!(compute(&corrupt).is_err());
        let mut corrupt=feedback.clone();
        corrupt[0].action_checkpoint_digest=Digest32::ZERO;
        assert!(compute(&corrupt).is_err());
    }
    result
}

fn edited(row:&[f32],credit:&FrozenTemporalCreditProposalV1)->Vec<f32> {
    let a=credit.group_deltas[0].delta_q24 as f64/Q as f64;
    let b=credit.group_deltas[1].delta_q24 as f64/Q as f64;
    assert!(a.abs()<=0.25 && b.abs()<=0.25);
    row.iter().enumerate().map(|(k,&x)|{
        let v=(1.0+2.0*b)*f64::from(x);
        if k==WIDTH {(v+a-b) as f32}else{v as f32}
    }).collect()
}

struct Port<'a> {
    base:&'a [f32],
    credit:&'a FrozenTemporalCreditProposalV1,
    artifact:Vec<u8>,
}

impl CellUpdatePortV1 for Port<'_> {
    fn propose(&mut self,r:&CellUpdateRequestV1)->Result<CellUpdateOutcomeV1,CellExecutionError> {
        if r.credit_profile_digest!=self.credit.causal_training_digest ||
            self.credit.authority.grants_any() || self.credit.matched_feedback_count!=7 {
            return Err(CellExecutionError::InvalidInput);
        }
        let next=edited(self.base,self.credit);
        if self.base==next.as_slice() {return Ok(CellUpdateOutcomeV1::NoUpdate);}
        let mut changed=vec![];
        if self.base[WIDTH]!=next[WIDTH] {changed.push(id("pred-bias-0"));}
        if self.base[..WIDTH]!=next[..WIDTH] {changed.push(id("pred-row-0"));}
        self.artifact=floats(&next);
        Ok(CellUpdateOutcomeV1::Candidate(Box::new(CellUpdateCandidateV1 {
            proposal_id:r.proposal_id.clone(),base_bundle_digest:r.base_bundle_digest,
            dataset_digest:r.dataset_digest,credit_profile_digest:r.credit_profile_digest,
            trainable_mask_digest:r.trainable_mask_digest,candidate_generation:r.candidate_generation,
            candidate_artifact_digest:Digest32::of_bytes(&self.artifact),changed_parameters:changed,
            // These are local fixture declarations, not performance measurements.
            executed_steps:1,elapsed_micros:0,peak_working_bytes:16*1024,
            authority:AuthorityPosture::DENY_ALL,
        })))
    }
}

fn handoff(p:&Part,owner:&mut Owner,seg:&Segment,frames:&[Frame],row:&[f32],
           pairing:&FrozenTemporalCreditProposalV1,dir:&Fixture)->(Vec<f32>,Digest32) {
    let hist=checked(owner.witnessed_history(&seg.queries));
    assert_eq!(hist,seg.history);
    assert_eq!(&credit(p,frames,&hist,0),pairing);
    let params=vec![id("pred-bias-0"),id("pred-row-0")];
    let mut mask=b"hepta.cell.trainable-mask.v1".to_vec();
    for key in &params {
        mask.extend_from_slice(&(key.as_str().len() as u32).to_be_bytes());
        mask.extend_from_slice(key.as_str().as_bytes());
    }
    let dataset=join("real-paired-seven/1",&[
        hist.journal_header_digest,hist.observed_current_head.checkpoint_digest,pairing.causal_training_digest]);
    let request=CellUpdateRequestV1 {
        proposal_id:id("freeze-seven"),scope:p.scope.clone(),base_bundle_digest:p.definition.bundle_digest,
        source_frontier:p.source_frontier,dataset_digest:dataset,dataset_bytes:96,
        credit_profile_digest:pairing.causal_training_digest,trainable_parameters:params,
        trainable_mask_digest:Digest32::of_bytes(&mask),from_generation:p.definition.runtime.generation,
        candidate_generation:checked(Generation::new(2)),
        budget:CellUpdateBudgetV1 {
            maximum_dataset_bytes:96,maximum_steps:1,maximum_elapsed_micros:1_000_000,
            maximum_working_bytes:64*1024,
        },
    };
    let mut port=Port {base:row,credit:pairing,artifact:vec![]};
    let mut stale=request.clone();
    stale.source_frontier=Digest32::ZERO;
    assert!(propose_cell_update(&p.definition,owner,&mut port,&stale).is_err());
    assert!(port.artifact.is_empty());
    let outcome=checked(propose_cell_update(&p.definition,owner,&mut port,&request));
    let CellUpdateOutcomeV1::Candidate(candidate)=outcome else {panic!("unexpected no-op")};
    assert!(!candidate.authority.grants_any());
    assert_eq!(candidate.changed_parameters.len(),2);
    let path=dir.0.join("candidate.f32");
    checked(std::fs::write(&path,&port.artifact));
    checked(checked(std::fs::File::open(&path)).sync_all());
    let installed=checked(std::fs::read(&path));
    assert_eq!(installed.len(),4100);
    assert_eq!(candidate.candidate_artifact_digest,Digest32::of_bytes(&installed));
    let mut corrupt=installed.clone();
    corrupt[4096]^=1;
    assert_ne!(candidate.candidate_artifact_digest,Digest32::of_bytes(&corrupt));
    assert_eq!(hist,checked(owner.witnessed_history(&seg.queries)));
    let pin=join("shadow-checked-candidate/1",&[p.definition.bundle_digest,
        dataset,request.trainable_mask_digest,candidate.candidate_artifact_digest]);
    (decode(&installed),pin)
}

#[test]
fn actions_seven_head_prefix_and_successor() {
    let data=checked(std::fs::read(checked(std::env::var("Q61_PACKET"))));
    assert_eq!(data.len(),2784138);
    let mut packet=Reader(&data);
    assert_eq!(packet.next::<8>(),*b"Q61HCSN1");
    let parent=Digest32::from_array(packet.next());
    let dictionary_size=u16::from_le_bytes(packet.next()) as usize;
    assert_eq!(dictionary_size,349);
    let rows=decode(&packet.bytes(HEAD*ROW*4));
    let original=&rows[LANE*ROW..(LANE+1)*ROW];
    let dictionary:Vec<Vec<_>>=(0..dictionary_size).map(|_|(0..WIDTH).map(|_|packet.q()).collect()).collect();
    let mut report=vec![];
    let mut features_used=vec![];
    let mut squared=[0_i128;6];
    let mut changes=0;
    for n in 0..92 {
        let frames:Vec<_>=(0..16).map(|j|{
            let t=u64::from_le_bytes(packet.next());
            let y=packet.next::<1>()[0];
            let vec_id=u16::from_le_bytes(packet.next()) as usize;
            let reference=(0..HEAD).map(|_|packet.q()).collect();
            Frame{j,t,y,vec_id,reference}
        }).collect();
        assert!(frames.windows(2).all(|p|p[0].t<p[1].t));
        let deltas:Vec<_>=(0..6).map(|_|[packet.q(),packet.q()]).collect();
        let expected:Vec<Vec<_>>=(0..8).map(|_|(0..6).map(|_|packet.q()).collect()).collect();
        let states:Vec<Vec<i128>>=(0..16).map(|_|(0..HEAD).map(|_|i128::from_le_bytes(packet.next())).collect()).collect();
        let patch=packet.bytes(ROW*4);
        let parent_dir=Fixture::new();
        let child_dir=Fixture::new();
        let p=partition(n,1,parent,&rows,d("fixed-first-drive"));
        let pre:Vec<_>=frames[..8].iter().map(|f|f.reference.clone()).collect();
        let before=segment(&parent_dir,&p,&frames[..8],&dictionary,&rows,vec![0;HEAD],&pre,&states[..8]);
        // Only the immutable prefix can reach the credit engine and proposal.
        let credits:Vec<_>=(0..6).map(|i|credit(&p,&frames[..8],&before.history,i)).collect();
        let mut owner=open(&parent_dir,&p);
        let (actual,pin)=handoff(&p,&mut owner,&before,&frames[..8],original,&credits[0],&child_dir);
        assert_eq!(floats(&actual),patch);
        changes+=actual.iter().zip(original).filter(|(a,b)|a.to_bits()!=b.to_bits()).count();
        let mut revised=rows.clone();
        revised[LANE*ROW..(LANE+1)*ROW].copy_from_slice(&actual);
        let child=partition(n,2,parent,&revised,pin);
        assert_ne!(p.definition.runtime.weights_digest,child.definition.runtime.weights_digest);
        assert_ne!(p.scope,child.scope);
        assert_ne!(p.definition.runtime.native_config_digest,child.definition.runtime.native_config_digest);
        let mut post:Vec<_>=frames[8..].iter().map(|f|f.reference.clone()).collect();
        for j in 0..8 {post[j][LANE]=expected[j][0];}
        let last=before.history.checkpoints.last().unwrap().receipt.representation.drive_q24.clone();
        let after=segment(&child_dir,&child,&frames[8..],&dictionary,&revised,last,&post,&states[8..]);
        features_used.extend(before.inputs);
        features_used.extend(after.inputs);
        assert_eq!(checked(owner.witnessed_history(&before.queries)),before.history);
        for (a,credit) in credits.iter().enumerate() {
            for k in 0..2 {
                let delta=credit.group_deltas[k].delta_q24;
                assert_eq!(delta,deltas[a][k]);
                report.extend_from_slice(&delta.to_le_bytes());
            }
            let weights:Vec<_>=edited(original,credit).into_iter().map(q24).collect();
            for (k,f) in frames[8..].iter().enumerate() {
                let score=product(&dictionary[f.vec_id],&weights);
                assert_eq!(score,expected[k][a]);
                if a==3 {assert_eq!(score,f.reference[LANE]);}
                if a==0 {assert_eq!(score,after.history.checkpoints[k].receipt.representation.drive_q24[LANE]);}
                report.extend_from_slice(&score.to_le_bytes());
                if k<7 {
                    let error=i128::from(score.clamp(0,Q)-Q*i64::from(frames[k+9].y));
                    squared[a]+=error*error;
                }
            }
        }
    }
    assert!(packet.0.is_empty());
    assert_eq!(changes,94300);
    checked(std::fs::write(checked(std::env::var("Q61_FEATURES")),features_used));
    checked(std::fs::write(checked(std::env::var("Q61_REPORT")),report));
    println!("REAL-COUNTS {} {} {} {} {} {} {}",92,1472,1472*28,92*6,changes,92*7,92*5);
    println!("REAL-SQUARED {} {} {} {} {} {}",squared[0],squared[1],squared[2],squared[3],squared[4],squared[5]);
}

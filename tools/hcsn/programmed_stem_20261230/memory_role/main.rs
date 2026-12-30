// Construction follows the pinned hepta-neuron examples cell_test_support and
// cell_role_journal_tests. This non-test executable uses a separate Q24 reader.
use codex_hepta_neuron::*;
use codex_hepta_infer_core::{NeuronFeatureReceiptV1, NeuronFeatureRequestV1};
use codex_hepta_types::{Generation,StableId,Digest32,AuthorityPosture,CellCapabilityProfileV1,
    CellDefinitionV2,CellPersistenceClassV1,CellRoleMetricProfileV1,CellRoleMetricReceiptV1,
    CellRoleMetricV1,CellRoleV1,CellUpdateModeV1,RoleMetricDirectionV1,
    RoleMetricAcceptancePolicyV1,RoleMetricThresholdV1,RoleMetricDecisionDispositionV1};
use serde_json::{Value,json};
use std::io::Read;
use std::collections::BTreeMap;
use std::sync::atomic::{AtomicU64,Ordering};
const SPEC:&[u8]=include_bytes!("field.json");
type Typed=CellDefinitionV1<CellRoleKernelV1<SparseConfig>>;
type Store=CellPartitionOwnerV1<CellRoleKernelV1<SparseConfig>>;
type Record=(String,String,u64);
type Query=(String,Vec<Record>);
static CALLS:AtomicU64=AtomicU64::new(0);
#[link(name="q24")]
unsafe extern "C" {fn q24_lerp(a:u64, b:u64, k:u64)->u64;}
fn bundle()->Digest32 {
    Digest32::of_bytes(&[SPEC,include_bytes!("main.rs").as_slice()].concat())
}

const Q: i64 = 1 << 24;

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("role verification: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    checked(StableId::new(value))
}

fn d(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn definition() -> CellDefinitionV1 {
    let native = SparseConfig {
        model_digest: Digest32::of_bytes(include_bytes!("main.rs")),
        normalization_digest: d("normalizer"),
        generation: checked(Generation::new(/*value*/ 1)),
        width: 8,
        top_k: 1,
        temporal_decay_q24: 0,
        inhibition_gain_q24: Q,
        inhibition: vec![],
        activity_decay_q24: 0,
        target_activity_q24: Q / 8,
        threshold_rate_q24: 0,
        threshold_min_q24: -Q,
        threshold_max_q24: Q,
        eligibility_decay_q24: 0,
    };
    let runtime = NeuronRuntimeConfigV1 {
        config_id: id("config"),
        generation: native.generation,
        model_id: id("model"),
        model_manifest_digest: d("manifest"),
        encoder_digest: d("encoder"),
        head_digest: native.model_digest,
        weights_digest: Digest32::of_bytes(SPEC),
        tokenizer_digest: d("tokenizer"),
        preprocessor_digest: d("preprocessor"),
        quantization_digest: d("quantization"),
        runtime_digest: d("runtime"),
        device_digest: d("device"),
        normalization_digest: native.normalization_digest,
        native_config_digest: checked(native.digest()),
        input_feature_dimension: 6,
        state_width: 8,
        modulator_dimension: 1,
        calibration: NeuronCalibrationProfileV1 {
            calibration_artifact_digest: d("worst-ppm-budget-only.no-population-calibration"),
            ood_artifact_digest: d("ood"),
            generation: native.generation,
            valid_from_sequence: 1,
            expires_after_sequence: 512,
            zero_confidence_error_q24: 16 * Q,
            maximum_in_domain_error_q24: 8 * Q,
            minimum_confidence_ppm: 500_000,
            maximum_ood_ppm: 500_000,
            minimum_active_ppm: 100_000,
            maximum_active_ppm: 300_000,
            maximum_projection_count: 8,
            measured_ece_ppm: 1_000_000,
            maximum_ece_ppm: 1_000_000,
            measured_false_acceptance_ppm: 1_000_000,
            maximum_false_acceptance_ppm: 1_000_000,
        },
        resource_envelope: NeuronResourceEnvelopeV1 {
            p95_latency_micros: 1000,
            p99_latency_micros: 2000,
            transient_allocation_bytes: 16384,
            checkpoint_bytes: 8192,
            write_amplification_ppm: 4_000_000,
        },
    };
    CellDefinitionV1 {
        cell_id: id("cell"),
        bundle_digest: bundle(),
        state_schema_digest: d("schema"),
        runtime,
        native,
        candidates: (0..8usize).map(|i| CellCandidateV1 {
            candidate_id: id(&format!("address-{i}")),
            activation_index: i,
            kind: if i==7 {CellCandidateKindV1::Abstain} else {CellCandidateKindV1::SlowPath},
        }).collect(),
        max_input_bytes: 2048,
        max_queue_age_micros: 1000,
        max_resident_bytes: 16384,
    }
}

fn scope(run: &str) -> CellScopeV1 {
    CellScopeV1 {
        agent_id: id("agent"),
        cell_id: id("cell"),
        run_id: id(run),
        principal_digest: d("principal"),
    }
}

fn describe<K: CellKernelV1>(
    base: &CellDefinitionV1<K>,
    role: CellRoleV1,
    window: Digest32,
) -> (CellDefinitionV2, CellRoleMetricProfileV1) {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        d("objective"),
        d("unchanged.direct-filter-live-unique"),
        d("five-memory-metrics.min-64.at-least-1000000.ppm.floor.zero-tolerance"),
        window,
    );
    let cap = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d("observations"),
        output_schema_digest: d("out"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: d("inputs"),
        output_port_digest: d("outputs"),
        termination_port_digest: d("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::OutcomeProposal,
        fallback_role: None,
        objective_digest: profile.objective_digest,
        resource_budget_digest: d("budget"),
        evaluation_profile_digest: checked(profile.content_digest()),
        authority: AuthorityPosture::DENY_ALL,
    };
    let typed = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: scope("read-window").digest(),
        lineage_digest: d("lineage"),
        role,
        owner_module: cap.owner_module.clone(),
        capability_profile: cap,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: d("abi"),
        objective_digest: profile.objective_digest,
        fallback_role: None,
        evidence_owner: id("observer"),
        authority: AuthorityPosture::DENY_ALL,
    };
    (typed, profile)
}

fn memory(raw:&[u8])->(Vec<i64>,Vec<(String,Vec<String>)>) {
    let (_,records):Query=checked(serde_json::from_slice(raw));
    let params:Value=checked(serde_json::from_slice(SPEC));
    let keep=params["carry_q24"].as_u64().unwrap();
    let threshold=params["support_min_q24"].as_u64().unwrap();
    assert!(keep<=Q as u64 && threshold>0 && threshold<=Q as u64);
    let mut unique=BTreeMap::new();
    let mut groups=BTreeMap::new();
    for (blob,origin,age) in records {
        assert!(age<=12 && blob.len()==40 && origin.len()==40);
        if let Some(previous)=unique.insert(origin.clone(),(blob.clone(),age)) {
            assert_eq!(previous,(blob,age));
            continue;
        }
        let mut q=Q as u64;
        for _ in 0..age {
            // Pinned Linux x86-64 ABI, Q24 argument and output in the closed unit interval.
            q=unsafe {q24_lerp(q,0,Q as u64-keep)};
            CALLS.fetch_add(1,Ordering::Relaxed);
            assert!(q<=Q as u64);
        }
        let (peak,sources)=groups.entry(blob).or_insert((0u64,Vec::new()));
        *peak=(*peak).max(q);
        if q>=threshold {sources.push(origin);}
    }
    assert!(!groups.is_empty() && groups.len()<=6);
    let mut vector=vec![0;6];
    let mut addresses=vec![];
    for (i,(blob,(q,mut sources))) in groups.into_iter().enumerate() {
        vector[i]=q as i64;
        sources.sort();
        addresses.push((blob,sources));
    }
    (vector,addresses)
}
struct Encoder;
impl CellInputEncoderV1 for Encoder {
    fn encode(&self,request:&CellEncodingRequestV1<'_>)->Result<CellEncodedInputV1,CellExecutionError> {
        Ok(CellEncodedInputV1{
            encoder_digest:request.encoder_digest,
            feature_vector_q24:memory(request.observation).0,
            consumed_bytes:request.observation.len(),truncated_bytes:0
        })
    }
}
// The adapter only sees six input rates. No addresses, answer text or oracle.
struct Head { calls:usize, weights:Value }
impl NeuronInferenceControlPort for Head {
    fn execute_feature(&mut self,r:&NeuronFeatureRequestV1)->Result<NeuronFeatureReceiptV1,NeuronModelError>{
        use codex_hepta_infer_core::*;
        self.calls+=1;
        assert_eq!(r.feature_vector_q24.len(),6);
        let cut=self.weights["support_min_q24"].as_i64().unwrap();
        let drive_q24=(0..8).map(|i:usize|{
            let mut z=self.weights["bias"][i].as_i64().unwrap();
            for (j,q) in r.feature_vector_q24.iter().enumerate(){
                z+=self.weights["weights"][i][j].as_i64().unwrap()*i64::from(*q>=cut);
            }
            Q*z.clamp(0,1)
        }).collect::<Vec<_>>();
        assert_eq!(drive_q24.iter().sum::<i64>(),Q);
        // Unit cost fields are synthetic replay inputs, never wall-clock measurements.
        Ok(checked(build_neuron_feature_receipt_v1(r,NeuronModelRuntimeTupleV1{
            model_id:r.model_id.clone(),model_manifest_digest:d("manifest"),weights_digest:r.weights_digest,
            tokenizer_digest:d("tokenizer"),preprocessor_digest:d("preprocessor"),quantization_digest:d("quantization"),
            runtime_digest:d("runtime"),device_digest:d("device"),
        },NeuronFeatureObservationV1{
            encoder_digest:r.encoder_digest,head_digest:r.head_digest,drive_q24,prediction_q24:vec![0;8],
            queue_age_micros:1,latency_micros:1,observed_memory_bytes:4096,transient_allocation_bytes:4096,
            status:NeuronFeatureTerminalStatusV1::Succeeded,
        })))
    }
}
fn metric_check(def:&Typed,owner:&Store,last:&CellStepInputV1,proof:Digest32,table:&Value)->Value{
    let p=def.native.metric_profile();
    let t=def.native.role();
    let thresholds=p.required_metrics.iter().map(|k| RoleMetricThresholdV1{
        kind:*k,direction:RoleMetricDirectionV1::AtLeast,threshold_value:1_000_000,tolerance:0,minimum_sample_count:64
    }).collect();
    let policy=checked(RoleMetricAcceptancePolicyV1::new(p,thresholds));
    let m=table.as_array().unwrap();
    assert_eq!(m.len(),5);
    let values=p.required_metrics.iter().zip(m).map(|(k,row)|{
        let hits=row[0].as_u64().unwrap();
        let n=row[1].as_u64().unwrap();
        assert!(0<n && hits<=n && n<=512);
        CellRoleMetricV1{kind:*k,unit:k.unit(),value:(1_000_000*hits/n) as i64,sample_count:n,
            observation_digest:d(&format!("memory-observations|{k:?}|{row}|{proof}"))}
    }).collect();
    let receipt=CellRoleMetricReceiptV1{
        cell_id:t.cell_id.clone(),generation:t.generation,role:t.role,proposer_id:t.owner_module.clone(),
        evaluator_id:t.evidence_owner.clone(),profile_digest:checked(p.content_digest()),
        baseline_digest:p.no_change_baseline_digest,evaluation_window_digest:p.future_window_digest,
        metrics:values,evidence_digest:checked(def.role_evidence_digest(owner,last,proof)),
        authority:AuthorityPosture::DENY_ALL
    };
    let verified=checked(def.check_role_metrics(owner,last,proof,&receipt));
    let result=checked(policy.evaluate(p,&receipt));
    assert_eq!(result.authority,AuthorityPosture::DENY_ALL);
    assert!(def.check_role_metrics(owner,last,d("other.observation"),&receipt).is_err());
    let mut bad=receipt.clone();
    bad.evaluator_id=bad.proposer_id.clone();
    assert!(def.check_role_metrics(owner,last,proof,&bad).is_err());
    let mut bad=receipt.clone();
    bad.metrics.pop();
    assert!(def.check_role_metrics(owner,last,proof,&bad).is_err());
    let mut bad=receipt.clone();
    bad.evaluation_window_digest=d("other.window");
    assert!(def.check_role_metrics(owner,last,proof,&bad).is_err());
    let mut uncommitted=last.clone();
    uncommitted.operation_id=id("uncommitted");
    assert!(def.check_role_metrics(owner,&uncommitted,proof,&receipt).is_err());
    let mut bad=receipt.clone();
    bad.metrics[0].sample_count=1;
    assert_eq!(checked(policy.evaluate(p,&bad)).disposition,RoleMetricDecisionDispositionV1::InsufficientEvidence);
    let mut altered=receipt.clone();
    altered.metrics[0].value=0;
    // This checks binding and types, not whether the value agrees with raw outcomes.
    assert!(def.check_role_metrics(owner,last,proof,&altered).is_ok());
    assert_eq!(checked(policy.evaluate(p,&altered)).disposition,RoleMetricDecisionDispositionV1::Fail);
    json!({"checked":verified.to_string(),"profile":receipt.profile_digest.to_string(),
        "receipt":receipt.evidence_digest.to_string(),"policy":policy.content_digest().to_string(),
        "decision":format!("{:?}",result.disposition),"decision_digest":result.decision_digest.to_string(),
        "typed_false_claim_accepted":true,"missing_metric_or_binding_rejected":5,
        "measures":receipt.metrics.iter().map(|v|json!([format!("{:?}",v.kind),v.value,v.sample_count])).collect::<Vec<_>>()})
}
fn main(){
    let mut data=vec![];
    std::io::stdin().read_to_end(&mut data).unwrap();
    let rows:Vec<Query>=checked(serde_json::from_slice(&data));
    assert_eq!(rows.len(),512);
    let window=Digest32::of_bytes(&data);
    let location=scope("read-window");
    let base=definition();
    let (typed,profile)=describe(&base,CellRoleV1::MemoryRead,window);
    assert!(base.clone().bind_role(CellFamilyV1::Control,&location,typed.clone(),profile.clone()).is_err());
    let def=checked(base.bind_role(CellFamilyV1::Memory,&location,typed,profile));
    let mut owner=checked(Store::new(1,512));
    checked(owner.admit(location.clone(),&def,window,1));
    let mut adapter=Head{calls:0,weights:checked(serde_json::from_slice(SPEC))};
    let encoder=CellRoleEncoderV1(&Encoder);
    let mut decisions=Vec::new();
    let mut latest=None;
    let mut chain=window;
    let mut last_checkpoint=None;
    let mut references=Vec::new();
    for (i,row) in rows.iter().enumerate(){
        let now=100*(i as u64+1);
        let input=CellStepInputV1{
            operation_id:id(&format!("read.{i}")),scope:location.clone(),source_frontier:window,
            objective_digest:d("objective"),ndu_snapshot_digest:d("no-online-update"),
            monotonic_micros:now,deadline_micros:now+90,observation:checked(serde_json::to_vec(row)),
            candidates:def.candidates.iter().map(|c|CellCandidateMaskV1{candidate_id:c.candidate_id.clone(),allowed:true}).collect()
        };
        assert!(def.role_evidence_digest(&owner,&input,chain).is_err());
        let ready=checked(prepare_cell_step(&def,&owner,&encoder,input.clone(),now));
        let evaluated=checked(infer_cell(ready,&mut owner,&mut adapter,now+1));
        let proposal=checked(decide_cell(evaluated,now+3));
        let r=checked(commit_cell_step(&mut owner,proposal,now+4));
        assert_eq!(r.authority,AuthorityPosture::DENY_ALL);
        assert!(!r.deadline_exceeded);
        if let Some(old)=last_checkpoint {assert_eq!(r.checkpoint_before,old);}
        last_checkpoint=Some(r.checkpoint_after);
        match checked(enter_cell_step(&def,&owner,&encoder,input.clone(),now+5)){
            CellStepEntryV1::Replayed(receipt)=>assert_eq!(r,*receipt),
            _=>panic!("repeated dispatch")
        }
        let selected=def.candidates.iter().position(|c|c.candidate_id==r.selected_candidate).unwrap();
        let reply=match selected {
            6=>json!(["conflict","",[]]),
            7=>json!(["abstain","",[]]),
            v=>{
                let (_,slots)=memory(&input.observation);
                let (blob,sources)=&slots[v];
                json!(["return",blob,sources])
            }
        };
        let obs=d(&format!("{}|{}|{}|{}",chain,i,r.operation_digest,reply));
        chain=checked(def.role_evidence_digest(&owner,&input,obs));
        references.push(chain.to_string());
        decisions.push(reply);
        latest=Some(input);
    }
    assert_eq!(adapter.calls,rows.len());
    let mut audit=Value::Null;
    if let Some(path)=std::env::args().nth(1){
        let document=checked(std::fs::read(path));
        let record:Value=checked(serde_json::from_slice(&document));
        assert_eq!(record["chain"],chain.to_string());
        assert_eq!(record["window"],window.to_string());
        let proof=Digest32::of_bytes(&document);
        audit=metric_check(&def,&owner,&latest.unwrap(),proof,&record["counts"])
    }
    println!("{}",json!({"metrics":audit,"window":window.to_string(),"chain":chain.to_string(),
        "calls":adapter.calls,"hia_steps":CALLS.load(Ordering::Relaxed),"weights":def.runtime.weights_digest.to_string(),
        "bundle":def.bundle_digest.to_string(),"references":references,"decisions":decisions,"authority":"DENY_ALL"}))
}

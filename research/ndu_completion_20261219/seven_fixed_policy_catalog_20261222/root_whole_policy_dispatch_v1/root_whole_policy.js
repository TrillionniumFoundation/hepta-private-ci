"use strict";
// Whole-policy quantization uses the unchanged seven-column exact feasibility gate.
function rootDyadicDenominator(value,w){
  w.need(typeof value==="number"&&Number.isSafeInteger(value)&&value>=1&&value<=4294967296,"root_denominator_range");
  const d=w.ck(BigInt(value));w.tick("integer_ops",2);
  w.need((d&(d-1n))===0n,"root_denominator_dyadic");return d;
}
function rootPairCertificate(p,D,mean,full,w){
  w.need(D>0n&&mean>=0n&&full>=0n&&w.add(mean,full)===D,"root_pair_simplex");
  return verifySevenCertificate(p,{
    basis:Array.from({length:6},(_,j)=>4*p.contexts+j),
    D,N:[mean,full,0n,0n,0n,0n],M:Array(6).fill(0n)
  },w);
}
function checkRootPairQuantization(p,ratio,denominator,w,progress){
  w.need(progress&&Array.isArray(progress.completed),"root_progress");
  const D=rootDyadicDenominator(denominator,w);
  for(const value of [ratio.mean,ratio.full,ratio.denominator])w.ck(value,128);
  w.need(ratio.denominator>0n&&ratio.mean>0n&&ratio.full>0n
    &&w.add(ratio.mean,ratio.full)===ratio.denominator,"original_root_ratio");
  const mean=rootPairCertificate(p,1n,1n,0n,w);
  progress.mean_column=mean;progress.completed.push("mean_column");
  w.need(mean.saved_four_metrics_and_raw_MAC_feasible,"mean_column_not_feasible");
  const original=rootPairCertificate(p,ratio.denominator,ratio.mean,ratio.full,w);
  progress.original_ratio=original;progress.completed.push("original_ratio");
  w.need(original.saved_recovery_candidate,"original_root_ratio_not_feasible_gain");
  const scaled=w.mul(D,ratio.full);w.tick("integer_ops",2);
  const full=w.ck(scaled/ratio.denominator),remainder=w.ck(scaled%ratio.denominator),meanCount=w.sub(D,full);
  w.need(full>0n&&meanCount>0n,"both_original_policies_required");
  progress.counts={denominator:String(D),mean:String(meanCount),full:String(full),
    floor_remainder:String(remainder),floor_divisor:String(ratio.denominator)};
  const candidate=rootPairCertificate(p,D,meanCount,full,w);
  progress.dyadic_candidate=candidate;progress.completed.push("dyadic_candidate");
  w.need(candidate.saved_recovery_candidate,"dyadic_root_not_feasible_gain");
  w.need(candidate.strict_same_mu_root_gain,"dyadic_root_not_strict_same_mu");
  const q=candidate.same_mu_max_moment_ratio.value;
  w.need(w.cmp(w.ck(BigInt(q[0])),w.ck(BigInt(q[1])))<0,"dyadic_root_ratio_not_below_one");
  return {D,meanCount,fullCount:full};
}
function makeRootTicketSelector(spec){
  const D=spec.denominator,full=spec.full_count;
  if(!Number.isSafeInteger(D)||D<1||D>4294967296
    ||!Number.isSafeInteger(full)||full<0||full>D)throw Error("selector_count_range");
  const d=BigInt(D);if((d&(d-1n))!==0n)throw Error("selector_count_dyadic");
  if(!spec.mean||!spec.full||spec.mean.name!=="mean600"||spec.full.name!=="full_root600")throw Error("selector_whole_policies");
  const encoded=JSON.stringify({mean:spec.mean,full:spec.full});
  if(encoded.length>32768||utf8(encoded).length>32768)throw Error("selector_identity_cap");
  const copy=JSON.parse(encoded);
  function freeze(value){if(value&&typeof value==="object"){for(const v of Object.values(value))freeze(v);Object.freeze(value);}return value;}
  freeze(copy);
  let attempted=false,state="unused",selected=null,firstError=null;
  const status=()=>({state,attempted,selected,first_error:firstError,denominator:D,
    full_count:full,mean_count:D-full,external_uniformity_verified:false,
    physical_mixture_verified:false});
  return Object.freeze({
    dispatch(ticket,runWholePolicy){
      if(attempted)throw Error("root_ticket_already_consumed");
      if(typeof ticket!=="number"||!Number.isSafeInteger(ticket)||ticket<0||ticket>=D)throw Error("uniform_ticket_range");
      if(typeof runWholePolicy!=="function")throw Error("whole_policy_continuation");
      attempted=true;selected=ticket<full?"full_root600":"mean600";state="selected";
      const policy=selected==="full_root600"?copy.full:copy.mean;
      try{
        // Exactly one supplied whole-policy continuation. No encoder, RNG or weight operation here.
        const value=runWholePolicy(policy);
        state="continuation_returned";return value;
      }catch(error){state="continuation_threw";firstError=String(error&&error.message||error);throw error;}
    },
    status
  });
}
const RootWholePolicy=(()=>{
  const authorized=new WeakMap();
  const INPUT=Object.freeze({
    packet_bytes:1123530,packet_sha256:"a3dba7b0ed8bd997f1501904e830c0f9f8d628208486cbc26d4a3de97fd471d2",
    plan_bytes:23781,plan_sha256:"1aa39e6a671f8de5c4b243038d2e1cb0a759459ddbc0909dab31c16425f8eb1c",
    original_commit:"d03309dfd067cd07c7ed76390900b947308f17aa",
    bundle_bytes:8474,bundle_sha256:"536aabaa35c9d3cf68c38637782c20be1c0a1a0e2ddba7ee63328724589265fe"
  });
  const RATIO=Object.freeze({mean:235955053764687502109n,full:36989144014054156088n,denominator:272944197778741658197n});
  function verify(packetText,planText,bundleText,reducedCaps={}){
    const w=makeSevenLPWork(reducedCaps),progress={completed:[],mean_column:null,original_ratio:null,counts:null,dyadic_candidate:null};
    const wrapper={hash_calls:0,hash_input_bytes:0,output_cap_bytes:2097152};
    let admission=null,counts=null,bundle=null,certificate=null,error=null;
    try{
      w.need(typeof packetText==="string"&&packetText.length===INPUT.packet_bytes,"fixed_packet_length");
      w.need(typeof planText==="string"&&planText.length===INPUT.plan_bytes,"fixed_plan_length");
      w.need(/^[\x00-\x7f]*$/.test(packetText)&&/^[\x00-\x7f]*$/.test(planText),"fixed_ascii_inputs");
      const planBytes=utf8(planText);wrapper.hash_calls++;wrapper.hash_input_bytes+=planBytes.length;
      w.need(sha256(planBytes)===INPUT.plan_sha256,"fixed_plan_sha256");
      w.need(typeof bundleText==="string"&&bundleText.length===INPUT.bundle_bytes,"fixed_bundle_length");
      w.need(/^[\x00-\x7f]*$/.test(bundleText),"fixed_ascii_bundles");
      const bundleBytes=utf8(bundleText);wrapper.hash_calls++;wrapper.hash_input_bytes+=bundleBytes.length;
      w.need(sha256(bundleBytes)===INPUT.bundle_sha256,"fixed_bundle_sha256");
      bundle=JSON.parse(bundleText);
      const plan=JSON.parse(planText);
      w.need(plan.mode==="saved_catalog_actual"&&plan.payload_sha256===INPUT.packet_sha256,"fixed_actual_plan");
      const admitted=admitSevenCatalog(packetText,plan,w);admission=admitted.admission;
      w.need(admitted.problem.population===1078&&admitted.problem.contexts===512,"fixed_P1078_C512");
      w.need(bundle.schema==="hepta.whole-policy-root-bundles.v1"
        &&JSON.stringify(bundle.source)===JSON.stringify(admission.source),"whole_policy_epoch");
      for(let j=0;j<2;j++)w.need(bundle.policies[j].name===admission.columns[j+1].name
        &&JSON.stringify(bundle.policies[j].provenance)===JSON.stringify(admission.columns[j+1].provenance),"whole_policy_parameter_binding");
      counts=checkRootPairQuantization(admitted.problem,RATIO,4294967296,w,progress);
      w.need(w.state.counts.exact_rows===3*(2048+7+512),"all_three_full_gate_passes");
    }catch(e){error={code:e&&e.code||e&&e.message||"Error",message:String(e&&e.message||e)};
      if(w.state.first_error===null)w.state.first_error=error;}
    const result={schema:"hepta.whole-policy-root-quantization.v1",passed:error===null,first_error:error,
      scope:"exact dyadic whole-policy root weights on the fixed continuous-F64 saved table only",
      input:INPUT,admission,progress,work:w.state,wrapper_work:wrapper,
      exact_gate_reused:"verifySevenCertificate; zero dual witness; feasibility and ratio only, no LP or optimality claim",
      root_ticket_contract:{D:4294967296,uniform_external_ticket_required:true,uniform_conditional_on_input_required:true,
        ticket_generated_here:false,policy_selected_before_either_encoder:true,selected_policy_keeps_all_18_parameters_and_3_buffers:true},
      remaining_physical_obligations:["external ticket uniformity and independence","selected whole-policy load and execution",
        "root selection, loading and dispatch costs","internal soft routing to physical branch law",
        "decoder and worker completion","original worker forty-case qualification"],
      dispatcher_overhead_certified:false,internal_routing_quantized:false,decoder_completed:false,physical_mixture_verified:false,
      model_calls:0,AD_calls:0,exp_calls:0,log_calls:0,LP_solves:0,RNG_calls:0,updates:0};
    const text=JSON.stringify(result)+"\n",outputBytes=utf8(text).length;
    if(outputBytes>2097152)throw Error("root_quantization_output_cap");
    if(error===null){
      certificate=Object.freeze({schema:"hepta.root-ticket-capability.v1",packet_sha256:INPUT.packet_sha256});
      authorized.set(certificate,{denominator:Number(counts.D),full_count:Number(counts.fullCount),
        mean:bundle.policies[0],full:bundle.policies[1]});
    }
    return {result,text,output_bytes:outputBytes,certificate};
  }
  function createRequest(certificate){
    if(!authorized.has(certificate))throw Error("original_verified_root_capability");
    return makeRootTicketSelector(authorized.get(certificate));
  }
  return Object.freeze({verify,createRequest});
})();

"use strict";
const RootVisibility32=(()=>{
  const authorized=new WeakMap();
  const INPUTS=Object.freeze({
    packet:{bytes:1123530,sha256:"a3dba7b0ed8bd997f1501904e830c0f9f8d628208486cbc26d4a3de97fd471d2"},
    expected:{bytes:23781,sha256:"1aa39e6a671f8de5c4b243038d2e1cb0a759459ddbc0909dab31c16425f8eb1c"},
    feature:{bytes:31736,sha256:"9eb180178edc000d92eeac359163cddc219b8a6e77ba0dabba47b318f9877124"},
    binding:{bytes:867,sha256:"b07a3da4847e74e97ef4bb7817e2dedfd7bf714c6151a16ca1c3b82c58298ef7"},
    optimum:{bytes:67269,sha256:"dbaa22e4d9810a89d978d3c6a524fca8bb27443784197e17795cefd888517d92"},
    bundles:{bytes:8474,sha256:"536aabaa35c9d3cf68c38637782c20be1c0a1a0e2ddba7ee63328724589265fe"}
  });
  function verify(packetText,expectedText,featureText,bindingText,optimumText,bundleText){
    const started=Date.now(),deadline=started+20000;
    const progress={original:null,all_mean:null,rounded:null,completed:false};
    const wrapper={hash_calls:0,hash_bytes:0,json_parses:0,join_serialized_bytes:0,certificate_parse:null};
    const admissionRecord={};let phase="fixed_inputs",admission=null,counts=null,error=null,admissionWork=null;
    function same(a,b,w){
      const x=JSON.stringify(a),y=JSON.stringify(b);wrapper.join_serialized_bytes+=x.length+y.length;
      w.need(wrapper.join_serialized_bytes<=262144,"visibility32_join_text_cap");
      w.checkpoint();return x===y;
    }
    function fixed(text,pin,w){
      w.need(typeof text==="string"&&text.length===pin.bytes&&/^[\x00-\x7f]*$/.test(text),"visibility32_fixed_text_shape");
      const bytes=utf8(text);wrapper.hash_calls++;wrapper.hash_bytes+=bytes.length;
      w.need(wrapper.hash_calls<=3&&wrapper.hash_bytes<=131072,"visibility32_fixed_hash_cap");
      w.need(bytes.length===pin.bytes&&sha256(bytes)===pin.sha256,"visibility32_fixed_text_pin");
      wrapper.json_parses++;w.checkpoint();return JSON.parse(text);
    }
    try{
      admissionWork=makeConditional12Work({},deadline);admissionRecord.integer_work=admissionWork.state;
      const binding=fixed(bindingText,INPUTS.binding,admissionWork);
      const old=fixed(optimumText,INPUTS.optimum,admissionWork),bundle=fixed(bundleText,INPUTS.bundles,admissionWork);
      admissionWork.need(old.schema==="hepta.visibility-conditional12.saved-run.v1"
        &&old.status==="exact_conditional_matrix_optimum"&&old.first_error===null
        &&old.numerical_and_exact.status==="exact_conditional_matrix_optimum"
        &&old.numerical_and_exact.first_error===null&&old.new_model===0&&old.new_AD===0,"visibility32_actual_optimum_record");
      phase="same_saved_data_admission";
      const a=admitVisibility12Catalog(packetText,expectedText,featureText,binding,admissionWork,admissionRecord);
      admission=a.admission;
      admissionWork.need(a.problem.scope==="fixed_visibility_saved_F64"
        &&same(old.admission,admission,admissionWork),"visibility32_same_actual_admission");
      admissionWork.need(bundle.schema==="hepta.whole-policy-root-bundles.v1"
        &&same(bundle.source,admission.catalog.source,admissionWork),"visibility32_bundle_epoch");
      for(let j=0;j<2;j++)admissionWork.need(bundle.policies[j].name===admission.catalog.columns[j+1].name
        &&same(bundle.policies[j].provenance,admission.catalog.columns[j+1].provenance,admissionWork),"visibility32_complete_policy_join");
      phase="original_certificate_mean_and_rounding";
      counts=verifyVisibility32ThreePoints(a.problem,old.numerical_and_exact.certificate,deadline,progress);
      wrapper.certificate_parse=progress.certificate_parse;
      admissionWork.need(same(progress.original,old.numerical_and_exact.verified,admissionWork),"visibility32_saved_certificate_reverification");
      const works=[progress.original_work,progress.mean_work,progress.rounded_work];
      admissionWork.need(works.every(w=>w.counts.exact_rows===3086&&w.counts.determinants===0&&w.counts.bases_attempted===0)
        &&works.reduce((sum,w)=>sum+w.counts.exact_rows,0)===9258,"visibility32_three_complete_passes");
      admissionWork.checkpoint();phase="completed";
    }catch(e){
      error={code:e&&e.code||String(e&&e.message||e),phase};
      if(admissionWork&&admissionWork.state.first_error===null)admissionWork.state.first_error=error;
    }
    const result={schema:"hepta.visibility-conditional12.q32-fixed-pair.v1",
      passed:error===null,status:error===null?"exact_saved_two_state_Q32_feasible":"incomplete_or_rejected",
      phase,first_error:error,inputs:INPUTS,admission,admission_work:admissionRecord,progress,wrapper_work:wrapper,
      elapsed_ms:Date.now()-started,source_optimality:progress.original?progress.original.optimality:"not_reverified",
      original_certificate_no_basis_search:true,
      rounded_optimality:"not claimed; supplied Q32 weights receive feasibility and strict-gain checks only",
      runtime_input:"512 original little-endian f32 bytes; read x[64] before either complete policy",
      root_law:{state0:"mean600, ticket must be null",state1:"external uniform integer ticket in [0,2^32), full below fixed count",
        ticket_generation_here:false,uniform_conditional_on_input_required:true,complete_policy_only:true},
      scope:"same frozen binary64 table and prototype visibility bit; no population or physical-execution guarantee",
      pending:["uniform state1 ticket and its physical cost","selected whole-policy load and 18-parameter/3-buffer identity",
        "actual input payload and prototype visibility semantics at inference","all selected loading/dispatch/encoder/routing/decoder costs",
        "internal physical branch law and worker completion"],
      work_contract:{shared_ms:20000,original12_caps_unchanged:true,admission_instances:1,verification_instances:3,
        required_verification_rows:9258,required_convex_coordinate_checks:14,output_cap_bytes:2097152},
      completed_verification_rows:[progress.original_work,progress.mean_work,progress.rounded_work].filter(Boolean).reduce((s,w)=>s+w.counts.exact_rows,0),
      model_calls:0,AD_calls:0,LP_searches:0,determinants:0,RNG_calls:0,log_calls:0,exp_calls:0,
      physical_dispatcher_verified:false,dispatcher_cost_certified:false};
    const text=JSON.stringify(result)+"\n",outputBytes=utf8(text).length;
    if(outputBytes>2097152)throw Error("visibility32_output_cap");
    let certificate=null;
    if(error===null){
      certificate=Object.freeze({schema:"hepta.visibility32.request-capability.v1",
        feature_sha256:INPUTS.feature.sha256,optimum_sha256:INPUTS.optimum.sha256});
      authorized.set(certificate,{fullCount:counts.fullCount,bundleText});
    }
    return {result,text,output_bytes:outputBytes,certificate};
  }
  function createRequest(certificate,xBytes){
    if(!authorized.has(certificate))throw Error("visibility32_original_verified_capability");
    const a=authorized.get(certificate);return makeVisibility32Selector(a.fullCount,a.bundleText,xBytes);
  }
  return Object.freeze({verify,createRequest});
})();

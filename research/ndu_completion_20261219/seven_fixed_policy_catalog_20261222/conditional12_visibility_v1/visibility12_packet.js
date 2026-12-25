"use strict";
// Existing catalog admission is reused; its six-variable solver is never called.
const VISIBILITY12_FIXED=Object.freeze({
  expected:{bytes:23781,sha256:"1aa39e6a671f8de5c4b243038d2e1cb0a759459ddbc0909dab31c16425f8eb1c"},
  P:{bytes:211074,sha256:"912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5"},
  C:{bytes:101091,sha256:"1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47"},
  feature_module:{bytes:11599,sha256:"fdc33ce516d0eafb4c2c66cb6c56eba4097bcf51866fe71c8ff99f5bffc2d073"},
  original_P_x:"befdfab7b21f5eca13543150e94af644bdd30d3a23bd2b18f30d5308ca85bf0b"
});
function admitVisibility12Catalog(packetText,expectedText,featureText,binding,w,record={}){
  record.legacy_work=null;record.feature_fields=0;record.new_word_decodes=0;record.new_input_bytes=0;record.hash_bytes=0;
  function keys(o,n){w.need(o&&typeof o==="object"&&!Array.isArray(o)
    &&Object.keys(o).sort().join("|")===n.slice().sort().join("|"),"visibility_closed_keys");}
  function charge(n){record.feature_fields+=n;w.need(record.feature_fields<=20000,"visibility_feature_field_cap");}
  function same(a,b){
    charge(1);if(a===null||b===null||typeof a!=="object"||typeof b!=="object")return a===b;
    if(Array.isArray(a)!==Array.isArray(b))return false;
    const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();
    return ka.length===kb.length&&ka.every((k,i)=>k===kb[i]&&same(a[k],b[k]));
  }
  function validPin(p){return p&&typeof p==="object"&&!Array.isArray(p)&&Object.keys(p).sort().join("|")==="bytes|sha256"&&Number.isSafeInteger(p.bytes)&&p.bytes>0&&p.bytes<=2097152
    &&typeof p.sha256==="string"&&/^[0-9a-f]{64}$/.test(p.sha256);}
  function textPin(text,p,cap){
    w.need(typeof text==="string"&&text.length<=cap&&validPin(p),"visibility_text_pin_shape");
    const bytes=utf8(text);record.new_input_bytes+=bytes.length;record.hash_bytes+=bytes.length;
    w.need(record.new_input_bytes<=131072&&record.hash_bytes<=131072,"visibility_new_text_cap");
    w.need(bytes.length===p.bytes&&sha256(bytes)===p.sha256,"visibility_text_pin");w.checkpoint();
  }
  textPin(expectedText,VISIBILITY12_FIXED.expected,65536);
  keys(binding,["schema","feature","source","producer_result","producer_manifest","H"]);
  w.need(binding.schema==="hepta.visibility-bit.actual-binding.v1","visibility_actual_binding_schema");
  keys(binding.source,["feature_module","source_freeze"]);
  w.need(same(binding.source.feature_module,VISIBILITY12_FIXED.feature_module)
    &&validPin(binding.source.source_freeze)&&validPin(binding.producer_result)&&validPin(binding.producer_manifest),"visibility_producer_pins");
  const h=binding.H;
  keys(h,["job_id","request_digest","exit_code","complete","durable","terminal_confirmed","stdout_eof","stderr_eof","stdout_bytes","stderr_bytes"]);
  w.need(Number.isSafeInteger(h.stdout_bytes)&&h.stdout_bytes>=0&&h.stdout_bytes<=1048576
    &&Number.isSafeInteger(h.stderr_bytes)&&h.stderr_bytes>=0&&h.stderr_bytes<=1048576,"visibility_closed_stream_counts");
  w.need(h&&h.exit_code===0&&h.complete===true&&h.durable===true&&h.terminal_confirmed===true
    &&h.stdout_eof===true&&h.stderr_eof===true&&typeof h.job_id==="string"&&h.job_id.length>0&&h.job_id.length<=100
    &&typeof h.request_digest==="string"&&/^[0-9a-f]{64}$/.test(h.request_digest),"visibility_closed_producer_H");
  textPin(featureText,binding.feature,65536);
  const expected=JSON.parse(expectedText),f=JSON.parse(featureText);
  w.need(expected.mode==="saved_catalog_actual","visibility_actual_catalog");
  w.need(f.schema==="hepta.visibility-bit.partition.v1"&&f.status==="complete"
    &&f.new_model===0&&f.new_AD===0&&f.new_RNG===0&&f.target_label_payload_decodes===0&&f.whole_archive_contains_target_label_bytes===true,"visibility_completed_extraction");
  w.need(same(f.feature,{source:"original request x",column_zero_based:64,selection_time:"before complete policy",
    states:[0,1],target_label_decoded:false,ID_used_as_feature:false}),"visibility_public_bit_contract");
  w.need(f.original_constructor_blob==="3f24fda8fe94498545667a80a836f216fb7eee70"
    &&f.observability_scope==="fixed corrupted-digits prototype with an explicitly supplied visibility mask","visibility_prototype_scope");
  keys(f.inputs,["P","C","expected"]);
  for(const k of ["P","C","expected"])w.need(same(f.inputs[k],VISIBILITY12_FIXED[k]),"visibility_original_input_pin");
  w.need(f.packet_sha256===expected.payload_sha256&&same(f.catalog_source,expected.source),"visibility_catalog_join");
  const parts=[];
  for(const [name,N]of [["P",1078],["C",512]]){
    w.need(same(f[name+"_ids"],expected[name+"_ids"]),"visibility_exact_ID_order");
    const p=f.partitions[name];keys(p,["bits","words_u32_hex","counts"]);
    w.need(Array.isArray(p.bits)&&p.bits.length===N&&Array.isArray(p.words_u32_hex)&&p.words_u32_hex.length===N,"visibility_partition_shape");
    let ones=0;
    for(let i=0;i<N;i++){
      charge(2);const word=p.words_u32_hex[i],bit=p.bits[i];
      w.need(["00000000","80000000","3f800000"].includes(word)&&bit===(word==="3f800000"?1:0),"visibility_word_bit_join");
      ones+=bit;
    }
    w.need(same(p.counts,[N-ones,ones]),"visibility_partition_counts");parts.push(p.bits.slice());
    const a=f.arrays[name];
    w.need(a&&same(a.x.shape,[N,128])&&a.x.dtype==="<f4"&&same(a.id.shape,[N])&&a.id.dtype==="<i8","visibility_array_shapes");
  }
  w.need(f.arrays.P.x.legacy_array_identity===VISIBILITY12_FIXED.original_P_x,"visibility_constructor_array_join");
  w.need(parts[1].every((x,k)=>x===parts[0][k]),"visibility_C_feature_prefix");
  const legacy=makeSevenLPWork();record.legacy_work=legacy.state;record.legacy_public_calls=0;
  const guarded={};
  for(const [k,value]of Object.entries(legacy))guarded[k]=typeof value!=="function"?value:(...args)=>{
    record.legacy_public_calls++;w.need(record.legacy_public_calls<=2000000,"visibility_legacy_call_cap");
    if(record.legacy_public_calls%256===0)w.checkpoint();
    return value(...args);
  };
  const original=admitSevenCatalog(packetText,expected,guarded);w.checkpoint();
  const packet=JSON.parse(packetText);record.cells=7*1078*5;
  const decoder={...w,tick:(k,n=1)=>{
    if(k==="word_decodes"){record.new_word_decodes+=n;w.need(record.new_word_decodes<=37730,"visibility_word_decode_cap");
      if(record.new_word_decodes%128===0)w.checkpoint();}
    else w.tick(k,n);
  }};
  const decoded=packet.columns.map(col=>({
    values:Array.from({length:1078},(_,i)=>col.P.metrics_words.slice(4*i,4*i+4).map(word=>sevenWordInteger(word,decoder))),
    raw:col.P.raw_MAC_words.map(word=>sevenWordInteger(word,decoder))
  }));
  const problem=buildVisibility12Problem(decoded,parts[0],parts[1],original.admission.C_to_P,1074,w,record);
  verifyVisibility12ConstantCollapse(problem,original.problem,w,record);w.checkpoint();
  record.admission_complete=true;
  return {problem,admission:{catalog:original.admission,feature_binding:binding,partition_counts:f.partitions.P.counts,
    cohort_partition_counts:f.partitions.C.counts,original_input_pins:f.inputs,
    feature_projection:"ordinal row x[64], never ID-to-action lookup",same_mu:"511*sum_C + 512*vertex, divided by 512^2",
    data_binding_verified:true,source_scope:"Root-pinned actual producer bytes; this JS kernel does not reread NPZ/H originals",
    optimized_class:"two fixed visibility-block simplexes over seven complete policies",
    deployment:null,feature_producer_scope:f.observability_scope},work:record};
}

function solveVisibility12BoundPacket(packetText,expectedText,featureText,binding,candidateCaps={}){
  const start=Date.now(),deadline=start+20000,run={schema:"hepta.visibility-conditional12.saved-run.v1",
    status:"incomplete",phase:"admission",first_error:null,admission:null,admission_work:null,
    numerical_and_exact:null,new_model:0,new_AD:0,dispatcher:null,elapsed_ms:null};
  let w=null;const record={};run.admission_work=record;
  try{
    w=makeConditional12Work({},deadline);record.integer_work=w.state;
    const admitted=admitVisibility12Catalog(packetText,expectedText,featureText,binding,w,record);
    run.admission=admitted.admission;run.phase="candidate_and_exact";
    run.numerical_and_exact=solveConditional12SavedProblem(admitted.problem,candidateCaps,deadline);
    const child=run.numerical_and_exact;
    if(child.first_error){run.first_error=child.first_error;run.status="incomplete";}
    else run.status=child.status;
  }catch(error){
    if(w===null&&error&&error.work)record.integer_work=error.work;
    run.first_error={code:error&&error.code||String(error&&error.message||error),phase:run.phase};
  }
  run.elapsed_ms=Date.now()-start;
  run.scope="fixed binary64 saved table, one root-visible bit and two finite simplexes; not a global neural/continuous optimum";
  run.work_contract={shared_ms:20000,extra_text_bytes:131072,extra_words:37730,allocated_integer_cells:131072,
    original_admission:record.legacy_work?record.legacy_work.limits:null};
  const text=JSON.stringify(run)+"\n";if(text.length>2097152)throw Error("visibility_run_output_cap");
  return {result:run,text};
}

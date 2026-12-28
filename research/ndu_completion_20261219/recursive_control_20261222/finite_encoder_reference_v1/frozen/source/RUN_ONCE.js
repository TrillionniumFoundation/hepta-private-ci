"use strict";
return function makeRunOnce(sources,inputs,truth) {
  const names=["ARITHMETIC.js","LATENT_MODEL.js","HISTORY_ORACLE.js","LATENT_DP.js","CHECKS.js"];
  const factories=names.map(name=>{
    if(typeof sources[name]!=="string") throw new Error("Missing frozen source: "+name);
    return new Function(sources[name])();
  });
  let consumed=false, retained=null;
  function runOnce() {
    if(consumed) throw new Error("EntryAlreadyConsumed");
    consumed=true;
    const progress={rows:[],current:null,context:null};
    let Q=null,W=null,summary=null,failure=null;
    const expected={
      schema:"finite-encoder-ndu-input-v1",N:[0,1,2,3],scenes:["normal","slow"],x:[0,1],
      initial_budget:3,initial_clock:3,initial_mask:0,
      cost:[1,1,1,2],duration:[1,1,2,2],slow_video_duration:3,
      weights:[[14,4,6,4],[4,6,4,14]],success_numerators:[[6,4,4,2],[2,4,4,6]],
      probability_denominator:8,public_nuisance:[0,1],approximate_delta:"1/1024",
      tie_order:["stop","text","sound","image","video"]
    };
    try {
      if(JSON.stringify(inputs)!==JSON.stringify(expected)) throw new Error("FixedInputMismatch");
      Q=factories[0]();
      const limits={history_nodes:20000,latent_states:30000,
        evaluated_histories:120000,evaluated_latent_states:60000,
        branches:2000000,checks:2000000,pointwise_histories:20000,
        kernel_checks:100000,online_updates:400000};
      const counts=Object.fromEntries(Object.keys(limits).map(k=>[k,0]));
      W={limits,counts,context:value=>{progress.context=value;},retain:row=>{
        const chars=JSON.stringify(row).length;
        if(chars>36000 || JSON.stringify(progress.rows).length+chars>400000)
          Q.fail("OutputRetentionLimit",{next_row:row});
        progress.rows.push(row);
      },bump:(kind,n=1)=>{
        Q.work(n);
        if(!Object.prototype.hasOwnProperty.call(limits,kind) || !Number.isSafeInteger(n) || n<0
           || counts[kind]+n>limits[kind]) Q.fail("StateOrCheckLimit",{kind,n});
        counts[kind]+=n;
      }};
      const M=factories[1](Q,W), H=factories[2](Q,W), D=factories[3](Q,W,M);
      summary=factories[4](Q,W,M,H,D,truth,progress);
    } catch(e) {
      failure={name:e.name,message:e.message,code:e.code||null,detail:e.detail||null,stack:e.stack||null};
    }
    const result={schema:"finite-encoder-ndu-result-v1",
      status:failure?"failed":"passed",first_failure:failure,
      completed_roots:progress.rows.length,rows:progress.rows,
      current_prefix:progress.current,last_context:progress.context,summary,
      arithmetic:Q?{limits:Q.limits,counts:{...Q.counts},elapsed_ms:Q.elapsed()}:null,
      structure:W?{limits:W.limits,counts:{...W.counts}}:null,
      scope:"finite declared public model; no training, natural model, H, or production call"};
    retained=result;
    const text=JSON.stringify(result,(_,v)=>typeof v==="bigint"?{$bigint:v.toString()}:v);
    let bytes=0;
    for(const ch of text) {
      const c=ch.codePointAt(0); bytes+=c<128?1:c<2048?2:c<65536?3:4;
    }
    if(bytes>480000) {
      result.status="failed"; result.capture_failure={code:"OutputLimit",bytes};
      if(!result.first_failure) result.first_failure={name:"Error",message:"OutputLimit",
        code:"OutputLimit",detail:{bytes},stack:null};
      const e=new Error("OutputLimit; full prefix retained in snapshot()");
      e.code="OutputLimit"; throw e;
    }
    return result;
  }
  runOnce.snapshot=()=>retained;
  return Object.freeze(runOnce);
};

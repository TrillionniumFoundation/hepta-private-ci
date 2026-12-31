function verifyAllocation20(menu, out, execution, start, freeze, sourcePins) {
  const checks=[];
  function ok(value,label){if(!value)throw Error(label);checks.push(label);}
  function canon(v){if(Array.isArray(v))return v.map(canon);if(v&&typeof v==="object")return Object.fromEntries(Object.keys(v).sort().map(k=>[k,canon(v[k])]));return v;}
  const eq=(a,b)=>JSON.stringify(canon(a))===JSON.stringify(canon(b));
  function frac(n,d=1n){n=BigInt(n);d=BigInt(d);if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b];}return[n/a,d/a];}
  const read=v=>frac(v.n,v.d),add=(x,y)=>frac(x[0]*y[1]+y[0]*x[1],x[1]*y[1]),sub=(x,y)=>add(x,[-y[0],y[1]]),mul=(x,y)=>frac(x[0]*y[0],x[1]*y[1]),div=(x,y)=>frac(x[0]*y[1],x[1]*y[0]);
  const rec=x=>({n:String(x[0]),d:String(x[1])}),zero=frac(0n),one=frac(1n),sum=xs=>xs.reduce(add,zero);
  ok(out.status==="PASS_DECLARED_REAL_TARGET_ONLY"&&out.first_error===null,"actual success");
  ok(out.candidate_calls===20&&out.rows.length===20&&out.direct_product_calls===5,"exact finite call accounting");
  ok(out.candidate_imports===1&&out.reference_imports===1,"one candidate and one reference import");
  ok(execution.status==="EXITED"&&execution.exit_code===0&&!execution.timed_out&&execution.first_error===null,"outer owner terminal success");
  ok(execution.stdout_closed_after_child_terminal&&execution.stderr_closed_after_child_terminal,"both original stream handles closed after terminal");
  ok(execution.source_identity_equal&&execution.source_integrity_errors.length===0&&eq(execution.source_before,execution.source_after),"full source identity unchanged");
  ok(eq(start.source_before,execution.source_before)&&start.child_launch_attempts===1,"one original child and matching start identity");
  ok(start.owner_id===freeze.owner_id&&execution.owner_id===freeze.owner_id,"exact owner identity");
  for(const [name,pin]of Object.entries(sourcePins)){
    ok(execution.source_before[name].bytes===pin.bytes&&execution.source_before[name].sha256===pin.sha256,"owner source pin "+name);
  }
  ok(eq(out.source_before,out.source_after),"candidate observed source pins equal");
  for(const name of ["allocation_control.py","FIXED_MENU.json","INDEPENDENT_ORACLE.py"])
    ok(eq(out.source_before[name],freeze.sources[name]),"candidate source pin "+name);
  for(const key of ["risk_calls","H_calls","model_calls","provider_calls","parameter_writes"])
    ok(out[key]===0,"no evaluator work "+key);
  const all=[...menu.positive_cases,...menu.refusal_cases],special=new Set(["journal_status","note","leaf_radii","leaf_uppers","leaf_resolved"]);
  const rationalResults=[];
  for(let i=0;i<all.length;i++){
    const c=all[i],r=out.rows[i],e=c.expected,a=c.arguments,j=r.journal;
    ok(r.id===c.id&&r.function===c.function&&r.status==="PASS","complete original row "+c.id);
    ok(eq(r.arguments,a)&&eq(r.expected,e),"frozen input and expected "+c.id);
    ok(j.status===e.journal_status,"journal phase "+c.id);
    for(const [key,value]of Object.entries(menu.mandatory_each_case))ok(j[key]===value,"zero work "+c.id+" "+key);
    if(i<menu.positive_cases.length){
      ok(r.kind==="normal"&&eq(r.result.binding,a.target_binding),"normal bound target "+c.id);
      if("result" in j)ok(eq(j.result,r.result),"journal retained result "+c.id);
      for(const [key,v]of Object.entries(e))if(!special.has(key))ok(eq(r.result[key],v),"hand expected "+c.id+" "+key);
      for(const [key,field]of [["leaf_radii","radius"],["leaf_uppers","upper"],["leaf_resolved","resolved_at_tolerance"]])
        if(key in e)ok(eq(r.result.leaves.map(v=>v[field]),e[key]),"full leaf expected "+c.id+" "+key);
      if(c.function==="mask_law"){
        ok(eq(r.result.state,a.state),"state "+c.id);
        if(r.result.status==="DIRECT_STOP_REQUIRED"){
          ok(!("value" in r.result)&&!("probabilities" in r.result)&&r.result.continue_evaluations===0,"forced STOP has no fabricated value "+c.id);
        }else{
          const x=read(a.x),remaining=sub(one,x),raw=[zero,zero,zero,zero];
          for(let latent=0;latent<2;latent++){
            const w=read(a.weights[latent]),im=mul(read(a.rates[latent][0]),x),sp=mul(read(a.rates[latent][1]),remaining);
            const atoms=[mul(sub(one,im),sub(one,sp)),mul(im,sub(one,sp)),mul(sub(one,im),sp),mul(im,sp)];
            for(let k=0;k<4;k++)raw[k]=add(raw[k],mul(w,atoms[k]));
          }
          const masks=[[0,0],[1,0],[0,1],[1,1]],kept=masks.map((m,k)=>[m,k]).filter(([m])=>m[0]+m[1]<=a.state[2]),z=sum(kept.map(([,k])=>raw[k]));
          ok(eq(raw.map(rec),r.result.raw_probabilities),"independent BigInt direct products "+c.id);
          ok(eq(rec(z),r.result.normalizer)&&eq(kept.map(([,k])=>rec(div(raw[k],z))),r.result.probabilities),"independent BigInt conditional law "+c.id);
          ok(eq(rec(sum(raw)),{n:"1",d:"1"}),"independent unit mass "+c.id);
          rationalResults.push({id:c.id,raw:raw.map(rec),normalizer:rec(z)});
        }
      }else{
        ok(eq(r.result.leaves.map(v=>({id:v.id,left:v.left,right:v.right,anchor_id:v.anchor_id})),a.leaves),"every upper leaf retained "+c.id);
        if(a.eligible_ids.length===0&&a.stop_band===null)ok(r.result.lower===null&&r.result.gap===null,"no eligible witness remains unknown");
        if(r.result.chosen_kind==="CONTINUE")ok(a.eligible_ids.includes(r.result.chosen_anchor_id),"eligible witness "+c.id);
      }
    }else{
      ok(r.kind==="refusal"&&eq(r.error,{type:e.error_type,message:e.error_message})&&eq(j.first_error,r.error),"exact actual refusal "+c.id);
      if(e.retained_anchor_ids)ok(eq(Object.keys(j.anchors??{}),e.retained_anchor_ids),"completed anchor prefix "+c.id);
      if(e.retained_leaf_ids)ok(eq((j.leaves??[]).map(v=>v.id),e.retained_leaf_ids),"completed leaf prefix "+c.id);
      for(const key of ["anchors_completed","current_anchor_index"])if(key in e)ok(j[key]===e[key],"failure counter "+c.id+" "+key);
    }
  }
  ok(eq(out.counterexamples,menu.independent_reference_contract&&{
       hole:menu.independent_reference_contract.hole_counterexample,
       removed_ineligible_leaf:menu.independent_reference_contract.removed_ineligible_leaf_counterexample}),"both adverse counterexamples retained");
  return {schema:"hepta.r383.allocation.fixed20.root-saved-output-review.v1",status:"PASS_FINITE_DECLARED_REAL_TARGET",checks:checks.length,check_labels:checks,rational_results:rationalResults,candidate_reruns:0,new_evaluator_calls:0,boundary:["external bands and admissibility are not established by this menu","the two external counterexamples retain the complete upper domain","no full DAG or global neural-parameter optimum"]};
}

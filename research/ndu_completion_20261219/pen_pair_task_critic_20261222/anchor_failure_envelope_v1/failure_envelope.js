function anchorFailureEnvelope(input) {
  const need=(ok,message)=>{if(!ok)throw Error(message);};
  const D=1n<<160n,DEN=65536n*D;
  const gcd=(a,b)=>{a=a<0n?-a:a;while(b){const r=a%b;a=b;b=r;}return a;};
  const q=(n,d)=>{const g=gcd(n,d);return{numerator:String(n/g),denominator:String(d/g)};};
  const rows=input.anchor.rows,ints=input.intervals;
  need(input.schema==="hepta.anchor-failure-envelope.input.v1"&&rows.length===128,"fixed retained input");
  need(input.anchor.head_sha256==="6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27","fixed head");
  need(JSON.stringify(ints.map(r=>r.argument))==="[[-5,2],[-5,1]]"&&ints.every(r=>r.interval.denominator_power===160),"fixed exponent intervals");
  const lo=[D,...ints.map(r=>BigInt(r.interval.lo))],hi=[D,...ints.map(r=>BigInt(r.interval.hi))];
  const coefficients=[0,0,0],eligible=[],harmful=[],unchanged=[];
  const poly=(coeff,upper)=>coeff.reduce((s,a,j)=>s+BigInt(a)*((a>=0)===upper?hi[j]:lo[j]),0n);
  for(let i=0;i<128;i++){
    const r=rows[i],b=r.original_errors,a=r.new_errors;
    need(r.pair===i&&b.length===2&&a.length===2&&[...b,...a].every(v=>v===0||v===1),"pair/error domain");
    need(b[1]===a[1]&&r.original_classes[1]===r.new_classes[1],"retained right identity");
    const delta=a[0]-b[0],p=b[1]===0?[0,delta,-delta]:[delta,-delta,0];
    need(p.every((v,j)=>v===r.delta_coefficients[j]),"retained polynomial");
    p.forEach((v,j)=>coefficients[j]+=v);
    const entry={pair:i,right_error:b[1],gain:p.map(v=>-v)};
    if(delta===-1)eligible.push(entry);else if(delta===1)harmful.push(i);else unchanged.push(i);
  }
  const totalDelta=harmful.length-eligible.length;
  need(totalDelta===-91&&harmful.length>0,"expected exposed-calibration risk delta");
  const levels=Array.from({length:eligible.length+1},(_,k)=>({k,worstLo:null,worstHi:null,vertex:null,coefficients:null,failures:null}));
  let orderedComparisons=0,vertexEvaluations=0;
  for(let vertex=0;vertex<128;vertex++){
    const losses=eligible.map(r=>({...r,weighted:r.gain.map(v=>v*(r.pair===vertex?639:511))}));
    losses.sort((a,b)=>{
      orderedComparisons++;
      const d=a.weighted.map((v,j)=>v-b.weighted[j]);
      if(d.every(v=>v===0))return a.pair-b.pair;
      if(poly(d,false)>0n)return -1;
      if(poly(d,true)<0n)return 1;
      throw Error("intervals do not identify the fixed loss ordering");
    });
    let coeff=coefficients.map((v,j)=>511*v+128*rows[vertex].delta_coefficients[j]);
    const prefix=[];
    for(let k=0;k<=eligible.length;k++){
      const l=poly(coeff,false),h=poly(coeff,true),z=levels[k];vertexEvaluations++;
      if(z.worstLo===null||l>z.worstLo)z.worstLo=l;
      if(z.worstHi===null||h>z.worstHi){z.worstHi=h;z.vertex=vertex;z.coefficients=coeff.slice();z.failures=prefix.slice();}
      if(k<eligible.length){const e=losses[k];coeff=coeff.map((v,j)=>v+e.weighted[j]);prefix.push(e.pair);}
    }
  }
  let previous=null,lastJoint=-1,lastError=-1;
  const curve=levels.map(z=>{
    need(previous===null||z.worstHi>=previous,"monotone adversarial failure envelope");previous=z.worstHi;
    const e=BigInt(511*(totalDelta+z.k)+128);
    if(e<=0n)lastError=z.k;
    if(e<=0n&&z.worstHi<0n)lastJoint=z.k;
    return{lost_improvement_count:z.k,any_failure_count_sufficient:z.k,left_error_upper:q(e,65536n),
      right_error_exact:q(0n,1n),joint_moment_lower:q(z.worstLo,DEN),joint_moment_upper:q(z.worstHi,DEN),
      uniform_under_all_failure_patterns:e<=0n&&z.worstHi<0n,worst_vertex:z.vertex,moment_coefficients_over_65536:z.coefficients};
  });
  const witness=k=>k<0||k>=levels.length?null:{...curve[k],failed_improvement_pairs:levels[k].failures};
  return{schema:"hepta.anchor-failure-envelope.result.v1",source_pins:input.source_pins,
    scope:"Exact sensitivity of one fixed anchor on exposed calibration; no deployment or independent-sample acceptance.",
    domain:"Baseline pair has completed and been durably retained; all optional successes return the frozen anchor and recoverable failures return that baseline.",
    contexts:128,contamination_weight:{numerator:"1",denominator:"512"},
    improvements:eligible.length,harmful:harmful.length,unchanged:unchanged.length,
    improvements_right_wrong:eligible.filter(r=>r.right_error===1).length,
    improvements_right_correct:eligible.filter(r=>r.right_error===0).length,harmful_pairs:harmful,
    largest_lost_improvement_count_left_error_nonincrease:lastError,
    largest_lost_improvement_count_joint_strict_gate:lastJoint,
    last_joint_safe:witness(lastJoint),first_joint_not_proved:witness(lastJoint+1),curve,
    vertex_evaluations:vertexEvaluations,interval_ordering_comparisons:orderedComparisons,
    failure_probability_independence_required:false,actual_failure_law_identified:false,
    global_reward_includes_physical_cost:false,physical_cost:null,
    baseline_not_completed_cases:"Outside this diagnostic domain; require the original failure-inclusive baseline comparison.",
    hard_kill_delivery:"Not established by in-memory fallback; persisted-baseline recovery must be implemented and observed.",
    new_model_forwards:0,new_readout_forwards:0,new_training:0,new_exponentials:0,new_H_calls:0,independent_generalization:null};
}
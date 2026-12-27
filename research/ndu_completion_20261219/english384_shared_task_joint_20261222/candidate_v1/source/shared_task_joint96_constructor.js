"use strict";

/*
 * One pre-registered joint96 equality construction. Original head arithmetic is supplied
 * unchanged. Loading this source does not solve, export, evaluate a graph, or run a model.
 */
function jointTaskNorm(p) {
  const Q=16777216n, INNER=2097120n;
  if(!Array.isArray(p)||p.length!==384||!p.every(Number.isSafeInteger))
    throw Error("384 exact integer coefficients");
  let square=0n,l1=0n,maximum=0n;
  for(const z of p){const x=BigInt(z),a=x<0n?-x:x;square+=x*x;l1+=a;if(a>maximum)maximum=a;}
  return {square,l1,maximum,checks:{
    original_inner_C:square<=INNER*INNER,
    master_coordinate:maximum<=Q/8n,
    typed_coordinate:maximum<=Q,
    typed_L1:l1<=3n*Q}};
}
function jointTaskMaster(p) {
  return p.map(code=>{
    const value=code/16777216;
    if(value*16777216!==code||Object.is(value,-0))throw Error("exact dyadic master");
    const b=new ArrayBuffer(8),v=new DataView(b);v.setFloat64(0,value,true);
    return Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join("");
  });
}
function checkJointTaskReadout(p,records,originalHead,checkpoint,out,scale=1) {
  const Q=16777216n,abs=x=>x<0n?-x:x,norm=jointTaskNorm(p);
  const need=(ok,m)=>{if(!ok)throw Error(m);};
  need(Number.isSafeInteger(scale)&&scale>=1&&scale<=1048576,"registered integer scale");
  need(Object.values(norm.checks).every(x=>x===true),"original C before head");
  Object.assign(out,{rows:[],work:{},independent_dot_multiplies:0,independent_rne:0,
    error_mass_by_level_then_side:[[0,0],[0,0]],majority_mismatched_cells:0,
    minimum_signed_margin_by_level:[null,null],uniform_coordinate_perturbation_ticks:[0,1,256]});
  const minDot=[null,null],maxFeature=[0n,0n],counts=[0,0];
  function rne(n){
    const neg=n<0n,a=abs(n);let q=a/Q,r=a%Q;
    if(2n*r>Q||(2n*r===Q&&(q&1n)===1n))q++;
    out.independent_rne++;return neg?-q:q;
  }
  for(let i=0;i<records.length;i++){
    checkpoint();
    const r=records[i],x=r.feature_q24,level=r.level,sign=BigInt(r.majority_sign);
    const score=originalHead.head(p,x,out.work),bit=score>0n?1:0;
    // Retain every completed original return before subsequent independent assertions.
    const row={index:i,level,score_q24:score.toString(),prediction:bit,
      majority_bit:r.majority_sign>0?1:0,mass_by_side:r.mass_by_side.slice(),
      ones_by_side:r.label_ones_by_side.slice(),verification:"returned_pending"};
    out.rows.push(row);
    let dot=0n;
    for(let j=0;j<384;j++){
      const a=BigInt(x[j]);dot+=BigInt(p[j])*a;out.independent_dot_multiplies++;
      if(abs(a)>maxFeature[level])maxFeature[level]=abs(a);
    }
    row.independent_dot_numerator=dot.toString();row.dot_denominator=Q.toString();
    need(score===rne(dot),"original four-projection head equals exact dot/RNE");
    const target=BigInt(r.target_ticks)*BigInt(scale),error=abs(score-target);
    row.ideal_target_ticks=target.toString();
    row.error_bound_ticks=[(BigInt(scale)*BigInt(r.sum_abs_q24)+Q).toString(),(2n*Q).toString()];
    need(2n*Q*error<=BigInt(scale)*BigInt(r.sum_abs_q24)+Q,
      "scaled inherited coefficient error plus one final head RNE");
    const margin=sign*score,signedDot=sign*dot;
    row.signed_majority_margin_ticks=margin.toString();
    if(bit!==row.majority_bit)out.majority_mismatched_cells++;
    for(let side=0;side<2;side++)
      out.error_mass_by_level_then_side[level][side]+=bit===0?
        r.label_ones_by_side[side]:r.mass_by_side[side]-r.label_ones_by_side[side];
    const old=out.minimum_signed_margin_by_level[level];
    if(old===null||margin<BigInt(old))out.minimum_signed_margin_by_level[level]=margin.toString();
    if(minDot[level]===null||signedDot<minDot[level])minDot[level]=signedDot;
    counts[level]++;
    need(margin>0n,"joint target retains its strict majority sign");
    row.verification="passed";
  }
  need(records.length===96&&counts[0]===32&&counts[1]===64,"one complete joint96 readout");
  const w=out.work;
  need(w.head_attempts===96&&w.head_returns===96&&w.projection_multiplies===147456&&
    w.attention_pairs===96&&out.independent_dot_multiplies===36864&&out.independent_rne===96,
    "exact original-head and independent-dot counts");
  need((w.projection_clips||0)===0&&(w.head_output_clips||0)===0,"no hidden clipping");
  need(JSON.stringify(out.error_mass_by_level_then_side)==="[[16,16],[0,0]]",
    "same per-side majority floor and full zero error");
  need(norm.l1>0n,"nonzero head");
  out.perturbation_by_level=[0,1].map(level=>{
    const m=BigInt(out.minimum_signed_margin_by_level[level]);
    const exactRadius=(2n*minDot[level]-Q-1n)/(2n*norm.l1);
    const scoreRadius=(Q*(m-1n)-1n)/norm.l1;
    need(exactRadius>=0n&&scoreRadius>=0n,"positive robust raw margin");
    return {level,coefficient_L1_q24:norm.l1.toString(),
      minimum_signed_pre_RNE_ticks:[minDot[level].toString(),Q.toString()],
      exact_max_uniform_integer_radius:exactRadius.toString(),
      common_saved_score_bound_max_radius:scoreRadius.toString(),
      common_bounds:out.uniform_coordinate_perturbation_ticks.map(d=>{
        const D=BigInt(d),numerator=Q*(m-1n)-norm.l1*D;
        return {coordinate_delta_ticks:d,
          all_signs_stay_in_original_feature_box:maxFeature[level]+D<=Q,
          guaranteed_signed_score_lower_ticks:[numerator.toString(),Q.toString()],
          strictly_positive:numerator>0n};
      }),
      scope:"Analytic independent coordinate perturbation inside original Q24 input box; no perturbed inputs or head calls."
    };
  });
  out.complete=true;
  return out;
}
function constructSharedPrefixFullTaskHead(full,prefix,provenance,gram,originalHead,
                                          expectedFull,expectedPrefix,checkpoint) {
  const Q=16777216n,M=32,INNER=2097120n,abs=x=>x<0n?-x:x;
  const state={schema:"hepta.fit64.shared-prefix-full-task-construction.v1",
    complete:false,constructed:false,stage:"input",failure:null,provenance,
    Gram_attempts:0,optimizer_updates:0,encoder_calls:0,external_model_calls:0,
    typed_exports:0,flow_calls:0,oracle_calls:0,host_calls:0,
    response_scale_ticks:M,bias_q24:0,gram_attempt:{},readout:{},
    actual_python_reader:null,actual_native_reader:null,actual_graph_NDU:null};
  const need=(ok,m)=>{if(!ok)throw Error(m);};
  try {
    checkpoint();
    need(Array.isArray(full)&&full.length===64&&Array.isArray(prefix)&&prefix.length===32,
      "registered64full32prefix");
    need(provenance&&typeof provenance==="object"&&!Array.isArray(provenance),"caller pins");
    need(gram&&typeof gram.gramCompile==="function"&&originalHead&&typeof originalHead.head==="function",
      "pinned original arithmetic");
    need(Array.isArray(expectedFull)&&expectedFull.length===64&&
      Array.isArray(expectedPrefix)&&expectedPrefix.length===32,"original public packet sets");
    const seen=new Set(),records=[],packets=[],targets=[],summary=[];
    for(const [level,input,expected] of [[1,full,expectedFull],[0,prefix,expectedPrefix]]){
      const keys=new Set(expected.map(r=>JSON.stringify(r.values)));
      need(keys.size===input.length,"distinct complete public keys");
      const total=[0,0],floor=[0,0];let maximumS=0n;
      for(let i=0;i<input.length;i++){
        const r=input[i],x=r.feature_q24,n=r.mass_by_side,one=r.label_ones_by_side;
        need(Array.isArray(x)&&x.length===384&&x.every(v=>Number.isInteger(v)&&Math.abs(v)<=Number(Q)),
          "same complete384 original Q24 packet");
        const key=JSON.stringify(x);
        need(keys.has(key)&&!seen.has(key),"one original key, prefix/full disjoint");
        seen.add(key);
        need(Array.isArray(n)&&Array.isArray(one)&&n.length===2&&one.length===2&&
          n.every(v=>Number.isInteger(v)&&0<=v&&v<=64)&&
          one.every((v,s)=>Number.isInteger(v)&&0<=v&&v<=n[s]),"offline counts only");
        const mass=n[0]+n[1],ones=one[0]+one[1],zeros=mass-ones,signed=ones-zeros;
        need(mass>0&&n.filter(v=>v>0).length===1,"registered per-side public cell");
        if(level===1)need(ones===0||zeros===0,"pure full cell");
        else need(mass===4&&(ones===1||ones===3),"registered prefix conditional mean plus/minus half");
        const numerator=BigInt(M)*BigInt(signed);
        need(numerator%BigInt(mass)===0n,"exact integer conditional-mean target");
        const target=Number(numerator/BigInt(mass)),sign=signed>0?1:-1;
        need(target===sign*(level===1?32:16),"fixed full32/prefix16 targets");
        let S=0n;for(const v of x)S+=abs(BigInt(v));
        if(S>maximumS)maximumS=S;
        need(2n*Q*abs(BigInt(target))>S+Q,"strict target exceeds coefficient/head RNE error");
        for(let side=0;side<2;side++){total[side]+=n[side];floor[side]+=Math.min(one[side],n[side]-one[side]);}
        records.push({level,feature_q24:x.slice(),mass_by_side:n.slice(),
          label_ones_by_side:one.slice(),majority_sign:sign,target_ticks:target,
          conditional_signed_mean:[String(signed),String(mass)],sum_abs_q24:S.toString()});
        packets.push({values:x.slice()});targets.push(target);
      }
      need(JSON.stringify(total)==="[64,64]","same complete per-level root population");
      need(JSON.stringify(floor)===(level===1?"[0,0]":"[16,16]"),"per-side Bayes floor");
      need(maximumS===(level===1?267106971n:268231774n),"original public input envelope");
      summary.push({level,cells:input.length,mass_by_side:total,minimum_error_mass_by_side:floor,
        max_sum_abs_q24:maximumS.toString(),
        coefficient_plus_head_RNE_error_ticks:[(maximumS+Q).toString(),(2n*Q).toString()],
        strict_signed_margin_lower_ticks:[
          (2n*Q*BigInt(level===1?32:16)-maximumS-Q).toString(),(2n*Q).toString()]});
    }
    need(seen.size===96,"96 joint public keys");
    state.input_admission={complete:true,rows:records.map(({feature_q24,...r})=>r),
      levels:summary,labels_offline_only:true,head_input_is_only_original384:true};
    state.stage="one_exact_joint96_gram";state.Gram_attempts=1;
    const compiled=gram.gramCompile(packets,Array.from({length:96},(_,i)=>i),targets,
      "shared_prefix_full_joint96",state.gram_attempt,checkpoint);
    state.gram=compiled;
    need(compiled.exact_right_inverse.gram_dimension===96&&
      compiled.exact_right_inverse.exact_residual_rows===96&&
      compiled.exact_right_inverse.positive_pivot_count===96,"actual exact joint96 full rank and residual");
    const p=compiled.weights_q24,norm=jointTaskNorm(p);
    state.parameter_admission={square_q48:norm.square.toString(),l1_q24:norm.l1.toString(),
      max_abs_q24:norm.maximum.toString(),inner_C_square_q48:(INNER*INNER).toString(),
      checks:norm.checks};
    if(!Object.values(norm.checks).every(x=>x===true)){
      state.stage="base_C_rejected";state.complete=true;
      state.conclusion="This single fixed equality/minimum-norm/RNE candidate failed original C; no class infeasibility, fallback, target adjustment or second solve.";
      return state;
    }
    state.stage="base_original_joint96_readout";
    checkJointTaskReadout(p,records,originalHead,checkpoint,state.readout);
    state.candidate={schema:"hepta.fit64.shared-prefix-full-task-integer-candidate.v1",
      Q24:Number(Q),width:384,weights_q24:p.slice(),bias_q24:0,
      weights_f64_le:jointTaskMaster(p),bias_f64_le:"0000000000000000",
      shared_between_left_and_right:true,query_and_key_q24:"all384 zero",
      value_and_local_q24:"same weights_q24",
      original_task_decision:"score_q24>0 is open; otherwise closed",
      response_scale_ticks:M,full_target_ticks:32,prefix_target_ticks:"32*(ones-zeros)/mass",
      provenance,logical_service:{task_reader_reservation:1,duration:1,
        nominal_head_cost:["1","1024"],unchanged_original384_reader_arithmetic:true},
      verification:{original_inner_C:true,cached_original_JS_head_calls:96,
        error_mass_by_level_then_side:state.readout.error_mass_by_level_then_side,
        actual_new_typed_exports:null,actual_Python_or_native_reader:null,
        actual_rebuilt_graph_NDU:null,no_generalization_or_production_claim:true}};
    state.records=records;
    state.complete=true;state.constructed=true;state.stage="completed";
    state.conclusion="One shared384 joint-prefix/full parameter candidate; later original typed export/reader/graph remain actual prerequisites.";
    return state;
  }catch(error){
    state.failure={stage:state.stage,type:String(error.name),message:String(error.message).slice(0,2000)};
    state.conclusion="Single attempt stopped with its counters and returned rows; no retry or fallback.";
    return state;
  }
}

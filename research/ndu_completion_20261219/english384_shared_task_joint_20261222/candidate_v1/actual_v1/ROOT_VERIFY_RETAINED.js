"use strict";

/* Independent retained-value verification. Never calls the fitted constructor or head. */
function verifyJoint96Retained(actual, originalText, members, helpers) {
  const Q=16777216n, INNER=2097120n, checks=[], work={right_inverse_multiplies:0,exact_interpolation_multiplies:0,retained_score_multiplies:0,coefficient_RNE:0,score_RNE:0};
  const check=(name,ok)=>{checks.push({name,passed:!!ok});if(!ok)throw Error(name);};
  const abs=x=>x<0n?-x:x;
  const rne=(n,d)=>{const negative=n<0n,a=abs(n);let z=a/d,r=a%d;if(2n*r>d||(2n*r===d&&(z&1n)))z++;return negative?-z:z;};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const norm=p=>p.reduce((s,v)=>{const z=BigInt(v),a=abs(z);s.square+=z*z;s.l1+=a;if(a>s.max)s.max=a;return s;},{square:0n,l1:0n,max:0n});
  const master=p=>p.map(v=>{const b=new ArrayBuffer(8);new DataView(b).setFloat64(0,v/Number(Q),true);return Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,"0")).join("");});
  try {
    check("original_result_pin",helpers.utf8(originalText).length===410224&&helpers.sha256(originalText)==="e7ca1d3bf2a6c22d79aa3cf74048be3044302e4c5a77a8ccf79b26aad6bb87db");
    check("one_complete_registered_fit",actual.complete===true&&actual.status==="constructed_not_exported_or_adopted"&&actual.actual_fit_attempts===1&&actual.actual_integer_head_attempts===192&&actual.actual_integer_head_returns===192);
    check("no_downstream_claim",actual.host_calls===0&&actual.model_calls===0&&actual.encoder_calls===0&&actual.typed_exports===0&&actual.new_graphs===0&&actual.flow_calls===0);
    const rank=helpers.losslessJSON(members["inputs/PUBLIC_PACKET_RANK.json"]),capsule=helpers.losslessJSON(members["inputs/PUBLIC_TASK_SUPERVISION.json"]);
    const maps=[new Map(capsule.prefix_rows.map(r=>[JSON.stringify(r.words_q24),r])),new Map(capsule.rows.map(r=>[JSON.stringify(r.words_q24),r]))];
    const ids={left:[new Set(),new Set()],right:[new Set(),new Set()]};
    for(const c of rank.choice_bindings){const v=rank.packet_sets.controls[c.controls].values;ids.left[v[3]===Number(Q)?1:0].add(c.left);ids.right[v[4]===Number(Q)?1:0].add(c.right);}
    const terminal=new Map(capsule.terminal_rows.map(t=>[t.gid,t]));
    const records=[],seen=new Set();
    for(const level of [1,0])for(const side of ["left","right"])for(const id of [...ids[side][level]].sort((a,b)=>a-b)){
      const x=rank.packet_sets[side][id].values,key=JSON.stringify(x),r=maps[level].get(key);
      check("public_key:"+records.length,!!r&&!seen.has(key)&&x.length===384);seen.add(key);
      const mass=[0,0],ones=[0,0];
      for(const o of r.occurrences){const t=terminal.get(o.terminal_gid),n=BigInt(t.mass),fraction=t.conditional_risk[o.side].map(BigInt);
        check("exact_label_join:"+records.length+":"+o.terminal_gid,n*fraction[0]%fraction[1]===0n&&o.mass===t.mass);
        const errors=Number(n*fraction[0]/fraction[1]);mass[o.side]+=t.mass;ones[o.side]+=t.outputs[o.side]===0?errors:t.mass-errors;}
      const total=mass[0]+mass[1],one=ones[0]+ones[1],signed=2*one-total;
      check("input_counts:"+records.length,total===r.mass&&one===r.ones&&total>0&&signed!==0);
      check("registered_conditional_mean:"+records.length,level===1?abs(BigInt(signed))===BigInt(total):(total===4&&Math.abs(signed)===2));
      records.push({x,level,mass,ones,target:32*signed/total,sign:signed>0?1n:-1n,S:x.reduce((s,v)=>s+abs(BigInt(v)),0n)});
    }
    check("complete_96_keys",records.length===96&&seen.size===96);
    const base=actual.base,scaled=actual.scaled,gram=base.gram,exact=gram.exact_right_inverse;
    const p=base.candidate.weights_q24,det=BigInt(exact.denominator),v=exact.solution_numerators.map(BigInt);
    check("rank_record",exact.gram_dimension===96&&exact.positive_pivot_count===96&&exact.exact_residual_rows===96&&base.gram_attempt.positive_pivots.length===96&&base.gram_attempt.positive_pivots.every(s=>BigInt(s)>0n)&&BigInt(exact.last_pivot)===det&&det>0n);
    check("first_Gram_diagonal",BigInt(exact.first_pivot)===records[0].x.reduce((s,x)=>s+BigInt(x)*BigInt(x),0n));
    const wn=[];
    for(let j=0;j<384;j++){let z=0n;for(let i=0;i<96;i++){z+=BigInt(records[i].x[j])*v[i];work.right_inverse_multiplies++;}wn.push(z);work.coefficient_RNE++;check("coefficient:"+j,rne(Q*z,det)===BigInt(p[j])&&2n*abs(BigInt(p[j])*det-Q*z)<=det);}
    for(let i=0;i<96;i++){let z=0n;for(let j=0;j<384;j++){z+=BigInt(records[i].x[j])*wn[j];work.exact_interpolation_multiplies++;}check("exact_joint_interpolation:"+i,z===BigInt(records[i].target)*det&&gram.response_ticks[i]===records[i].target);}
    const normNumerator=records.reduce((s,r,i)=>s+BigInt(r.target)*v[i],0n);
    check("minimum_norm_pair",same(exact.minimum_weight_l2_squared,[normNumerator.toString(),det.toString()]));
    const bn=norm(p);
    check("base_original_C",bn.square<=INNER*INNER&&bn.max<=Q/8n&&bn.l1<=3n*Q&&bn.square>0n);
    check("base_norm_values",bn.square.toString()===base.parameter_admission.square_q48&&bn.l1.toString()===base.parameter_admission.l1_q24&&bn.max.toString()===base.parameter_admission.max_abs_q24);
    let maximum=null;
    for(let e=0;e<22;e++){const k=1n<<BigInt(e),r=scaled.candidates[e],conditions={inner_C:bn.square*k*k<=INNER*INNER,master_coordinate:bn.max*k<=Q/8n,typed_coordinate:bn.max*k<=Q,typed_L1:bn.l1*k<=3n*Q},pass=Object.values(conditions).every(Boolean);
      check("fixed_geometry:"+e,r.exponent===e&&r.K===k.toString()&&r.square_q48===(bn.square*k*k).toString()&&r.l1_q24===(bn.l1*k).toString()&&r.max_abs_q24===(bn.max*k).toString()&&same(r.checks,conditions)&&r.pass===pass);
      if(pass)maximum=k;}
    check("actual_maximum_K",maximum===512n&&scaled.geometry.selected_K===512&&scaled.tested_geometry_count===22&&scaled.candidates[0].pass&&!scaled.candidates[21].pass);
    check("same_scaled_parameter_direction",same(scaled.candidate.weights_q24,p.map(x=>512*x)));
    for(const [name,state,K] of [["base",base,1n],["selected",scaled,512n]]){
      const weights=state.candidate.weights_q24,n=norm(weights),readout=state.readout,min=[null,null],minDot=[null,null],maxFeature=[0n,0n],errors=[[0,0],[0,0]];
      check(name+":exact_F64_master",same(master(weights),state.candidate.weights_f64_le)&&state.candidate.bias_f64_le==="0000000000000000"&&state.candidate.bias_q24===0);
      check(name+":row_count",readout.rows.length===96);
      for(let i=0;i<96;i++){const r=records[i],saved=readout.rows[i];let dot=0n;
        for(let j=0;j<384;j++){const x=BigInt(r.x[j]);dot+=BigInt(weights[j])*x;work.retained_score_multiplies++;if(abs(x)>maxFeature[r.level])maxFeature[r.level]=abs(x);}
        const score=rne(dot,Q),bit=score>0n?1:0,margin=r.sign*score,sdot=r.sign*dot;work.score_RNE++;
        check(name+":score_and_public_label:"+i,saved.index===i&&saved.level===r.level&&saved.score_q24===score.toString()&&saved.prediction===bit&&saved.majority_bit===(r.sign>0n?1:0)&&same(saved.mass_by_side,r.mass)&&same(saved.ones_by_side,r.ones)&&saved.verification==="passed"&&margin>0n);
        check(name+":projection_and_error:"+i,saved.independent_dot_numerator===dot.toString()&&saved.signed_majority_margin_ticks===margin.toString()&&2n*Q*abs(score-K*BigInt(r.target))<=K*r.S+Q);
        if(min[r.level]===null||margin<min[r.level])min[r.level]=margin;
        if(minDot[r.level]===null||sdot<minDot[r.level])minDot[r.level]=sdot;
        for(let side=0;side<2;side++)errors[r.level][side]+=bit===0?r.ones[side]:r.mass[side]-r.ones[side];
      }
      check(name+":same_Bayes_floor",same(errors,[[16,16],[0,0]])&&same(errors,readout.error_mass_by_level_then_side)&&same(min.map(String),readout.minimum_signed_margin_by_level));
      check(name+":original_work",readout.work.head_attempts===96&&readout.work.head_returns===96&&readout.work.projection_multiplies===147456&&readout.work.rne_calls===576&&readout.work.attention_pairs===96&&(readout.work.projection_clips||0)===0&&(readout.work.head_output_clips||0)===0);
      for(const level of [0,1]){const r=readout.perturbation_by_level[level],common=(Q*(min[level]-1n)-1n)/n.l1,exactRadius=(2n*minDot[level]-Q-1n)/(2n*n.l1);
        check(name+":radii:"+level,r.coefficient_L1_q24===n.l1.toString()&&r.common_saved_score_bound_max_radius===common.toString()&&r.exact_max_uniform_integer_radius===exactRadius.toString());
        for(const D of [0,1,256]){const v=r.common_bounds.find(x=>x.coordinate_delta_ticks===D),lower=Q*(min[level]-1n)-n.l1*BigInt(D);
          check(name+":box:"+level+":"+D,same(v.guaranteed_signed_score_lower_ticks,[lower.toString(),Q.toString()])&&v.strictly_positive===(lower>0n)&&v.all_signs_stay_in_original_feature_box===(maxFeature[level]+BigInt(D)<=Q));}
      }
      const raw=JSON.stringify(state.candidate,null,2)+"\n",pin=name==="base"?actual.base_candidate_pin:actual.selected_candidate_pin;
      check(name+":candidate_pin",helpers.utf8(raw).length===pin.bytes&&helpers.sha256(raw)===pin.sha256);
    }
    check("retained_counter_totals",work.right_inverse_multiplies===36864&&work.exact_interpolation_multiplies===36864&&work.retained_score_multiplies===73728&&work.coefficient_RNE===384&&work.score_RNE===192);
    return {schema:"hepta.joint96-root-retained-verification.v1",complete:true,passed:true,checks,work,new_fit_calls:0,new_original_head_calls:0,new_model_calls:0,new_H_calls:0};
  }catch(error){return {schema:"hepta.joint96-root-retained-verification.v1",complete:false,passed:false,reason:String(error.message||error),checks,work,new_fit_calls:0,new_original_head_calls:0,new_model_calls:0,new_H_calls:0};}
}

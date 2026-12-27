"use strict";

/*
 * One geometry-only power-of-two successor of the preserved M16 integer head.
 * No Gram re-solve, target search or optimizer iteration.
 * Executes a separately counted second original64-key integer readout.
 */
function scaleSharedFullTaskHead(base, records, originalHead, basePin, scaleSourcePin) {
  const Q=16777216n, INNER=2097120n;
  const result={
    schema:"hepta.fit64.shared-full-task-geometric-successor.v1",
    complete:false,stage:"geometry",failure:null,base_candidate:basePin,implementation:scaleSourcePin,
    Gram_solves:0,optimizer_updates:0,scale_selection_uses_labels:false,
    original_integer_readout_passes:0,typed_exports:0,host_calls:0
  };
  const abs=x=>x<0n?-x:x;
  function need(ok,m){if(!ok)throw Error(m);}
  try {
    need(base.Q24===Number(Q)&&base.width===384&&base.bias_q24===0,
         "preserved original-class bias0 base");
    need(base.weights_q24.length===384&&
         base.weights_q24.every(v=>Number.isInteger(v)&&Math.abs(v)<=Number(Q)),
         "all384 integer base coefficients");
    let square=0n,l1=0n,maximum=0n;
    for(const code of base.weights_q24){
      const p=BigInt(code);square+=p*p;l1+=abs(p);maximum=abs(p)>maximum?abs(p):maximum;
    }
    need(square>0n,"nonzero base head");
    function bounds(k){
      return {
        inner_C:square*k*k<=INNER*INNER,
        master_coordinate:maximum*k<=Q/8n,
        typed_coordinate:maximum*k<=Q,
        typed_L1:l1*k<=3n*Q
      };
    }
    const all=b=>Object.values(b).every(Boolean);
    need(all(bounds(1n)),"base still satisfies all original bounds");
    let K=1n,geometry_steps=0;
    while(all(bounds(2n*K))){
      K*=2n;geometry_steps++;
      need(geometry_steps<=24,"finite power-of-two geometry cap");
    }
    const chosen=bounds(K),next=bounds(2n*K);
    const p=base.weights_q24.map(v=>Number(BigInt(v)*K));
    need(p.every(Number.isSafeInteger),"exact scaled integer words");
    result.geometry={
      base_l2_squared_q48:square.toString(),base_l1_q24:l1.toString(),
      base_max_abs_q24:maximum.toString(),selected_K:Number(K),
      selected_l2_squared_q48:(square*K*K).toString(),
      selected_l1_q24:(l1*K).toString(),selected_max_abs_q24:(maximum*K).toString(),
      inner_C_bound_squared_q48:(INNER*INNER).toString(),
      selected_checks:chosen,next_K:Number(2n*K),next_checks:next,
      next_l2_squared_q48:(4n*square*K*K).toString(),
      next_l1_q24:(2n*l1*K).toString(),
      geometry_doublings:geometry_steps,
      maximum_power_of_two_under_original_constraints:true
    };
    need(K===1024n,"fixed geometry-derived successor");
    need(Array.isArray(records)&&records.length===64,"same64 admitted full records");
    result.stage="second_original_integer_readout";
    result.original_integer_readout_passes=1;
    const work={},proofWork={independent_dot_multiplies:0,independent_rne:0};
    const readout=[],risk=[0,0];
    let minimumScore=null,minimumSignedNumerator=null,maximumFeature=0n;
    function independentRne(n,d){
      const negative=n<0n,a=abs(n);let q=a/d,r=a%d;
      if(2n*r>d||(2n*r===d&&(q&1n)))q++;
      proofWork.independent_rne++;
      return negative?-q:q;
    }
    for(let i=0;i<records.length;i++){
      const r=records[i],x=r.feature_q24,n=r.mass_by_side,ones=r.label_ones_by_side;
      need(x.length===384&&x.every(v=>Number.isInteger(v)&&Math.abs(v)<=Number(Q)),
           "original full input domain");
      const mass=n[0]+n[1],one=ones[0]+ones[1];
      need(mass>0&&(one===0||one===mass),"same pure offline label cell");
      const label=one===mass?1:0,sign=label?1n:-1n;
      const score=originalHead.head(p,x,work),predicted=score>0n?1:0;
      let dot=0n;
      for(let j=0;j<384;j++){
        const xi=BigInt(x[j]);dot+=BigInt(p[j])*xi;proofWork.independent_dot_multiplies++;
        maximumFeature=abs(xi)>maximumFeature?abs(xi):maximumFeature;
      }
      need(score===independentRne(dot,Q),"original head equals independent exact signed RNE");
      const signed=sign*score,signedNumerator=sign*dot;
      need(signed>0n&&predicted===label,"scaled successor retains exact sign");
      minimumScore=minimumScore===null||signed<minimumScore?signed:minimumScore;
      minimumSignedNumerator=minimumSignedNumerator===null||
        signedNumerator<minimumSignedNumerator?signedNumerator:minimumSignedNumerator;
      for(let side=0;side<2;side++)
        risk[side]+=predicted===0?ones[side]:n[side]-ones[side];
      readout.push({index:i,label,score_q24:score.toString(),
        independent_dot_numerator:dot.toString(),dot_denominator:Q.toString(),
        signed_score_margin_ticks:signed.toString(),prediction:predicted,
        population_mass_by_side:n.slice()});
    }
    need(work.head_attempts===64&&work.head_returns===64&&work.projection_multiplies===98304&&
         work.attention_pairs===64&&(work.projection_clips||0)===0&&
         (work.head_output_clips||0)===0&&risk.every(x=>x===0),
         "second complete64 readout and original128-output risk");
    const scaledL1=l1*K;
    const maximumDelta=(2n*minimumSignedNumerator-Q-1n)/(2n*scaledL1);
    const perturbations=[0n,1n,256n,maximumDelta].map(delta=>({
      input_coordinate_perturbation_ticks:Number(delta),
      full_feature_domain_preserved_for_all_signed_perturbations:maximumFeature+delta<=Q,
      signed_score_margin_lower_ticks:[
        (2n*minimumSignedNumerator-2n*delta*scaledL1-Q).toString(),(2n*Q).toString()],
      strictly_positive:2n*minimumSignedNumerator-2n*delta*scaledL1-Q>0n
    }));
    need(perturbations.every(x=>x.strictly_positive),"explicit robust perturbation inequalities");
    result.readout={matching_cells:64,error_mass_by_side:risk,
      minimum_signed_score_margin_ticks:minimumScore.toString(),rows:readout,work,proof_work:proofWork};
    result.error_bounds={
      master_and_original_coefficient_quantizer_error:["0","1"],
      scaled_prior_coefficient_rounding_error_ticks:["1024","2"],
      warning:"Scaling rounded p amplifies its discrepancy from the ideal M16 Gram solution; do not replace this by a fresh half-tick bound.",
      ideal_scaled_response_ticks:16384,
      bound_from_ideal_Gram_and_public_L1_ticks:[
        (2n*Q*K*16n-K*267106971n-Q).toString(),(2n*Q).toString()],
      exact_minimum_signed_pre_RNE_ticks:[minimumSignedNumerator.toString(),Q.toString()],
      final_head_RNE_error_ticks:["1","2"],
      scaled_integer_coefficient_L1:scaledL1.toString(),
      maximum_uniform_integer_input_perturbation_for_strict_sign:Number(maximumDelta),
      perturbations,
      scope:"Analytic uniform coordinate perturbations of these original inputs inside the original Q24 box; no new data or noisy evaluation"
    };
    function f64word(code){
      const value=code/Number(Q);
      need(value*Number(Q)===code&&!Object.is(value,-0),"exact scaled p/Q master");
      const buffer=new ArrayBuffer(8),view=new DataView(buffer);view.setFloat64(0,value,true);
      return Array.from(new Uint8Array(buffer),v=>v.toString(16).padStart(2,"0")).join("");
    }
    result.candidate={
      ...base,schema:"hepta.fit64.shared-full-task-scaled-candidate.v1",
      weights_q24:p,weights_f64_le:p.map(f64word),
      response_scale_ticks:16384,
      scale_semantics:"Scale preserved rounded M16 integer p by K1024; no Gram recomputation",
      base_candidate:basePin,scale:Number(K),
      provenance:{...base.provenance,geometric_successor:true,scale_uses_original_C_only:true,scaling_implementation:scaleSourcePin},
      verification:{
        original_inner_C:true,cached_integer_full_key_matches:64,cached_integer_error_mass_by_side:[0,0],
        minimum_signed_score_margin_ticks:minimumScore.toString(),
        actual_new_typed_exports:null,actual_new_Python_or_native_H:null,
        rebuilt_full_graph_or_NDU:null,prefix_quality:null,no_population_or_production_claim:true
      }
    };
    result.complete=true;result.stage="completed";return result;
  }catch(error){
    result.failure={stage:result.stage,type:error.name,message:String(error.message).slice(0,2000)};
    result.complete=false;return result;
  }
}

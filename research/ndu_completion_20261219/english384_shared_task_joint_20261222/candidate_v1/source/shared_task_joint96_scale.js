"use strict";

/*
 * Adapted from the original K1024 geometry successor.
 * Registered K=2^0,...,2^21; only geometry selects K. No head/label/utility search.
 * 2^21 is an explicit rejecting witness for every nonzero admitted base.
 */
function scaleSharedPrefixFullTaskHead(baseState,originalHead,checkpoint,out) {
  const Q=16777216n,INNER=2097120n;
  const need=(ok,m)=>{if(!ok)throw Error(m);};
  Object.assign(out,{schema:"hepta.fit64.shared-prefix-full-task-geometric-successor.v1",
    complete:false,stage:"geometry",failure:null,Gram_solves:0,optimizer_updates:0,
    scale_selection_uses_labels:false,scale_selection_uses_scores_or_NDU:false,
    tested_geometry_count:0,original_integer_head_attempts:0,original_integer_head_returns:0,typed_exports:0,
    candidates:[],readout:{},actual_python_reader:null,actual_native_reader:null});
  try {
    need(baseState.complete===true&&baseState.constructed===true,"successful preserved M32 base");
    const base=baseState.candidate,norm=jointTaskNorm(base.weights_q24);
    need(base.width===384&&base.Q24===Number(Q)&&base.bias_q24===0&&
      base.response_scale_ticks===32,"original shared384 bias0 M32 contract");
    need(norm.square>0n&&Object.values(norm.checks).every(x=>x===true),"nonzero admitted base");
    let K=null;
    for(let exponent=0;exponent<=21;exponent++){
      checkpoint();
      const k=1n<<BigInt(exponent),checks={
        inner_C:norm.square*k*k<=INNER*INNER,
        master_coordinate:norm.maximum*k<=Q/8n,
        typed_coordinate:norm.maximum*k<=Q,
        typed_L1:norm.l1*k<=3n*Q};
      const pass=Object.values(checks).every(x=>x===true);
      out.candidates.push({exponent,K:k.toString(),
        square_q48:(norm.square*k*k).toString(),l1_q24:(norm.l1*k).toString(),
        max_abs_q24:(norm.maximum*k).toString(),checks,pass});
      out.tested_geometry_count++;
      if(pass)K=k;
    }
    need(K!==null&&K<=1048576n&&out.tested_geometry_count===22,"bounded maximum legal power");
    need(out.candidates[0].pass&&!out.candidates[21].pass,"positive base and finite upper witness");
    const chosen=out.candidates.find(r=>r.K===K.toString());
    const next=out.candidates.find(r=>r.K===(2n*K).toString());
    need(chosen&&chosen.pass&&next&&!next.pass,"largest feasible power and next rejection");
    const p=base.weights_q24.map(v=>Number(BigInt(v)*K));
    need(p.every(Number.isSafeInteger),"exact preserved-integer scaling");
    out.geometry={selected_K:Number(K),chosen,next,
      base_square_q48:norm.square.toString(),base_l1_q24:norm.l1.toString(),
      maximum_power_of_two_under_original_C:true,
      no_second_solve_or_target_adjustment:true};
    out.stage="selected_original_joint96_readout";
    // This second96 pass is pre-registered even if the geometry chooses K=1.
    checkJointTaskReadout(p,baseState.records,originalHead,checkpoint,out.readout,Number(K));
    out.original_integer_head_attempts=out.readout.work.head_attempts;
    out.original_integer_head_returns=out.readout.work.head_returns;
    need(out.readout.rows.every((r,i)=>r.prediction===baseState.readout.rows[i].prediction),
      "geometry scaling preserves all96 observed bits");
    out.same96_output_bits_as_base=true;
    out.base_minimum_signed_margin_by_level=baseState.readout.minimum_signed_margin_by_level;
    out.error_bounds={inherited_base_coefficient_RNE_ticks:[K.toString(),"2"],
      exact_dyadic_master_export_error:["0","1"],final_head_RNE_ticks:["1","2"],
      warning:"Scaling rounded base p multiplies the original coefficient-rounding discrepancy by K; it is not a fresh half-tick fit.",
      integer_box_stability_comparison:out.readout.perturbation_by_level,
      scale_alone_does_not_multiply_normalized_input_robustness:true};
    out.candidate={...base,schema:"hepta.fit64.shared-prefix-full-task-scaled-candidate.v1",
      weights_q24:p,weights_f64_le:jointTaskMaster(p),
      response_scale_ticks:32*Number(K),scale:Number(K),
      full_target_ticks:32*Number(K),
      prefix_target_ticks:"32*K*(ones-zeros)/mass",
      scale_semantics:"One geometry-only maximum registered power applied to preserved rounded M32 joint96 coefficients",
      verification:{...base.verification,cached_original_JS_head_calls:96,
        error_mass_by_level_then_side:out.readout.error_mass_by_level_then_side,
        minimum_signed_margin_by_level:out.readout.minimum_signed_margin_by_level,
        actual_new_typed_exports:null,actual_Python_or_native_reader:null,actual_rebuilt_graph_NDU:null}};
    out.complete=true;out.stage="completed";return out;
  }catch(error){
    out.failure={stage:out.stage,type:String(error.name),message:String(error.message).slice(0,2000)};
    if(out.readout.work){out.original_integer_head_attempts=out.readout.work.head_attempts||0;
      out.original_integer_head_returns=out.readout.work.head_returns||0;}
    return out;
  }
}

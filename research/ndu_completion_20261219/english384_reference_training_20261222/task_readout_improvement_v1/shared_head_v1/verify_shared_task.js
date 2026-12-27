function(e){
 const c=eval("("+load("rootCodec85")+")")(),canon=eval("("+load("root188_canonical")+")");
 const same=(a,b)=>canon(a)===canon(b),Q=16777216n,abs=x=>x<0n?-x:x,checks={},failures=[];
 const ck=(n,ok)=>{checks[n]=(checks[n]||0)+1;if(!ok)failures.push(n);};
 const rne=(n,d)=>{const s=n<0n?-1n:1n,a=abs(n);let q=a/d,r=a%d;if(2n*r>d||(2n*r===d&&(q&1n)))q++;return s*q;};
 const head=(p,x)=>rne(p.reduce((z,w,j)=>z+BigInt(w)*BigInt(x[j]),0n),Q);
 const f64=x=>{const b=new Uint8Array(8);new DataView(b.buffer).setFloat64(0,x,true);return [...b].map(x=>x.toString(16).padStart(2,"0")).join("");};
 const permutation=e.admission.full.source_row_permutation,records=permutation.map(i=>e.supervision.rows[i]),base=e.base,scaled=e.scaled,g=e.baseResult.gram,D=BigInt(g.exact_right_inverse.denominator),nu=g.exact_right_inverse.solution_numerators.map(BigInt);
 ck("explicit_constructor_permutation",permutation.length===64&&new Set(permutation).size===64&&permutation.every(i=>Number.isInteger(i)&&i>=0&&i<64));
 for(let i=0;i<records.length;i++){const r=records[i],ar=e.admission.full.records[i],pop=[0,0];for(const o of r.occurrences)pop[o.side]+=o.mass;ck("full_input_mass_label_permutation_join",same(ar.feature_q24,r.words_q24)&&same(ar.mass_by_side,pop)&&same(ar.label_ones_by_side,pop.map(n=>r.ones?n:0)));}
 ck("fixed_original_full_supervision",records.length===64&&e.supervision.total_output_mass===128&&records.every(r=>r.words_q24.length===384&&r.words_q24.every(x=>Number.isInteger(x)&&Math.abs(x)<=Number(Q))&&r.mass===r.zeros+r.ones&&!(r.zeros&&r.ones)));
 ck("retained_single_construction",e.baseResult.complete&&e.baseResult.constructed&&e.baseResult.supervised_parameter_constructions===1&&e.baseResult.optimizer_updates===0&&e.baseResult.host_calls===0&&e.baseResult.typed_exports===0&&D>0n&&nu.length===64);
 ck("retained_deterministic_scale",e.scaledResult.complete&&e.scaledResult.Gram_solves===0&&e.scaledResult.optimizer_updates===0&&e.scaledResult.scale_selection_uses_labels===false&&scaled.scale===1024);
 ck("frozen_result_candidates",same(e.baseResult.candidate,base)&&same(e.scaledResult.candidate,scaled)&&same(g.weights_q24,base.weights_q24));
 ck("shared_original_architecture",base.width===384&&scaled.width===384&&base.bias_q24===0&&scaled.bias_q24===0&&base.shared_between_left_and_right&&scaled.shared_between_left_and_right&&same(scaled.weights_q24,base.weights_q24.map(v=>v*1024)));
 const X=records.map(r=>r.words_q24.map(BigInt)),h=records.map(r=>r.ones?16n:-16n),V=Array(384).fill(0n);
 ck("public_packet_order_and_targets",same(g.packet_ids,Array.from({length:64},(_,i)=>i))&&same(g.response_ticks,h.map(Number)));
 for(let j=0;j<384;j++){for(let i=0;i<64;i++)V[j]+=X[i][j]*nu[i];ck("independent_right_inverse_rounding",BigInt(base.weights_q24[j])===rne(Q*V[j],D)&&2n*abs(BigInt(base.weights_q24[j])*D-Q*V[j])<=D);}
 let normNum=0n;for(let i=0;i<64;i++){const residual=X[i].reduce((z,x,j)=>z+x*V[j],0n);ck("independent_exact_feasible_row_space_solution",residual===h[i]*D);normNum+=h[i]*nu[i];}
 ck("minimum_norm_scalar",same(g.exact_right_inverse.minimum_weight_l2_squared,[String(normNum),String(D)])&&normNum>=0n);
 const outcomes={};let actualDots=0;
 for(const[name,candidate,result]of [["base",base,e.baseResult],["scaled",scaled,e.scaledResult]]){
  const p=candidate.weights_q24,sq=p.reduce((s,x)=>s+BigInt(x)**2n,0n),l1=p.reduce((s,x)=>s+BigInt(Math.abs(x)),0n),max=p.reduce((m,x)=>Math.max(m,Math.abs(x)),0);
  ck("original_inner_C",sq<=2097120n**2n&&l1<=3n*Q&&max<=Number(Q)&&candidate.bias_q24===0);
  ck("exact_dyadic_master",same(candidate.weights_f64_le,p.map(x=>f64(x/Number(Q))))&&candidate.bias_f64_le==="0000000000000000");
  let min=null,minDot=null;const errors=[0,0],mass=[0,0],rows=[];
  for(let i=0;i<64;i++){
   const rr=records[i],label=rr.ones?1:0,dot=p.reduce((z,x,j)=>z+BigInt(x)*X[i][j],0n),score=rne(dot,Q),signed=(label?1n:-1n)*score,signedDot=(label?1n:-1n)*dot,pred=Number(score>0n);
   actualDots+=384;min=min===null||signed<min?signed:min;minDot=minDot===null||signedDot<minDot?signedDot:minDot;
   const pop=[0,0];for(const occ of rr.occurrences){pop[occ.side]+=occ.mass;mass[occ.side]+=occ.mass;if(pred!==label)errors[occ.side]+=occ.mass;}
   const saved=result.readout.rows[i];ck("retained_original_integer_readout",saved.index===i&&BigInt(saved.score_q24)===score&&saved.prediction===pred&&BigInt(saved.signed_score_margin_ticks)===signed&&same(saved.population_mass_by_side,pop)&&(name==="base"?saved.expected_label:saved.label)===label);
   ck("all_full_inputs_correct_without_clip",signed>0n&&abs(score)<8n*Q);
   if(name==="scaled")ck("scaled_independent_dot_original",BigInt(saved.independent_dot_numerator)===dot&&BigInt(saved.dot_denominator)===Q);
   rows.push({index:i,label,score_q24:String(score),dot_q48:String(dot),output_mass_by_side:pop});
  }
  ck("whole128_output_mass",same(mass,[64,64])&&same(errors,[0,0])&&same(result.readout.error_mass_by_side,errors)&&result.readout.matching_cells===64&&BigInt(result.readout.minimum_signed_score_margin_ticks)===min);
  outcomes[name]={l2_squared_q48:String(sq),l1_q24:String(l1),max_abs_q24:max,minimum_signed_margin_q24:String(min),minimum_signed_dot_q48:String(minDot),error_mass_by_side:errors,output_mass_by_side:mass,rows};
 }
 const ps=scaled.weights_q24,S=ps.reduce((s,x)=>s+BigInt(x)**2n,0n),L=ps.reduce((s,x)=>s+BigInt(Math.abs(x)),0n),minDot=BigInt(outcomes.scaled.minimum_signed_dot_q48),lower256num=2n*(minDot-256n*L)-Q,den=2n*Q,maxDelta=(2n*minDot-Q-1n)/(2n*L);
 ck("exact_frozen_numeric_summary",outcomes.base.l2_squared_q48==="2433106"&&outcomes.base.minimum_signed_margin_q24==="16"&&S===2551296557056n&&L===25237504n&&outcomes.scaled.minimum_signed_margin_q24==="15994");
 ck("next_geometry_power_rejected",4n*S>2097120n**2n&&2n*L>3n*Q);
 ck("closed_input_perturbation_bound",lower256num===523725723648n&&maxDelta===10631n&&records.every(r=>r.words_q24.every(x=>BigInt(Math.abs(x))+maxDelta<=Q)));
 ck("scaled_coefficient_rounding_boundary",same(e.scaledResult.error_bounds.scaled_prior_coefficient_rounding_error_ticks,["1024","2"])&&same(e.scaledResult.error_bounds.master_and_original_coefficient_quantizer_error,["0","1"]));
 return{schema:"hepta.root.shared-task-construction-review.v1",accepted:failures.length===0,checks,check_count:Object.values(checks).reduce((x,y)=>x+y,0),failures,original_supervision:e.supervisionPin,one_preserved_supervised_Gram_construction:true,root_new_Gram_solves:0,root_right_inverse_multiplications:24576,root_residual_multiplications:24576,root_dot_multiplications:actualDots,outcomes,minimum_norm_proof:"The exact prequantized vector lies in the row space of X and satisfies Xp=Qh; any other feasible vector differs by a null-space vector orthogonal to it. Hence the exact vector is the unique minimum-norm feasible parameter vector.",perturbation_256_signed_margin_lower:[String(lower256num),String(den)],maximum_uniform_integer_input_perturbation_for_strict_sign:Number(maxDelta),typed_export_actual:false,host_reader_actual:false,new_graph_NDU_evaluated:false,scope:"One fixed FIT64 supervised full-packet construction; no refit, search, calibration/test rows, new encoder, or population generalization. Prefix and changed-output NDU require their own actual execution."};
}

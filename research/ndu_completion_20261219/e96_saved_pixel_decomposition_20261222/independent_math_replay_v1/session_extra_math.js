
function pixelExtraChecks(diagnostic, review) {
  const hex=s=>s[0]==="-"?-BigInt(s.slice(1)):BigInt(s),G=1n<<160n;
  const f=r=>({n:hex(r.numerator_hex),d:hex(r.denominator_hex)}),cmp=(a,b)=>a.n*b.d<a.d*b.n?-1:a.n*b.d>a.d*b.n?1:0,abs=x=>x<0n?-x:x;
  let strictWithout=0,totalViol=0,minX=null,maxX=null,maxAbsR=0n,allLinearNegative=0,allGapPositive=0;const lo=[],hi=[];
  for(const v of diagnostic.same_weight_vertices){const a=f(v.exact_actual_pixel),p=f(v.exact_reference_prediction),Qlo=hex(v.components.image_square.lo_numerator_hex),Xu=hex(v.components.image_linear_minus_reference.hi_numerator_hex),Xl=hex(v.components.image_linear_minus_reference.lo_numerator_hex),Rl=hex(v.components.score_residual.lo_numerator_hex),Ru=hex(v.components.score_residual.hi_numerator_hex);
    if(a.n>0n){totalViol++;if(a.n*G-Qlo*a.d<0n)strictWithout++;}
    if(hex(v.components.image_linear.hi_numerator_hex)<0n)allLinearNegative++;if(cmp(a,p)>0)allGapPositive++;
    minX=minX===null||Xl<minX?Xl:minX;maxX=maxX===null||Xu>maxX?Xu:maxX;maxAbsR=[maxAbsR,abs(Rl),abs(Ru)].reduce((a,b)=>a>b?a:b);
    lo.push(hex(v.components.actual_delta.lo_numerator_hex));hi.push(hex(v.components.actual_delta.hi_numerator_hex));
  }
  const maxL=lo.reduce((a,b)=>a>b?a:b),maxH=hi.reduce((a,b)=>a>b?a:b),eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),sup=diagnostic.actual_pixel_support;
  if(!(eq(lo.map((n,i)=>n===maxL?i:null).filter(x=>x!==null),sup.lower_attaining_indices)&&eq(hi.map((n,i)=>n===maxH?i:null).filter(x=>x!==null),sup.upper_attaining_indices)&&strictWithout===totalViol))throw new Error("strict_or_attaining_mismatch");
  const worst=review.worst_vertices[0],v=diagnostic.same_weight_vertices[worst.index],Ql=hex(v.components.image_square.lo_numerator_hex),Qh=hex(v.components.image_square.hi_numerator_hex),TIl=hex(v.components.TI_square.lo_numerator_hex),TIh=hex(v.components.TI_square.hi_numerator_hex),Ll=hex(v.components.image_linear.lo_numerator_hex),Lh=hex(v.components.image_linear.hi_numerator_hex);
  return {seed:diagnostic.seed,strict_negative_without_square_at_all_violations:strictWithout,total_violating_vertices:totalViol,all_vertex_linear_strict_negative:allLinearNegative,all_vertex_actual_reference_gap_positive:allGapPositive,X_interval_extrema_display:[Number(minX)/Number(G),Number(maxX)/Number(G)],global_absolute_R_upper_display:Number(maxAbsR)/Number(G),global_absolute_R_upper_grid_hex:"0x"+maxAbsR.toString(16),at_worst_TI_square_fraction_display_interval:[Number(TIl)/Number(Qh),Number(TIh)/Number(Ql)],at_worst_ideal_output_scaling_threshold_display_interval:[Number(-Lh)/Number(Qh),Number(-Ll)/Number(Ql)]};
}

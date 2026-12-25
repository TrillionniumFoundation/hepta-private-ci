
function reviewPixelRows(seed,k,diagnostic,rawRows,u) {
  const stats={parsed_exact_records:0,rational_operations:0,rational_comparisons:0,integer_comparisons:0,grid_records:0,maximum_fraction_bits:0,maximum_intermediate_bits:0};
  const need=(c,m)=>{if(!c)throw new Error(seed+":"+m);};
  const abs=n=>n<0n?-n:n;
  const bits=n=>abs(n).toString(2).length;
  const track=(...ns)=>{for(const n of ns){stats.maximum_intermediate_bits=Math.max(stats.maximum_intermediate_bits,bits(n));need(bits(n)<=16384,"review_integer_bit_cap");}};
  const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){let r=a%b;a=b;b=r;}return a;};
  const hex=s=>{need(typeof s==="string"&&/^-?0x[0-9a-f]+$/.test(s),"integer_hex");return s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);};
  const F=(n,d=1n)=>{need(d!==0n,"denominator_nonzero");if(d<0n){n=-n;d=-d;}track(n,d);const g=gcd(n,d);n/=g;d/=g;stats.maximum_fraction_bits=Math.max(stats.maximum_fraction_bits,bits(n),bits(d));return{n,d};};
  const read=r=>{stats.parsed_exact_records++;need(r&&Object.keys(r).sort().join(",")==="denominator_hex,numerator_hex","rational_schema");let n=hex(r.numerator_hex),d=hex(r.denominator_hex);need(d>0n&&gcd(n,d)===1n,"canonical_positive_denominator");return F(n,d);};
  const add=(a,b)=>{stats.rational_operations++;const g=gcd(a.d,b.d),x=a.d/g,y=b.d/g;const n=a.n*y+b.n*x,d=x*b.d;track(a.n*y,b.n*x,n,d);return F(n,d);};
  const neg=a=>({n:-a.n,d:a.d});
  const sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>{stats.rational_operations++;const g=gcd(a.n,b.d),h=gcd(b.n,a.d);return F((a.n/g)*(b.n/h),(a.d/h)*(b.d/g));};
  const cmp=(a,b)=>{stats.rational_comparisons++;const l=a.n*b.d,r=b.n*a.d;track(l,r);return l<r?-1:l>r?1:0;};
  const eq=(a,b,m)=>need(cmp(a,b)===0,m);
  const icmp=(a,b,m)=>{stats.integer_comparisons++;need(a===b,m);};
  const floor=(n,d)=>{need(d>0n,"positive_floor_denominator");let q=n/d;if(n%d<0n)q--;return q;};
  const ceil=(n,d)=>-floor(-n,d);
  const G=1n<<160n,zero=F(0n),components=["image_linear","image_square","score_residual","reference_prediction","image_linear_minus_reference","actual_minus_reference","actual_delta","I_linear","I_square","TI_linear","TI_square"];
  const ir=r=>{stats.grid_records++;need(r&&r.denominator_power===160,"grid_160");const a=hex(r.lo_numerator_hex),b=hex(r.hi_numerator_hex);need(a<=b,"ordered_interval");return[a,b];};
  const packed=a=>({numerator_hex:(a.n<0n?"-0x"+(-a.n).toString(16):"0x"+a.n.toString(16)),denominator_hex:"0x"+a.d.toString(16)});
  const approx=a=>Number(a.n)/Number(a.d);
  const intervalPack=a=>({lo:packed(F(a[0],G)),hi:packed(F(a[1],G)),display_lo:approx(F(a[0],G)),display_hi:approx(F(a[1],G))});
  const lines=rawRows.split("\n");need(lines.pop()===""&&lines.length===512,"complete_jsonl_512");
  const rows=[],sums=Object.fromEntries(components.map(n=>[n,[0n,0n]])),exactNames=["before","after","actual_delta","reference_prediction"];
  const exactSums=Object.fromEntries(exactNames.map(n=>[n,zero]));
  need(diagnostic.seed===seed&&diagnostic.k===k&&diagnostic.rows===512&&diagnostic.eta===5&&u.eq(diagnostic.epsilon,[1,512]),"diagnostic_domain");
  need(diagnostic.ids.length===512&&new Set(diagnostic.ids).size===512&&diagnostic.same_weight_vertices.length===512,"complete_ID_vertex_inventory");
  for(let i=0;i<512;i++){
    const q=u.losslessJSON(u.utf8(lines[i])).value;need(q.input_index===i&&q.identifier===diagnostic.ids[i],"row_identity");
    need(q.AD_error===null&&q.parameter_curvature===null&&q.unknown_bridge_constants_not_zero===true,"unidentified_bridge_preserved");
    need(q.evidence.cancellation_residual_zero===true&&q.evidence.full_320_saved_laws_reconstructed===true&&q.evidence.reference_gap_identity_zero===true&&q.evidence.image_square_nonnegative===true&&q.evidence.parameter_curvature_or_AD_error_identified===false,"saved_row_evidence");
    const x=Object.fromEntries(Object.entries(q.exact).map(([n,r])=>[n,read(r)]));
    need(Object.keys(x).length===13,"thirteen_components");
    eq(sub(x.after,x.before),x.actual_delta,"row_actual_difference");
    eq(add(x.I_linear,x.TI_linear),x.image_linear,"row_linear_groups");
    eq(add(x.I_square,x.TI_square),x.image_square,"row_square_groups");
    eq(sub(sub(x.actual_delta,x.image_linear),x.image_square),x.score_residual,"row_score_residual");
    eq(sub(x.image_linear,x.reference_prediction),x.image_linear_minus_reference,"row_linear_reference");
    eq(sub(x.actual_delta,x.reference_prediction),x.actual_minus_reference,"row_actual_reference");
    eq(add(add(x.image_linear_minus_reference,x.image_square),x.score_residual),x.actual_minus_reference,"row_decomposition");
    need(cmp(x.image_square,zero)>=0&&cmp(x.I_square,zero)>=0&&cmp(x.TI_square,zero)>=0,"nonnegative_exact_squares");
    need(cmp(x.before,zero)>=0&&cmp(x.after,zero)>=0&&cmp(x.before,F(1n))<=0&&cmp(x.after,F(1n))<=0,"saved_mean_pixel_range");
    const intervals={};for(const n of components){const p=ir(q.outward_160[n]);icmp(p[0],floor(x[n].n*G,x[n].d),"row_floor:"+n);icmp(p[1],ceil(x[n].n*G,x[n].d),"row_ceil:"+n);sums[n][0]+=p[0];sums[n][1]+=p[1];intervals[n]=p;}
    for(const n of exactNames)exactSums[n]=add(exactSums[n],x[n]);
    rows.push({exact:x,intervals});
  }
  const means={};for(const n of exactNames){means[n]=mul(exactSums[n],F(1n,512n));eq(means[n],read(diagnostic.exact_dyadic_means[n]),"exact_mean:"+n);}
  for(const n of components){const p=ir(diagnostic.mean_components[n]);icmp(p[0],floor(sums[n][0],512n),"mean_floor:"+n);icmp(p[1],ceil(sums[n][1],512n),"mean_ceil:"+n);}
  const counters={pixel_violating_vertices:0,nonpositive_reference_vertices:0,strict_negative_reference_upper:0,positive_pixel_rows:0,negative_X_vertices:0,violations_with_negative_L:0,violations_with_negative_X:0,violations_with_Q_necessary:0,violations_still_positive_without_Q:0,violations_larger_than_abs_R:0};
  counters.positive_pixel_rows=rows.filter(r=>cmp(r.exact.actual_delta,zero)>0).length;
  const vertexRecords=[],deltas=[],predictions=[];let maxLo=null,maxHi=null,maxDelta=null;
  for(let i=0;i<512;i++){
    const v=diagnostic.same_weight_vertices[i];need(v.input_index===i&&v.identifier===diagnostic.ids[i]&&v.original_word_bound_contains_exact_dot===true,"vertex_identity");
    const ps={};for(const n of components){const p=ir(v.components[n]);icmp(p[0],floor(511n*sums[n][0]+512n*rows[i].intervals[n][0],512n*512n),"vertex_floor:"+n);icmp(p[1],ceil(511n*sums[n][1]+512n*rows[i].intervals[n][1],512n*512n),"vertex_ceil:"+n);ps[n]=p;}
    const d=mul(add(mul(F(511n),means.actual_delta),rows[i].exact.actual_delta),F(1n,512n));
    const p=mul(add(mul(F(511n),means.reference_prediction),rows[i].exact.reference_prediction),F(1n,512n));
    eq(d,read(v.exact_actual_pixel),"exact_actual_vertex");eq(p,read(v.exact_reference_prediction),"exact_reference_vertex");
    const oldLo=read(v.original_word_pixel_bound.lo),oldHi=read(v.original_word_pixel_bound.hi);need(cmp(oldLo,p)<=0&&cmp(p,oldHi)<=0,"independent_original_word_bound");
    if(cmp(p,zero)<=0)counters.nonpositive_reference_vertices++;if(cmp(oldHi,zero)<0)counters.strict_negative_reference_upper++;
    const gap=sub(d,p),intervalSum=[ps.image_linear_minus_reference[0]+ps.image_square[0]+ps.score_residual[0],ps.image_linear_minus_reference[1]+ps.image_square[1]+ps.score_residual[1]];
    need(cmp(F(intervalSum[0],G),gap)<=0&&cmp(gap,F(intervalSum[1],G))<=0,"same_vertex_decomposition_contains_exact_gap");
    need(cmp(F(ps.actual_minus_reference[0],G),gap)<=0&&cmp(gap,F(ps.actual_minus_reference[1],G))<=0,"saved_gap_enclosure");
    const negativeL=ps.image_linear[1]<0n,negativeX=ps.image_linear_minus_reference[1]<0n;
    if(negativeX)counters.negative_X_vertices++;
    const withoutQ=[sub(d,F(ps.image_square[1],G)),sub(d,F(ps.image_square[0],G))];
    const Rabs=F(abs(ps.score_residual[0])>abs(ps.score_residual[1])?abs(ps.score_residual[0]):abs(ps.score_residual[1]),G);
    const violates=cmp(d,zero)>0;
    if(violates){counters.pixel_violating_vertices++;if(negativeL)counters.violations_with_negative_L++;if(negativeX)counters.violations_with_negative_X++;if(cmp(withoutQ[1],zero)<=0)counters.violations_with_Q_necessary++;if(cmp(withoutQ[0],zero)>0)counters.violations_still_positive_without_Q++;if(cmp(d,Rabs)>0)counters.violations_larger_than_abs_R++;}
    const rec={index:i,identifier:v.identifier,actual:packed(d),prediction:packed(p),gap:packed(gap),negative_L:negativeL,negative_X:negativeX,components:Object.fromEntries(["image_linear","image_square","score_residual","image_linear_minus_reference","I_linear","I_square","TI_linear","TI_square"].map(n=>[n,intervalPack(ps[n])])),without_Q:{lo:packed(withoutQ[0]),hi:packed(withoutQ[1]),display_lo:approx(withoutQ[0]),display_hi:approx(withoutQ[1])},actual_display:approx(d),prediction_display:approx(p),gap_display:approx(gap),violates,score_residual_cannot_explain_violation:violates&&cmp(d,Rabs)>0};
    vertexRecords.push(rec);deltas.push(d);predictions.push(p);
    if(maxDelta===null||cmp(d,maxDelta)>0)maxDelta=d;
    maxLo=maxLo===null||ps.actual_delta[0]>maxLo?ps.actual_delta[0]:maxLo;
    maxHi=maxHi===null||ps.actual_delta[1]>maxHi?ps.actual_delta[1]:maxHi;
  }
  const support=diagnostic.actual_pixel_support,attainers=deltas.map((d,i)=>cmp(d,maxDelta)===0?i:null).filter(i=>i!==null);
  eq(maxDelta,read(support.exact),"exact_maximum");need(u.eq(attainers,support.exact_attaining_indices),"exact_attainers");
  icmp(hex(support.lower_numerator_hex),maxLo,"support_lower");icmp(hex(support.upper_numerator_hex),maxHi,"support_upper");
  need(support.exact_nonincrease===(cmp(maxDelta,zero)<=0)&&support.classification===(maxHi<=0n?"proved_nonincrease":maxLo>0n?"proved_violation":"interval_unresolved"),"support_classification");
  need(diagnostic.AD_error===null&&diagnostic.parameter_curvature===null&&diagnostic.new_policy_acceptance===null&&diagnostic.all_four_actual_robust_gates_recomputed===false,"diagnostic_scope");
  return {seed,k,rows:512,all_exact_identities_and_grid_aggregation_verified:true,counters,stats,exact_mean:Object.fromEntries(Object.entries(means).map(([n,v])=>[n,packed(v)])),display_mean:Object.fromEntries(Object.entries(means).map(([n,v])=>[n,approx(v)])),worst_vertices:attainers.map(i=>vertexRecords[i]),violating_vertex_indices:vertexRecords.filter(v=>v.violates).map(v=>v.index),maximum_support:packed(maxDelta),display_maximum_support:approx(maxDelta)};
}

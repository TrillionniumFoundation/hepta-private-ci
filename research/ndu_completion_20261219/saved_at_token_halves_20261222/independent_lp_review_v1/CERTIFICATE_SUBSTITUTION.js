// Read-only audit substitutions for fixed saved certificates. No candidate function, basis enumeration, exp/log, or model call.
function auditSavedLPCertificate(input, catalog, solution, box, reward) {

const checks={total:0,by_kind:{}},work={rational:0,gcd:0,max_integer_bits:0};
function fail(k){throw Error(k);}
function check(b,k){checks.total++;checks.by_kind[k]=(checks.by_kind[k]||0)+1;if(!b)fail(k);}
function ib(n){const bits=(n<0n?-n:n).toString(2).length;if(bits>work.max_integer_bits)work.max_integer_bits=bits;if(bits>32768)fail("audit_integer_cap");return n;}
function R(n,d=1n){n=ib(BigInt(n));d=ib(BigInt(d));if(d<=0n)fail("positive_denominator");work.rational++;if(work.rational>100000)fail("audit_rational_cap");let a=n<0n?-n:n,b=d;while(b){work.gcd++;if(work.gcd>2000000)fail("audit_gcd_cap");[a,b]=[b,a%b];}return [n/a,d/a];}
const from=o=>R(o.n,o.d),hex=s=>s.startsWith("-")?-BigInt(s.slice(1)):BigInt(s);
const fromHex=o=>R(hex(o.numerator_hex),hex(o.denominator_hex));
const add=(a,b)=>R(ib(a[0]*b[1]+b[0]*a[1]),ib(a[1]*b[1]));
const sub=(a,b)=>R(ib(a[0]*b[1]-b[0]*a[1]),ib(a[1]*b[1]));
const mul=(a,b)=>R(ib(a[0]*b[0]),ib(a[1]*b[1]));
const div=(a,b)=>{if(b[0]<=0n)fail("positive_divisor");return R(ib(a[0]*b[1]),ib(a[1]*b[0]));};
const cmp=(a,b)=>{const n=ib(a[0]*b[1]-b[0]*a[1]);return n<0n?-1:n>0n?1:0;};
const eq=(a,b)=>cmp(a,b)===0;
const sum=xs=>xs.reduce(add,[0n,1n]);
const dot=(a,b)=>sum(a.map((v,i)=>mul(v,b[i])));
const json=r=>({n:String(r[0]),d:String(r[1])});
const display=r=>Number(r[0])/Number(r[1]);
const z=[0n,1n],one=[1n,1n];

const I=input, C=catalog, S=solution, B=box;
check(C.catalog.length===9&&C.new_law_tables.length===18,"catalog_shape");
const metrics=["moment","negative_quality","pixel","normalized_linear_mac","raw_linear_mac"],cols=[1,7,3,5],ids=[1059,205],D=1n<<208n,G=1n<<160n;
let coefficientLeafRows=0, groupedArguments=0;
for(let ctx=0;ctx<2;ctx++){
 const orig=reward.groups[2+ctx].result;
 check(orig.policy==="mean600"&&orig.identity===ids[ctx]&&orig.index===ctx,"fixed_original_context");
 const pden=hex(orig.pixel_denominator_hex),oldMass=orig.leaves.map(v=>hex(v.numerator_hex));
 check(hex(orig.mass_denominator_hex)===D&&oldMass.reduce((a,b)=>a+b,0n)===D,"original_mass_normalization");
 for(let j=0;j<4;j++){
  const col=cols[j],law=C.new_law_tables.find(v=>v.column===col&&v.index===ctx),cell=C.catalog[col].contexts[ctx],c=I.coefficientByContext[ctx].coefficients[j];
  check(law.source_original_law_sha256===orig.binding.law_sha256&&hex(law.mass_denominator_hex)===D,"source_law_binding");
  check(c.column===col&&I.coefficientByContext[ctx].identity===ids[ctx],"coefficient_identity");
  let p=0n,q=0n,mac=0n;const groups=new Map();
  for(let k=0;k<320;k++){
   coefficientLeafRows++;const r=orig.leaves[k],dn=hex(law.complete_leaf_mass_numerators_hex[k])-oldMass[k];
   check(r.leaf_index===k&&r.score_evaluated===true,"original_leaf_identity");
   p+=dn*hex(r.pixel_numerator_hex);q-=dn*hex(r.quality_numerator_hex);mac+=dn*BigInt(r.observed_linear_mac);
   const key=orig.argument_denominator_hex+"/"+r.argument_numerator_hex,lo=BigInt(r.exponential160.lo),hi=BigInt(r.exponential160.hi);
   let a=groups.get(key);if(!a){a={mass:0n,lo,hi};groups.set(key,a);}a.mass+=dn;if(lo>a.lo)a.lo=lo;if(hi<a.hi)a.hi=hi;check(a.lo<=a.hi,"shared_argument_intersection");
  }
  groupedArguments+=groups.size;let lower=0n,upper=0n;for(const g of groups.values()){lower+=g.mass*(g.mass>=0n?g.lo:g.hi);upper+=g.mass*(g.mass>=0n?g.hi:g.lo);}
  const independent={moment:[R(lower,D*G),R(upper,D*G)],negative_quality:[R(q,D*pden)],pixel:[R(p,D*pden)],normalized_linear_mac:[R(mac,D*18000n)],raw_linear_mac:[R(mac,D)]};
  for(const m of metrics){const lo=independent[m][0],hi=independent[m][1]||lo;check(eq(lo,from(c[m].lo))&&eq(hi,from(c[m].hi)),"coefficient_from_original_leaf");
   if(m==="moment")check(eq(lo,from(cell.correlated_delta_vs_mean.lo))&&eq(hi,from(cell.correlated_delta_vs_mean.hi)),"catalog_correlated_moment");}
 }
}
const mus=[[[513n,1024n],[511n,1024n]],[[511n,1024n],[513n,1024n]]];
for(const side of ["lower","upper"]){
 const P=I[side],end=side==="lower"?"lo":"hi";
 for(let m=0;m<5;m++)for(let v=0;v<2;v++){
  const row=P.rows[6+2*m+v];check(BigInt(row.scale)>0n&&row.b==="0","positive_row_scaling");
  for(let j=0;j<4;j++){const trueR=dot(mus[v],I.coefficientByContext.map(c=>from(c.coefficients[j][metrics[m]][end])));
   check(eq(trueR,R(row.a[j],row.scale)),"same_mu_row_exact");}
 }
 for(let j=0;j<4;j++)check(eq(dot([[1n,2n],[1n,2n]],I.coefficientByContext.map(c=>from(c.coefficients[j].moment[end]))),R(P.goal.a[j],P.goal.scale)),"uniform_objective_exact");
}
for(let k=0;k<16;k++){if(!I.upper.rows[k].name.startsWith("moment/"))check(JSON.stringify(I.upper.rows[k])===JSON.stringify(I.lower.rows[k]),"nonmoment_exact_same");
 for(let j=0;j<4;j++)check(cmp(R(I.lower.rows[k].a[j],I.lower.rows[k].scale),R(I.upper.rows[k].a[j],I.upper.rows[k].scale))<=0,"row_interval_order");}
check(I.lower.goal.scale===I.upper.goal.scale,"objective_common_scale");
for(let j=0;j<4;j++)check(BigInt(I.lower.goal.a[j])<=BigInt(I.upper.goal.a[j]),"objective_box_order");
const solutions=[];
for(let t=0;t<2;t++){
 const P=I[t===0?"lower":"upper"],s=S.solutions[t],x=s.point.map(from),d=P.goal.a.map(v=>R(v,P.goal.scale)),du=s.dual.lambdas.map(v=>from(v.value)),slacks=[];
 check(s.dual.lambdas.length===16&&s.slacks.length===16&&x.length===4,"certificate_shape");
 for(let r=0;r<16;r++){const row=P.rows[r],sr=sub(R(row.b),dot(row.a.map(v=>R(v)),x));slacks.push(sr);check(sr[0]>=0n,"primal_full_row");check(eq(sr,from(s.slacks[r].scaled_slack))&&eq(div(sr,R(row.scale)),from(s.slacks[r].original_units_slack)),"saved_slack_identity");check(du[r][0]>=0n,"nonnegative_dual");check(mul(du[r],sr)[0]===0n,"complementarity");check(eq(du[r],R(s.dual.raw.numerators[r],BigInt(s.dual.raw.denominator)*BigInt(s.dual.raw.objective_scale))),"dual_raw_identity");}
 for(let j=0;j<4;j++)check(add(d[j],dot(du,P.rows.map(r=>R(r.a[j]))))[0]===0n,"dual_stationarity");
 const primal=dot(d,x),dual=sum(P.rows.map((r,k)=>mul(R(-BigInt(r.b)),du[k])));
 check(eq(primal,dual)&&eq(primal,from(s.objective_delta))&&eq(dual,from(s.dual.value)),"zero_primal_dual_gap");
 check(eq(primal,from(t===0?S.bound.lo:S.bound.hi)),"bound_value_identity");
 solutions.push({side:P.side,active:slacks.map((r,k)=>r[0]===0n?k:null).filter(k=>k!==null),all_rows_pass:true,dual_strict_indices:du.map((r,k)=>r[0]>0n?k:null).filter(k=>k!==null)});
}
check(S.solutions[0].point.every((r,k)=>eq(from(r),from(S.solutions[1].point[k]))),"same_primal_point");
check(B.corners.length===16&&B.basis.join(",")==="3,4,5,11","fixed_objective_basis");
let min=null;
for(let mask=0;mask<16;mask++){
 const c=B.corners[mask],lambda=c.dual.map(from);check(c.mask===mask&&c.strict_positive===true&&lambda.length===4,"corner_identity");
 for(let j=0;j<4;j++){const expected=I[(mask>>j)&1?"upper":"lower"].goal.a[j];check(c.objective_integer_coefficients[j]===expected,"corner_box_coordinate");
 const residual=add(R(expected,I.upper.goal.scale),dot(lambda,B.basis.map(k=>R(I.upper.rows[k].a[j]))));check(residual[0]===0n,"corner_stationarity");}
 for(const l of lambda){check(l[0]>0n,"corner_strict_dual");if(min===null||cmp(l,min)<0)min=l;}
}
check(eq(min,from(B.minimum_scaled_row_dual)),"minimum_corner_dual");
const pixelRow=I.upper.rows[11],basisDet=BigInt(pixelRow.a[1])-BigInt(pixelRow.a[0]);
check(basisDet!==0n,"basis_rank_four_by_elimination");
return {scope:"independent substitution of saved certificates and fixed original leaf integers; no candidate function or basis search",passed:true,checks,work,coefficientLeafRows,groupedArguments,solutions,objective_corners:16,box_basis:B.basis,basis_determinant_nonzero:true,minimum_scaled_row_dual:json(min)};

}
function auditSavedMixtureLaw(input, catalog, solution, leaf, reward) {

const checks={total:0,by_kind:{}},work={rational:0,gcd:0,max_integer_bits:0};
function fail(k){throw Error(k);}
function check(b,k){checks.total++;checks.by_kind[k]=(checks.by_kind[k]||0)+1;if(!b)fail(k);}
function ib(n){const bits=(n<0n?-n:n).toString(2).length;if(bits>work.max_integer_bits)work.max_integer_bits=bits;if(bits>32768)fail("audit_integer_cap");return n;}
function R(n,d=1n){n=ib(BigInt(n));d=ib(BigInt(d));if(d<=0n)fail("positive_denominator");work.rational++;if(work.rational>100000)fail("audit_rational_cap");let a=n<0n?-n:n,b=d;while(b){work.gcd++;if(work.gcd>2000000)fail("audit_gcd_cap");[a,b]=[b,a%b];}return [n/a,d/a];}
const from=o=>R(o.n,o.d),hex=s=>s.startsWith("-")?-BigInt(s.slice(1)):BigInt(s);
const fromHex=o=>R(hex(o.numerator_hex),hex(o.denominator_hex));
const add=(a,b)=>R(ib(a[0]*b[1]+b[0]*a[1]),ib(a[1]*b[1]));
const sub=(a,b)=>R(ib(a[0]*b[1]-b[0]*a[1]),ib(a[1]*b[1]));
const mul=(a,b)=>R(ib(a[0]*b[0]),ib(a[1]*b[1]));
const div=(a,b)=>{if(b[0]<=0n)fail("positive_divisor");return R(ib(a[0]*b[1]),ib(a[1]*b[0]));};
const cmp=(a,b)=>{const n=ib(a[0]*b[1]-b[0]*a[1]);return n<0n?-1:n>0n?1:0;};
const eq=(a,b)=>cmp(a,b)===0;
const sum=xs=>xs.reduce(add,[0n,1n]);
const dot=(a,b)=>sum(a.map((v,i)=>mul(v,b[i])));
const json=r=>({n:String(r[0]),d:String(r[1])});
const display=r=>Number(r[0])/Number(r[1]);
const z=[0n,1n],one=[1n,1n];

const D=1n<<208n,G=1n<<160n,ids=[1059,205],F=leaf;
check(F.root_weights.length===9&&F.contexts.length===2&&F.vertices.length===2,"saved_output_shape");
const weights=F.root_weights.map(from),x=solution.solutions[1].point.map(from);
check(weights.every(r=>r[0]>=0n)&&eq(sum(weights),one),"root_weights_simplex");
const marginal=[[[0,1,2],[3,4,5],[6,7,8]],[[0,3,6],[1,4,7],[2,5,8]]].map(bs=>bs.map(b=>sum(b.map(k=>weights[k]))));
for(let b=0;b<2;b++)for(let k=0;k<3;k++)check(eq(marginal[b][k],from(F.marginals[b][k])),"root_marginal_identity");
check(eq(marginal[0][0],x[0])&&eq(marginal[0][2],x[1])&&eq(marginal[1][0],x[2])&&eq(marginal[1][2],x[3]),"LP_point_marginals");
check(weights.map((r,k)=>r[0]>0n?k:null).filter(k=>k!==null).join(",")==="0,6","two_nonzero_root_columns");
const raw=[];let mass_terms=0,leaves=0;
for(let ctx=0;ctx<2;ctx++){
 const saved=F.contexts[ctx],orig=reward.groups[2+ctx].result,den=hex(saved.mass_denominator_hex);
 check(saved.identity===ids[ctx]&&saved.index===ctx&&saved.source_law_sha256===orig.binding.law_sha256,"context_source_identity");
 check(den%D===0n,"fixed_mass_denominator");const rd=den/D,wn=weights.map(w=>{check(rd%w[1]===0n,"root_integer_denominator");return rd/w[1]*w[0];});
 const laws=Array.from({length:9},(_,c)=>catalog.new_law_tables.find(v=>v.column===c&&v.index===ctx));
 let total=0n,positive=0,p=0n,q=0n,mac=0n,ml=0n,mh=0n;const groups=new Map();
 for(let k=0;k<320;k++){
  leaves++;const o=orig.leaves[k];let n=0n;
  for(let c=0;c<9;c++){mass_terms++;n+=wn[c]*hex(laws[c].complete_leaf_mass_numerators_hex[k]);}
  check(n===hex(saved.complete_leaf_mass_numerators_hex[k])&&n>=0n,"complete_mixed_mass");
  total+=n;if(n>0n)positive++;
  const lo=BigInt(o.exponential160.lo),hi=BigInt(o.exponential160.hi);
  p+=n*hex(o.pixel_numerator_hex);q-=n*hex(o.quality_numerator_hex);mac+=n*BigInt(o.observed_linear_mac);ml+=n*lo;mh+=n*hi;
  const key=orig.argument_denominator_hex+"/"+o.argument_numerator_hex;let z=groups.get(key);
  if(!z){z={mass:0n,lo,hi};groups.set(key,z);}z.mass+=n-rd*hex(o.numerator_hex);if(lo>z.lo)z.lo=lo;if(hi<z.hi)z.hi=hi;check(z.lo<=z.hi,"mixed_exp_intersection");
 }
 check(total===den&&positive===saved.positive_leaves&&positive===270&&saved.normalization_exact===true,"mixed_normalization_support");
 const pden=hex(orig.pixel_denominator_hex),physical={negative_quality:R(q,den*pden),pixel:R(p,den*pden),raw_linear_mac:R(mac,den),normalized_linear_mac:R(mac,den*18000n)};
 const deltas={};for(const [k,r]of Object.entries(physical)){check(eq(r,from(saved.scores[k])),"mixed_physical_score");const d=sub(r,fromHex(orig.expectations[k]));deltas[k]=[d,d];check(eq(d,from(saved.delta[k].lo))&&eq(d,from(saved.delta[k].hi)),"mean_referenced_physical_delta");}
 let dl=0n,dh=0n;for(const a of groups.values()){dl+=a.mass*(a.mass>=0n?a.lo:a.hi);dh+=a.mass*(a.mass>=0n?a.hi:a.lo);}
 deltas.moment=[R(dl,den*G),R(dh,den*G)];const abs=[R(ml,den*G),R(mh,den*G)],base=[R(orig.reward_moment160.lo,G),R(orig.reward_moment160.hi,G)];
 for(const [k,rs]of Object.entries(deltas)){check(eq(rs[0],from(saved.delta[k].lo))&&eq(rs[1],from(saved.delta[k].hi)),"mixed_delta_output");const c=input.coefficientByContext[ctx].coefficients;check(cmp(dot(x,c.map(z=>from(z[k].lo))),rs[0])<=0&&cmp(rs[1],dot(x,c.map(z=>from(z[k].hi))))<=0,"mixed_delta_in_coefficient_box");}
 check(eq(abs[0],from(saved.absolute_root_moment.lo))&&eq(abs[1],from(saved.absolute_root_moment.hi)),"absolute_moment_identity");
 raw.push({deltas,abs,base});
}
const mus=[[[513n,1024n],[511n,1024n]],[[511n,1024n],[513n,1024n]]],sup={},ratios=[];
for(let v=0;v<2;v++){
 const a=F.vertices[v],mu=mus[v];check(a.identity===ids[v],"mu_vertex_identity");
 for(const k of Object.keys(raw[0].deltas)){
  const lo=dot(mu,raw.map(r=>r.deltas[k][0])),hi=dot(mu,raw.map(r=>r.deltas[k][1]));
  check(eq(lo,from(a.differences[k].lo))&&eq(hi,from(a.differences[k].hi)),"saved_mu_difference");
  check(hi[0]<=0n,"all_mean_gates");
  if(!sup[k])sup[k]=[lo,hi];else{if(cmp(lo,sup[k][0])>0)sup[k][0]=lo;if(cmp(hi,sup[k][1])>0)sup[k][1]=hi;}
 }
 const rl=div(dot(mu,raw.map(r=>r.abs[0])),dot(mu,raw.map(r=>r.base[1]))),rh=div(dot(mu,raw.map(r=>r.abs[1])),dot(mu,raw.map(r=>r.base[0])));
 check(eq(rl,from(a.ratio.lo))&&eq(rh,from(a.ratio.hi)),"same_mu_ratio");ratios.push([rl,rh]);
}
for(const [k,rs]of Object.entries(sup))check(eq(rs[0],from(F.supports[k].lo))&&eq(rs[1],from(F.supports[k].hi)),"support_maximum");
check(sup.moment[1][0]<0n&&sup.negative_quality[1][0]<0n&&sup.pixel[1][0]===0n&&sup.raw_linear_mac[1][0]<0n,"exact_support_signs");
for(let v=0;v<2;v++)check(v===1?from(F.vertices[v].differences.pixel.hi)[0]===0n:from(F.vertices[v].differences.pixel.hi)[0]<0n,"active_pixel_205");
const uniform=[[1n,2n],[1n,2n]],ur=[dot(uniform,raw.map(r=>r.abs[0])),dot(uniform,raw.map(r=>r.abs[1]))],ud=[dot(uniform,raw.map(r=>r.deltas.moment[0])),dot(uniform,raw.map(r=>r.deltas.moment[1]))];
check(eq(ur[0],from(F.uniform_root_moment.lo))&&eq(ur[1],from(F.uniform_root_moment.hi)),"uniform_root_moment");
check(eq(ud[0],from(F.uniform_delta.lo))&&eq(ud[1],from(F.uniform_delta.hi)),"uniform_delta");
check(cmp(from(solution.bound.lo),ud[0])<=0&&cmp(ud[1],from(solution.bound.hi))<=0,"uniform_delta_enclosure");
const rlo=cmp(ratios[0][0],ratios[1][0])>=0?ratios[0][0]:ratios[1][0],rhi=cmp(ratios[0][1],ratios[1][1])>=0?ratios[0][1]:ratios[1][1];
check(eq(rlo,from(F.worst_same_mu_ratio.lo))&&eq(rhi,from(F.worst_same_mu_ratio.hi)),"worst_ratio");
check(eq(div(sub(one,rhi),R(5n)),from(F.worst_same_mu_CE_gain.lo))&&eq(div(sub(one,rlo),mul(R(5n),rlo)),from(F.worst_same_mu_CE_gain.hi)),"zero_new_log_CE_enclosure");
const row=input.upper.rows[11],t=x[1],Q=1n<<52n,fl=t[0]*Q/t[1],ce=(t[0]*Q+t[1]-1n)/t[1];
const pixelAt=v=>dot(row.a.map(n=>R(n,row.scale)),[sub(one,v),v,one,z]);
check(BigInt(row.a[1])<BigInt(row.a[0]),"pixel_segment_slope_negative");
check(pixelAt(R(fl,Q))[0]>0n&&pixelAt(R(ce,Q))[0]<0n,"Q52_pixel_rounding_direction_only");
return {scope:"independent substitution of stored root weights, mass integers and exp bounds; no candidate execution or new exp/log",passed:true,checks,work,leaf_rows:leaves,weighted_mass_terms:mass_terms,positive_leaves:[270,270],root_nonzero_columns:[0,6],all_mean_gate_vertices:10,unique_active_pixel_identity:205,Q52_pixel_direction_only:{floor:String(fl),ceil:String(ce),floor_violates_this_row:true,ceil_satisfies_this_row:true,other_rounded_gates_evaluated:false},supports:Object.fromEntries(Object.entries(sup).map(([k,v])=>[k,{lo:json(v[0]),hi:json(v[1]),approx_hi:display(v[1])}])),uniform_delta:{lo:json(ud[0]),hi:json(ud[1])},selector_coin_cost:null,physical_execution_verified:false};

}

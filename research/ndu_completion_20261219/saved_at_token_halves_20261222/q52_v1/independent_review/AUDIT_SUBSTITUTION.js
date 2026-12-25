// Independent saved-certificate substitution. Frozen after the stated audit runs; no candidate functions are called.
function verifySavedQ52Point(input, solution, point) {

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

const Q=1n<<52n,p=point,I=input,s=solution;
check(p.validated===true&&p.grid===String(Q),"q52_schema_grid");
const t=from(s.solutions[1].point[1]),tq=from(p.t_q52),k=BigInt(p.continue_I_count),e=BigInt(p.Emit_count),err=sub(tq,t);
check(eq(t,from(p.t_exact))&&k>0n&&k<Q&&e+k===Q,"exact_parent_t_and_counts");
check((k-1n)*t[1]<Q*t[0]&&Q*t[0]<=k*t[1]&&eq(tq,R(k,Q)),"exact_ceil");
check(err[0]>=0n&&cmp(err,R(1n,Q))<0&&eq(err,from(p.rounding_error)),"rounding_error_bound");
const x=[R(e,Q),R(k,Q),one,z];
check(p.point.length===4&&p.point.every((v,i)=>eq(from(v),x[i])),"quantized_point");
check(p.upper_row_checks.length===16,"all_16_rows");
for(let r=0;r<16;r++){
 const row=I.upper.rows[r],lhs=dot(row.a.map(n=>R(n,row.scale)),x),slack=sub(R(row.b,row.scale),lhs);
 check(slack[0]>=0n,"quantized_conservative_primal");
 check(p.upper_row_checks[r].name===row.name&&eq(slack,from(p.upper_row_checks[r].slack)),"saved_slack");
}
const dl=I.lower.goal.a.map(v=>R(v,I.lower.goal.scale)),du=I.upper.goal.a.map(v=>R(v,I.upper.goal.scale));
check(eq(dot(dl,x),from(p.bound.lo))&&eq(dot(du,x),from(p.bound.hi)),"fixed_point_objective_bound");
const sl=sub(dl[1],du[0]),su=sub(du[1],dl[0]);check(sl[0]>0n&&cmp(sl,su)<=0,"positive_segment_slope");
check(eq(mul(err,sl),from(p.objective_loss_to_exact_optimum.lo))&&eq(mul(err,su),from(p.objective_loss_to_exact_optimum.hi)),"global_optimum_loss_interval");
check(eq(sub(from(p.bound.hi),from(s.bound.lo)),from(p.direct_global_value_gap_upper)),"global_value_gap_upper");
check(eq(from(p.exact_optimum_bound.lo),from(s.bound.lo))&&eq(from(p.exact_optimum_bound.hi),from(s.bound.hi)),"parent_optimum_bound");
return {passed:true,scope:"read-only exact substitution; quantizer not invoked",checks,work,counts:{Emit:String(e),continue_I:String(k),grid:String(Q)},loss:p.objective_loss_to_exact_optimum,global_gap_upper:p.direct_global_value_gap_upper};

}
function verifySavedQ52Leaves(input, candidate, leaf, catalog, reward) {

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
const weights=F.root_weights.map(from),x=candidate.point.map(from);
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
check(Object.values(sup).every(v=>v[1][0]<0n),"all_q52_supports_strict");
for(let v=0;v<2;v++)check(from(F.vertices[v].differences.pixel.hi)[0]<0n,"both_quantized_pixel_strict");
const uniform=[[1n,2n],[1n,2n]],ur=[dot(uniform,raw.map(r=>r.abs[0])),dot(uniform,raw.map(r=>r.abs[1]))],ud=[dot(uniform,raw.map(r=>r.deltas.moment[0])),dot(uniform,raw.map(r=>r.deltas.moment[1]))];
check(eq(ur[0],from(F.uniform_root_moment.lo))&&eq(ur[1],from(F.uniform_root_moment.hi)),"uniform_root_moment");
check(eq(ud[0],from(F.uniform_delta.lo))&&eq(ud[1],from(F.uniform_delta.hi)),"uniform_delta");
check(cmp(from(candidate.bound.lo),ud[0])<=0&&cmp(ud[1],from(candidate.bound.hi))<=0,"uniform_delta_enclosure");
const rlo=cmp(ratios[0][0],ratios[1][0])>=0?ratios[0][0]:ratios[1][0],rhi=cmp(ratios[0][1],ratios[1][1])>=0?ratios[0][1]:ratios[1][1];
check(eq(rlo,from(F.worst_same_mu_ratio.lo))&&eq(rhi,from(F.worst_same_mu_ratio.hi)),"worst_ratio");
check(eq(div(sub(one,rhi),R(5n)),from(F.worst_same_mu_CE_gain.lo))&&eq(div(sub(one,rlo),mul(R(5n),rlo)),from(F.worst_same_mu_CE_gain.hi)),"zero_new_log_CE_enclosure");

return {scope:"independent substitution of saved Q52 weights and original leaf integers; no candidate, exp/log, or model call",passed:true,checks,work,leaf_rows:leaves,weighted_mass_terms:mass_terms,positive_leaves:[270,270],root_nonzero_columns:[0,6],all_mean_gate_vertices:10,supports:Object.fromEntries(Object.entries(sup).map(([k,v])=>[k,{lo:json(v[0]),hi:json(v[1]),approx_hi:display(v[1])}])),uniform_delta:{lo:json(ud[0]),hi:json(ud[1])},selector_coin_cost:null,physical_execution_verified:false};
}
function verifySavedQ52Nodes(originalLaws, point, leaf, nodeResult) {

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

const Q=1n<<52n,D=1n<<208n,k=BigInt(point.continue_I_count),e=Q-k,report=nodeResult;
let nodes=0,replacements=0,leaves=0,multiplications=0;
check(report.passed===true&&report.contexts.length===2&&report.ticket_boundary_cases.length===40,"saved_node_shapes");
for(let ctx=0;ctx<2;ctx++){
 const old=originalLaws[ctx],saved=report.contexts[ctx],mixed=leaf.contexts[ctx],table=new Map(),changed=[];
 check(old.policy==="mean600"&&old.index===ctx&&old.identity===saved.identity&&old.identity===mixed.identity,"fixed_node_context");
 check(old.law.nodes.length===141&&old.law.leaves.length===320,"original_complete_tree_shape");
 for(const n of old.law.nodes){
  nodes++;const key=n.prefix.join(",");check(!table.has(key),"unique_original_prefix");
  const isAt=n.prefix.length===3&&n.prefix[1]===1;
  let ns=n.counts.map(BigInt);
  check(ns.every(v=>v>=0n)&&ns.reduce((a,b)=>a+b,0n)===Q,"original_node_normalized");
  if(isAt){
   replacements++;const [i,action,j]=n.prefix;
   check(n.name==="at/"+i+"/"+j&&n.actor==="at"&&Number.isInteger(i)&&0<=i&&i<10&&Number.isInteger(j)&&0<=j&&j<10&&action===1,"at_identity");
   ns=j<5?[e,0n,k]:[Q,0n,0n];changed.push({prefix:n.prefix,counts:ns.map(String)});
  }
  table.set(key,ns);
 }
 check(JSON.stringify(changed)===JSON.stringify(saved.replacement_at_nodes)&&changed.length===100&&saved.inherited_nodes===41,"all_100_replacements");
 check(hex(saved.mass_denominator_hex)===D&&hex(mixed.mass_denominator_hex)===D*Q,"node_root_denominators");
 let total=0n;
 for(let n=0;n<320;n++){
  leaves++;const path=old.law.leaves[n];check(path.leaf_index===n&&path.choices.length>=2&&path.choices.length<=4,"leaf_order_depth");
  let numerator=1n;for(let j=0;j<path.choices.length;j++){const cs=table.get(path.choices.slice(0,j).join(",")),c=path.choices[j];check(cs&&Number.isInteger(c)&&0<=c&&c<cs.length,"node_edge");numerator=ib(numerator*cs[c]);multiplications++;}
  numerator=ib(numerator<<BigInt(52*(4-path.choices.length)));const rootNum=hex(mixed.complete_leaf_mass_numerators_hex[n]);
  check(rootNum%Q===0n&&numerator===rootNum/Q&&numerator===hex(saved.complete_leaf_mass_numerators_hex[n]),"complete_node_leaf_equality");total=ib(total+numerator);
 }
 check(total===D,"node_normalization");
 check(saved.maximum_internal_tickets===4&&saved.root_control_coin_consumed===0&&saved.physical_sampling_executed===false,"runtime_scope_fields");
}
let boundary=0;
for(let j=0;j<10;j++)for(const u of [0n,e-1n,e,Q-1n]){
 const expected=j<5&&u>=e?2:0,row=report.ticket_boundary_cases[boundary++];
 check(row.j===j&&BigInt(row.ticket)===u&&row.selected===expected,"saved_40_boundaries");
}
check(report.work.nodes===nodes&&report.work.at_replacements===replacements&&report.work.leaf_checks===leaves&&report.work.ticket_boundary_checks===boundary,"saved_node_work");
return {passed:true,scope:"independent saved node/leaf arithmetic; candidate and Python tests not run",checks,work,nodes,at_replacements:replacements,leaf_checks:leaves,path_count_multiplications:multiplications,ticket_boundary_rows:boundary,maximum_path_tickets:4,extra_root_control_coin:0,physical_sampling_executed:false};

}

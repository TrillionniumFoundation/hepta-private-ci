(function runReweightRadiusCases(core,reference) {
"use strict";
const results=[], expected_names=[], report={schema:"hepta.root-reweight-radius.tests.v1",
  passed:false,first_error:null,tests:results,assertions:0,expected_rejections:0,
  candidate_data_used:false,model_calls:0,exp_calls:0,log_calls:0};
function eq(a,b,label) {
  if(report.assertions>=2048)throw new Error("case_assertion_cap");
  report.assertions++;
  if(JSON.stringify(a)!==JSON.stringify(b))throw new Error("assert:"+label);
}
const r=(n,d=1)=>[String(n),String(d)];
const NAMES=["moment","negative_quality","pixel","normalized_linear_mac","raw_linear_mac"];
const E={empty:true,supremum:null,attained:false};
const I=(n,d=1,attained=true)=>({empty:false,supremum:r(n,d),attained});
const exact=v=>v.map(x=>({lo:Array.isArray(x)?x:r(x),hi:Array.isArray(x)?x:r(x)}));
const box=(lo,hi)=>lo.map((v,i)=>({lo:r(v),hi:r(hi[i])}));
const probes=[r(0),r(1,512),r(1,3),r(1,2),r(1)];
const cases=[];
function add(name,fn) { expected_names.push(name);cases.push([name,fn]); }
function generic(name,rows,strict,margin,safe,possible=safe) {
  add(name,()=>{
    const a=core.gate(rows,strict,margin),b=reference.gate(rows,strict,margin);
    eq(a.certified,safe,name+":safe");eq(a.not_ruled_out,possible,name+":possible");
    eq(a.certified,b.certified,name+":vertex_safe");eq(a.not_ruled_out,b.not_ruled_out,name+":vertex_possible");
    for(const e of probes)eq(core.evaluate(rows,e,strict,margin),reference.evaluate(rows,e,strict,margin),name+":vertex_dot:"+e.join("/"));
    const p=reference.evaluate(rows,r(1,512),strict,margin);
    eq(a.primary.support_lower,p.support_lower,name+":primary_lo");
    eq(a.primary.support_upper,p.support_upper,name+":primary_hi");
    eq(a.primary.status,p.status,name+":primary_status");
  });
}
generic("radius01_uniform_already_failed",exact([-1,3]),false,r(0),E);
generic("radius02_closed_boundary_one_third",exact([-2,1]),false,r(0),I(1,3));
generic("radius03_strict_boundary_one_third",exact([-2,1]),true,r(0),I(1,3,false));
generic("radius04_only_uniform_epsilon_zero",exact([-1,1]),false,r(0),I(0));
generic("radius05_all_zero_strict_empty",exact([0,0]),true,r(0),E);
generic("radius06_constant_negative_full_radius",exact([-2,-2]),true,r(0),I(1));
generic("radius07_all_zero_nonstrict_full_radius",exact([0,0]),false,r(0),I(1));
generic("radius08_zero_maximum_strict_open_at_one",exact([-2,0]),true,r(0),I(1,1,false));
generic("radius09_interval_uniform_unresolved",box([-1,-1],[1,1]),false,r(0),E,I(1));
generic("radius10_interval_safe_possible_separated",box([-3,1],[-2,2]),false,r(0),I(0),I(1,2));
generic("radius11_positive_margin_one_sixth",exact([-2,1]),false,r(1,4),I(1,6));
add("radius12_hard_intersection_raw_units_and_two_candidates",()=>{
  const rows=[exact([-2,1]),exact([r(-2,3),r(1,3)]),exact([r(-3,4),r(1,4)]),
    exact([r(-7,9),r(1,9)]),exact([-14000,2000])];
  const g=rows.map(x=>core.gate(x));
  eq(core.intersect(g.slice(0,4).map(x=>x.certified)),I(1,3),"four_gate_intersection");
  eq(core.intersect(g.map(x=>x.certified)),I(1,3),"five_gate_intersection");
  eq(g[4].certified,I(3,4),"raw_independent_same_units_scale");
  const strict=core.gate(rows[0],true);
  eq(core.intersect([strict.certified,...g.slice(1).map(x=>x.certified)]),I(1,3,false),"strict_intersection_endpoint");
  const separate=core.gate(exact([-3,1]));
  eq(separate.certified,I(1,2),"second_candidate_independent");
  eq(g[0].certified,I(1,3),"first_candidate_not_reselected");
});
const hx=x=>x<0n?"-0x"+(-x).toString(16):"0x"+x.toString(16);
let synthetic=null;
function fixedSyntheticComparison(uniform=false) {
  const G=1n<<160n,n=512n,ids=Array.from({length:512},(_,i)=>4000512+i);
  const c={schema:"hepta.canonical-reward.saved-context-comparison.v1",
    profile:"hepta.canonical-reward.exact-dyadic-linear-mac-eta5.v1",n:512,
    context_ids:ids,epsilon:{numerator:1,denominator:512},constraint_order:NAMES.slice(),
    vertex_denominator_hex:hx(512n*n*G),vertices:[],supports:{},
    all_local_four_hard_upper_bounds_nonpositive:true};
  for(let i=0;i<512;i++){
    const sum=(uniform?-256n:-255n)*G;
    const v=511n*sum+n*(!uniform&&i===0?G/2n:-G/2n);
    const values=[v,v,v,v,18000n*v].map(hx);
    c.vertices.push({identity:ids[i],lower_numerators_hex:values.slice(),upper_numerators_hex:values.slice()});
  }
  for(let j=0;j<5;j++) {
    const v=(uniform?-131072n:-130049n)*G*(j===4?18000n:1n);
    const p={numerator_hex:hx(v),denominator_hex:hx(512n*n*G),reduction_required:false};
    c.supports[NAMES[j]]={lower:{...p},upper:{...p},status:"certified_nonpositive"};
  }
  return c;
}
function fixedEnvelope(keep,omit) {
  return {schema:"hepta.usps-next512.final-comparisons.v1",reference:"old_mean",
    primary:"omit_at",mechanistic_secondary:"keep_at",context_ids:keep.context_ids,
    epsilon:{numerator:1,denominator:512},
    comparisons:[["keep_at",keep],["omit_at",omit]].map(([arm,result])=>({
      arm,reference:"old_mean",result,
      work:{completed:true,context_pairs_returned:512,vertices_returned:512}}))};
}
add("radius13_canonical_512_vertex_inversion",()=>{
  synthetic=fixedSyntheticComparison();const before=JSON.stringify(synthetic);
  const result=core.canonical(synthetic,synthetic.context_ids);
  for(const name of NAMES)eq(result.metrics[name].certified,I(255,511),"recovered:"+name);
  eq(result.all_five.certified,I(255,511),"recovered_intersection");
  eq(result.all_five.not_ruled_out,I(255,511),"exact_recovered_possible");
  eq(result.strict_moment.certified,I(255,511,false),"recovered_strict");
  eq(result.metrics.moment.primary.support_upper,r(-130049,262144),"original_primary_numerator");
  const pair=core.twoCandidates(fixedEnvelope(synthetic,fixedSyntheticComparison(true)));
  eq(pair.primary,"omit_at","frozen_primary_label");
  eq(pair.candidates.keep_at.all_five.certified,I(255,511),"keep_radius_separate");
  eq(pair.candidates.omit_at.all_five.certified,I(1),"omit_radius_separate");
  eq(JSON.stringify(synthetic),before,"original_comparison_unchanged");
});
function rejected(fn,code) {
  try {fn();}catch(error) {
    eq(error.message,"radius:"+code,"specified_rejection");
    report.expected_rejections++;return;
  }
  throw new Error("missing_rejection:"+code);
}
add("radius14_reject_reversed_interval",()=>rejected(()=>core.gate(box([1],[0])),"reversed_interval"));
add("radius15_reject_negative_margin",()=>rejected(()=>core.gate(exact([-1,1]),false,r(-1)),"negative_margin"));
add("radius16_reject_identity_grid_or_arm_swap",()=>{
  const ids=synthetic.context_ids;
  const badId=JSON.parse(JSON.stringify(synthetic));badId.vertices[0].identity=ids[1];
  rejected(()=>core.canonical(badId,ids),"vertex_identity");
  const badGrid=JSON.parse(JSON.stringify(synthetic));
  const original=-130049n*(1n<<160n);
  badGrid.vertices[0].lower_numerators_hex[0]=hx(original+1n);
  rejected(()=>core.canonical(badGrid,ids),"grid_sum_integrality");
  const swapped=fixedEnvelope(synthetic,synthetic);swapped.comparisons.reverse();
  rejected(()=>core.twoCandidates(swapped),"original_arm_and_completion");
});
report.expected_names=expected_names;
for(const [name,fn] of cases) {
  try {fn();results.push({name,passed:true});}
  catch(error) {report.first_error={name,type:error.name,message:error.message};results.push({name,passed:false});break;}
}
report.core_work=core.work();report.reference_work=reference.work();
report.expected_test_count=16;report.expected_assertions=156;report.expected_rejection_count=5;
if(report.first_error===null&&(results.length!==16||report.assertions!==156||report.expected_rejections!==5))
  report.first_error={name:"qualification_totals",type:"Error",message:"fixed_case_or_work_total_mismatch"};
report.passed=report.first_error===null;
return report;
})

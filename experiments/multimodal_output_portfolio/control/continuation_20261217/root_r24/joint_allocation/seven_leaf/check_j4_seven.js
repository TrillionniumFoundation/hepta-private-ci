function checkJ4SevenAdapter(input,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
need(I.pinText(input.math).git_blob==="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f","fixed qualified mathematical primitives");
need(I.pinText(input.ndu).git_blob==="496220f29ebef58f818ae9a0331ce38c8f664295","fixed native NDU source");
need(I.pinText(input.interface).git_blob==="b3bc4f487cf3256f1013ea254d7a89b55850b57c","fixed real seven-leaf interface");
need(I.pinText(input.python).git_blob==="5adbfcbce4319044168a6b88d31a0bca19af472b","whole reviewed first Python component");
need(I.pinText(input.adapter).git_blob==="628f1daf308de48e8dd0599f72b484161da394cc","whole first independent adapter");
function section(s,a,b){const x=s.indexOf(a),y=s.indexOf(b,x);need(x>=0&&y>x,"unique function section");return s.slice(x,y).trimEnd()+"\n";}
let law=section(input.ndu,"def law_rows(","\ndef leaf_law(");
const changes=[
["def law_rows(nodes, check, counters):","def node_laws_three(nodes, check, counters):"],
['need(len(nodes) == 9, "nine actual actor nodes")','need(len(nodes) == 3, "three actual actor nodes")'],
['need(counters["reconstructed_node_laws"] <= 720, "80 actual trees times nine actor nodes")','need(counters["reconstructed_node_laws"] <= 192, "two fixed family assessments with three actual nodes")'],
['    return {"continuous_q": continuous if all_five else None,','    need(all_five, "complete four-modality J4 menu remains all five actions")\n    return {"continuous_q": continuous if all_five else None,']
];
for(const [a,b]of changes){need(law.split(a).length===2,"unique original node-law delta");law=law.replace(a,b);}
need(section(input.python,"def node_laws_three(","\ndef seven_leaf_laws(")===law,"all row arithmetic otherwise byte-identical");
need(!/def (inverse|local|recursive)\(/.test(input.python)&&
 input.python.includes("ndu.recursive(cohort, law, name, check, counters)"),"native inverse/local/recursive imported unchanged");
for(const name of ["validate_tree","qualify_vertices","score_tree_seven","assessment_seven","compact_tree_seven","restore_compact_seven","audit_tree_seven","evaluate_family_train8","compare_family_assessments"])
 need(input.python.split("def "+name+"(").length===2,"complete native component entry "+name);
const make=new Function(input.adapter+";return makeJ4SevenExact;")();
const factory=()=>make(I,input.math),M=factory(),E=M.E,{R,F,P,add,sub,mul,div,cmp,eq,sum,Z,O}=E;
need(M.math_primitive_bodies_unchanged===true,"terminal export-only primitive reuse");
const hex=values=>{const raw=new Uint8Array(values.length*4),dv=new DataView(raw.buffer);values.forEach((v,j)=>dv.setFloat32(4*j,v,true));return Array.from(raw,v=>v.toString(16).padStart(2,"0")).join("");};
const zero=hex(Array(16).fill(0)),policy=hex(Array(5).fill(.2)),q=(a,b)=>[String(a),String(b)];
const frames=Array.from({length:4},(_,m)=>hex(Array.from({length:16},(_,j)=>j===m?.125:0)));
function fixture(family,alias,kind="constant",control=true) {
 const items=[];
 for(let c=0;c<8;c++){
  const node=(label,remaining)=>({public_history_sha256:I.sha256(I.utf8("SYNTHETIC_J4_FUNCTIONAL_FIXTURE:"+c+":"+label)),
   state_f32_hex:zero,policy_f32_hex:policy,normalized_represented_probabilities:Array.from({length:5},()=>q(1,5)),
   integer_counts:[4,3,3,3,3],remaining_refines:remaining,legal_actions:[0,1,2,3,4],completed_modalities:[true,true,true,true]});
  const nodes=[node("root",2),node("child0",1),node(alias?"child0":"child1",1)];
  const allocation=family==="adaptive_vertex"?[65536,0,0,0]:[16384,16384,16384,16384];
  const vs=control?frames:Array(4).fill(zero);
  const pre=family==="adaptive_vertex"?vs[0]:hex(Array(16).fill(.0625));
  const controls=nodes.map((n,j)=>({remaining:j?1:2,allocation_counts:allocation.slice(),input_state_f32_hex:zero,feedback_f32_hex:zero,pre_state_f32_hex:pre}));
  const vertices=nodes.map((n,j)=>({node:j,remaining:j?1:2,input_state_f32_hex:zero,feedback_f32_hex:zero,
   vertex_pre_states_f32_hex:vs.slice(),distinct:control,extra_pre_flow_calls:4,not_in_PER_TREE:true}));
  let quality=Array.from({length:7},()=>Array.from({length:4},()=>q(3,4)));
  if(kind==="risk")for(const j of [2,5])quality[j]=Array.from({length:4},()=>q(11,16));
  if(kind==="risk")for(const j of [3,6])quality[j]=Array.from({length:4},()=>q(13,16));
  if(kind==="quality_negative")for(let j=1;j<7;j++)quality[j]=Array.from({length:4},()=>q(11,16));
  if(kind==="domain_negative"&&c===0){quality[2]=Array.from({length:4},()=>q(0,1));if(alias)quality[5]=Array.from({length:4},()=>q(0,1));}
  items.push({schema:"hepta.j4.seven-leaf-compact.v1",family,video_id:E.IDS[c],root_class:c,
   child_classes:alias?[c,c]:[2*c,2*c+1],nodes,root_feedback_f32_hex:zero,child_feedback_f32_hex:[zero,zero],
   allocations:[allocation.slice(),allocation.slice(),allocation.slice()],controls,vertex_controls:vertices,
   diagnostic_counters:{pre_flow:12},leaf_quality:quality,controls_distinct:control,actual_counters:M.PER,
   payload_manifest_sha256:"0".repeat(64),payload_count:28,payload_bytes:0});
 }
 return items;
}
function run(family,alias,kind,control=true){
 const J=factory(),items=fixture(family,alias,kind,control),trees=J.compact(items,family),
 prices=E.SCALES.map(scale=>({scale,assessment:J.assess(trees,scale)}));
 return{J,items,trees,report:{family,price_family:prices}};
}
const baseVertex=run("adaptive_vertex",false,"constant"),baseSim=run("simultaneous_dyadic16",false,"constant"),
 alias=run("simultaneous_dyadic16",true,"constant"),risk=run("simultaneous_dyadic16",true,"risk");
const outputCases=[];
for(const [label,v]of [["vertex_constant",baseVertex],["simultaneous_constant",baseSim],["aliased_constant",alias],["aliased_equal_mean_risk",risk]]){
 for(const row of v.report.price_family){
  const a=row.assessment;
  need(a.eligible===true&&a.domain_failures.length===0&&a.all96_raw_restoration_floors_pass===true,"valid synthetic identity quality gate "+label);
  need(Object.values(a.laws).flatMap(x=>x.quality).length===96&&Object.values(a.laws).flatMap(x=>x.quality).every(x=>x.passed),"whole96 synthetic gate "+label);
  need(a.exact_work.inverse_calls<=96&&a.exact_work.inverse_comparisons===80*a.exact_work.inverse_calls&&a.exact_work.local_evaluations<=168,"all-law arithmetic budget "+label);
 }
 outputCases.push({name:label,all_three_logically_eligible_in_synthetic_fixture:true,
  result_sha256:I.sha256(I.utf8(JSON.stringify(v.report)+"\n")),
  actual_neural_tree_or_candidate:false,per_price_exact_work:v.report.price_family.map(x=>x.assessment.exact_work)});
}
let closedFormRows=0;
for(let i=0;i<3;i++)for(const law of E.L){
 const scalar=R(3,4),scale=F(E.SCALES[i]),charges=[10,25,39].map(v=>mul(R(v,64),scale)),
 phis=charges.map(v=>sub(scalar,v)),s=baseVertex.trees[0].masses[law][0],c=sub(O,s);
 const mean=add(mul(s,phis[0]),mul(c,add(mul(s,phis[1]),mul(c,phis[2]))));
 const expected=baseVertex.report.price_family[i].assessment.laws[law];
 need(same(expected.profiles.mean.interval,[P(mean),P(mean)]),"independent closed seven-leaf mean");
 const child=E.local([phis[1],phis[2],phis[2]],[s,div(c,R(2)),div(c,R(2))],"implicit_cubic_q8over9");
 const low=E.local([phis[0],child.box[0]],[s,c],"implicit_cubic_q8over9");
 const high=E.local([phis[0],child.box[1]],[s,c],"implicit_cubic_q8over9");
 need(same(expected.profiles.implicit_cubic_q8over9.interval,[P(low.box[0]),P(high.box[1])]),"independent conditional two-level NDU placement");
 for(const v of [baseSim,alias]){
  const result=v.report.price_family[i].assessment.laws[law];
  need(same(result.profiles.mean.interval,expected.profiles.mean.interval)&&
       same(result.profiles.implicit_cubic_q8over9.interval,expected.profiles.implicit_cubic_q8over9.interval),
       "alias-preserving complete mean/NDU value");
 }
 const risky=risk.report.price_family[i].assessment.laws[law];
 need(same(risky.profiles.mean.interval,expected.profiles.mean.interval),"symmetric terminal change preserves exact mean");
 need(cmp(F(risky.profiles.implicit_cubic_q8over9.interval[1]),F(expected.profiles.implicit_cubic_q8over9.interval[0]))<0,
      "synthetic mean-preserving spread strictly lowers recursive NDU");
 closedFormRows++;
}
const pair=M.compare(baseVertex.report,baseSim.report);
need(pair.comparisons===18&&pair.rows.length===9&&pair.rows.every(x=>!x.strict_pairwise_preference_separation)&&
 pair.same_checkpoint_and_native_provenance_verified_here===false,"pairwise arithmetic never authenticates a native experiment");
const qualityBad=run("simultaneous_dyadic16",false,"quality_negative");
need(qualityBad.report.price_family.every(x=>x.assessment.eligible===false&&x.assessment.domain_failures.length===0&&
 Object.values(x.assessment.laws).flatMap(y=>y.quality).filter(y=>y.passed).length===0),"quality-negative but complete/domain-valid synthetic observation");
const domainBad=run("adaptive_vertex",false,"domain_negative");
need(domainBad.report.price_family.every(x=>x.assessment.eligible===false&&x.assessment.domain_failures.length>0&&
 Object.values(x.assessment.laws).flatMap(y=>Object.values(y.profiles)).every(y=>y.available===false&&y.no_clipping_or_partial_average===true)),
 "domain-negative full cohort cannot silently average a subset");
const controlsBad=run("adaptive_vertex",false,"constant",false);
need(controlsBad.report.price_family.every(x=>x.assessment.eligible===false&&x.assessment.all96_raw_restoration_floors_pass===true&&
 x.assessment.all_control_states_distinct_at_every_node===false),"actual control distinctness is an independent logical gate");
let legacyTuples=0;
for(let s0=1;s0<=12;s0++)for(let sm=1;sm<=12;sm++)for(let sp=1;sp<=12;sp++){
 const qs=[s0,sm,sp].map(n=>[13-n,1,1,1,n].map(v=>R(v,16)));
 const nodes=qs.map(q=>Object.fromEntries(E.L.map(l=>[l,q]))),mass=M.sevenMasses(nodes).legacy_hamilton16;
 const expected=[64*s0,2*(16-s0)*sm,(16-s0)*(16-sm),(16-s0)*(16-sm),
  2*(16-s0)*sp,(16-s0)*(16-sp),(16-s0)*(16-sp)];
 need(expected.reduce((a,b)=>a+b,0)===1024&&mass.every((x,j)=>eq(mul(x,R(1024)),R(expected[j]))),
  "complete legacy stop-count topology "+legacyTuples);legacyTuples++;
}
const clone=v=>JSON.parse(JSON.stringify(v)),negativeCases=[];
for(const [name,edit,aliasFlag]of [
 ["altered represented F32 normalization",x=>x[0].nodes[0].normalized_represented_probabilities[0]=q(2,5),false],
 ["altered actual Hamilton count",x=>x[0].nodes[0].integer_counts[0]++,false],
 ["missing physical branch",x=>x[0].child_classes.pop(),false],
 ["different allocation",x=>x[0].allocations[0]=[0,65536,0,0],false],
 ["private-label split of canonical alias",x=>x[0].child_classes[1]=1,true],
 ["inconsistent tied-history leaf quality",x=>x[0].leaf_quality[4][0]=q(7,8),true],
 ["forged vertex distinctness",x=>x[0].vertex_controls[0].distinct=false,false],
 ["unbounded latent",x=>{const h=hex([2,...Array(15).fill(0)]);x[0].controls[0].input_state_f32_hex=h;x[0].nodes[0].state_f32_hex=h;},false]
]){
 const xs=clone(fixture("adaptive_vertex",aliasFlag,"constant"));edit(xs);let error=null;try{factory().compact(xs,"adaptive_vertex");}catch(e){error=e.message;}
 need(error!==null,"synthetic malformed compact rejected "+name);negativeCases.push({name,rejected:true,error});
}
function descriptorFixture(edit=null) {
 const J=factory(),items=fixture("adaptive_vertex",false,"constant");
 const contexts=items.map((it,c)=>{
  const payloads=Array.from({length:28},(_,j)=>({mode:j%4,bytes:[0,3172,32044,12616][j%4],
   sha256:j%4===0?I.sha256(new Uint8Array(0)):"1".repeat(64),
   head_f32_sha256:j<4?null:"2".repeat(64)}));
  if(c===0&&edit)edit(payloads);
  it.payload_manifest_sha256=E.digest(payloads);it.payload_bytes=payloads.reduce((n,p)=>n+p.bytes,0);
  return {schema:"hepta.j4.seven-leaf-native-audit.v1",video_id:it.video_id,family:it.family,
   nodes:it.nodes,controls:it.controls,vertex_controls:it.vertex_controls,
   actual_counters:M.PER,diagnostic_counters:{pre_flow:12},new_encoder_calls:0,
   root_public_sha256:it.nodes[0].public_history_sha256,
   child_public_sha256:it.nodes.slice(1).map(n=>n.public_history_sha256),payloads};
 });
 const trees=J.compact(items,"adaptive_vertex"),charges=[10,25,39].map(v=>R(v,64));
 for(let c=0;c<8;c++)contexts[c].leaves=Array.from({length:7},(_,j)=>{
  const it=items[c],depth=M.DEPTHS[j],reward=sub(trees[c].joint[j],charges[depth]);
  let path=["STOP"];if(j){const n=j<4?0:1,sigma=n===0?-1:1,pos=(j-1)%3;
   path=pos===0?[it.allocations[0],sigma,"STOP"]:[it.allocations[0],sigma,it.allocations[n+1],pos===1?-1:1];}
  return{quality:it.leaf_quality[j],depth,payload_ids:[4*j,4*j+1,4*j+2,4*j+3],
   terminal_state_f32_hex:zero,fee:P(charges[depth]),reward:P(reward),phi:P(E.rounded32(reward)),
   count:Number(mul(trees[c].masses.legacy_hamilton16[j],R(1024))[0]),path};
 });
 return J.verifyAudit(trees,{contexts,price_family:E.SCALES.map(scale=>({scale}))},
  E.IDS.map(video_id=>({split:"train",video_id,qualities:Array.from({length:4},()=>({exact:q(3,4)}))})),E.SCALES[0]);
}
const emptyTextAudit=descriptorFixture();
need(emptyTextAudit.passed&&emptyTextAudit.payload_instances===224&&
 emptyTextAudit.actual_raw_payloads_decoded_here===false,"legal empty text descriptors pass full synthetic audit without claiming decode");
const descriptorRejections=[];
for(const [name,edit] of [
 ["negative text bytes",p=>p[0].bytes=-1],
 ["text exceeds63",p=>p[0].bytes=64],
 ["empty numeric image",p=>p[1].bytes=0],
 ["empty PCM",p=>p[2].bytes=0],
 ["empty AVI",p=>p[3].bytes=0],
 ["fractional byte length",p=>p[0].bytes=.5]
]){let error=null;try{descriptorFixture(edit);}catch(e){error=e.message;}
 need(error!==null,"invalid descriptor rejected "+name);descriptorRejections.push({name,rejected:true,error});}

const rawBytes=382771,perGenerated=63+32768+32044+12616,mediaRaw=rawBytes+48*perGenerated;
need(mediaRaw===4102339&&mediaRaw+224*8+32===4104163,"conservative full actual-bank media bound arithmetic");
need(191374+24*perGenerated+112*8+16===2052070&&191397+24*perGenerated+112*8+16===2052093,
 "fixed4context shard bounds");
need(8*(1+3+3+6+24)===296&&8*3*4===96&&2*(296+96)===784,"full production and separate diagnostics arithmetic");
return{schema:"hepta.j4.seven-leaf-adapter-source-check.v1",status:"PASS_JS_FUNCTIONAL_AND_SOURCE_BINDINGS_NATIVE_PENDING",
 input_pins:Object.fromEntries(Object.entries(input).map(([k,s])=>[k,I.pinText(s)])),
 checks,closed_form_price_law_rows:closedFormRows,complete_legacy_stop_count_tuples:legacyTuples,
 positive_functional_cases:outputCases,empty_text_audit:emptyTextAudit,rejected_payload_descriptors:descriptorRejections,logical_negative_cases:["quality","domain","controls"],rejected_malformed_compacts:negativeCases,
 pairwise_component_sha256:I.sha256(I.utf8(JSON.stringify(pair)+"\n")),
 source_primitive_function_bodies_unchanged:true,
 Python_compilation_or_execution:false,actual_J4_model_calls:0,H_calls:0,refs_changed:0,
 scope:"Deterministic synthetic evaluator fixtures, exact closed-form/reference topology checks and reversible source linkage only. No fixture is a real shared-model output, a feasible neural candidate, a training result, an actual H receipt, a F32 backend bridge or a full-media/cold qualification."};
}

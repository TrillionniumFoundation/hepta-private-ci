function makeR1ResidualExact(I, mathSource) {
"use strict";
if(I.pinText(mathSource).git_blob!=="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f")throw Error("fixed qualified original exact primitives");
const needle="\nreturn {need,same,digest,pin,R,F,P,add,sub,mul,div,cmp,eq,point,IDS,L,ARMS,SCALES,PER,compact,assess,verifyAudit,rounded32,";
const replacement=needle.replace("return {","return {Z,O,sum,laws,local,publicClass,");
if(mathSource.split(needle).length!==2)throw Error("unique terminal exports");
const expanded=mathSource.replace(needle,replacement);
if(expanded.replace(replacement,needle)!==mathSource)throw Error("mathematical primitive bodies unchanged");
const E=eval("("+expanded+")")(I);
const {need,same,R,F,P,add,sub,mul,div,cmp,eq,sum,Z,O,laws,local,publicClass,rounded32,digest}=E;
const SCHEMA="hepta.r1.seven-leaf-residual-assessment.v1",COMPACT="hepta.r1.seven-leaf-residual-compact.v1";
const FAMILIES=["adaptive_vertex","simultaneous_dyadic16"],D=65536n;
const DEPTHS=[0,1,2,2,1,2,2];
const finiteHex=(text,count,cube=false)=>{
 need(typeof text==="string"&&new RegExp("^[0-9a-f]{"+(8*count)+"}$").test(text),"whole finite F32 data");
 const b=Uint8Array.from(text.match(/../g).map(v=>parseInt(v,16))),v=new DataView(b.buffer);
 const out=Array.from({length:count},(_,j)=>v.getFloat32(4*j,true));
 need(out.every(x=>Number.isFinite(x)&&(!cube||Math.abs(x)<=1)),"bounded actual F32 state");
 return out;
};
function choose(node,family) {
 need(FAMILIES.includes(family),"fixed neural family");
 const p=node.normalized_represented_probabilities.map(F);
 need(p.length===5&&p.every(x=>cmp(x,Z)>0)&&eq(sum(p),O),"complete represented normalized probability");
 if(family==="adaptive_vertex"){
  let winner=0;for(let k=1;k<4;k++)if(cmp(p[k],p[winner])>0)winner=k;
  return Array.from({length:4},(_,j)=>j===winner?65536:0);
 }
 const z=sum(p.slice(0,4)),q=p.slice(0,4).map(x=>mul(div(x,z),R(D))),k=q.map(x=>x[0]/x[1]);
 const left=D-k.reduce((a,b)=>a+b,0n);need(left>=0n&&left<4n,"four-way exact Hamilton remainder");
 const order=[0,1,2,3].sort((a,b)=>-cmp(sub(q[a],R(k[a])),sub(q[b],R(k[b])))||a-b);
 for(let j=0;j<Number(left);j++)k[order[j]]++;
 need(k.every(x=>x>=0n&&x<=D)&&k.reduce((a,b)=>a+b,0n)===D,"whole dyadic16 allocation");
 return k.map(Number);
}
function sevenMasses(nodes) {
 need(nodes.length===3,"three independently decoded actor laws");
 const out={};
 for(const name of E.L){
  const s0=nodes[0][name][4],c0=sub(O,s0),values=[s0];
  for(let n=1;n<3;n++){
   const s=nodes[n][name][4],c=sub(O,s);
   values.push(div(mul(c0,s),R(2)),div(mul(c0,c),R(4)),div(mul(c0,c),R(4)));
  }
  need(values.length===7&&values.every(x=>cmp(x,Z)>0)&&eq(sum(values),O),"complete positive seven-leaf pushforward");
  out[name]=values;
 }
 const counts=out.legacy_hamilton16.map(x=>mul(x,R(1024)));
 need(counts.every(x=>x[1]===1n&&x[0]>0n)&&eq(sum(counts),R(1024)),"whole legacy1024 seven-leaf law");
 return out;
}
function validateControls(item) {
 need(item.controls.length===3&&item.vertex_controls.length===3&&
      same(item.diagnostic_counters,{pre_flow:12})&&item.allocations.length===3,"full three-node vertex diagnostic");
 let all=true;
 for(let n=0;n<3;n++){
  const c=item.controls[n],v=item.vertex_controls[n],node=item.nodes[n],remaining=n===0?2:1;
  need(c.remaining===remaining&&node.remaining_refines===remaining&&same(node.completed_modalities,[true,true,true,true])&&
       c.input_state_f32_hex===node.state_f32_hex&&same(c.allocation_counts,item.allocations[n]),"actual control state and allocation linkage");
  for(const k of ["input_state_f32_hex","feedback_f32_hex","pre_state_f32_hex"])finiteHex(c[k],16,true);
  need(v.node===n&&v.remaining===remaining&&v.input_state_f32_hex===c.input_state_f32_hex&&
       v.feedback_f32_hex===c.feedback_f32_hex&&v.extra_pre_flow_calls===4&&v.not_in_PER_TREE===true&&
       v.vertex_pre_states_f32_hex.length===4,"four charged actual diagnostic controls");
  for(const words of v.vertex_pre_states_f32_hex)finiteHex(words,16,true);
  const distinct=new Set(v.vertex_pre_states_f32_hex).size===4;need(v.distinct===distinct,"literal vertex distinctness");
  all=all&&distinct;
  const vertex=item.allocations[n].indexOf(65536);
  if(vertex>=0)need(v.vertex_pre_states_f32_hex[vertex]===c.pre_state_f32_hex,"actual vertex direct delegation is byte-identical");
 }
 need(item.controls_distinct===all&&item.root_feedback_f32_hex===item.controls[0].feedback_f32_hex&&
      same(item.child_feedback_f32_hex,item.controls.slice(1).map(x=>x.feedback_f32_hex)),"full controls and feedback summary");
}
function ledgerCounters(item) {
 const beta=F(item.beta);
 need([[0,1],[1,64],[1,32],[1,16],[1,8]].some(([n,d])=>eq(beta,R(n,d)))&&
 same(item.beta,P(beta))&&item.residual_ledger.length===28,"whole gate and ledger");
 const parents=[null,0,1,1,0,4,4],rows=item.residual_ledger;let heads=0,emits=0,decodes=0;
 for(let index=0;index<28;index++){
  const p=rows[index],mode=index%4,leaf=Math.floor(index/4);
  need(p.mode===mode&&Number.isInteger(p.bytes)&&p.bytes>0&&p.bytes<=32768&&
  (mode!==0||p.bytes<=63)&&/^[0-9a-f]{64}$/.test(p.sha256)&&same(p.gate,item.beta),"complete candidate payload");
  if(mode===2)need(p.bytes===32044,"whole PCM");if(mode===3)need(p.bytes===12616,"whole AVI");
  for(const name of ["changed_integer_coordinates","integer_delta_square_sum","primitive_emit_calls","primitive_decode_calls","head_calls"])
   need(Number.isSafeInteger(p[name])&&p[name]>=0,"canonical actual ledger");
  need(typeof p.reused_input_bytes==="boolean"&&p.unmodified_outside_known_damage_support===true,"explicit reuse");
  heads+=p.head_calls;emits+=p.primitive_emit_calls;decodes+=p.primitive_decode_calls;
  if(leaf===0){
   need(p.source_instance===null&&p.reused_input_bytes===false&&p.head_f32_sha256===null&&p.head_calls===0&&
   p.primitive_emit_calls===0&&p.primitive_decode_calls===1&&p.changed_integer_coordinates===0&&p.integer_delta_square_sum===0,"original root decode");continue;
  }
  const src=4*parents[leaf]+mode,old=rows[src],h=mode>0&&cmp(beta,Z)>0?1:0;
  need(Number.isInteger(p.source_instance)&&p.source_instance===src&&p.head_calls===h&&
  (h?/^[0-9a-f]{64}$/.test(p.head_f32_sha256):p.head_f32_sha256===null),"current parent and head/bypass");
  if(p.reused_input_bytes)need(p.sha256===old.sha256&&p.bytes===old.bytes&&p.changed_integer_coordinates===0&&
   p.integer_delta_square_sum===0&&p.primitive_emit_calls===0&&p.primitive_decode_calls===0,"whole literal reuse");
  else{
   const length=[0,3072,16000,12288][mode],span=mode===2?65535:255;
   need(h===1&&p.changed_integer_coordinates>0&&p.changed_integer_coordinates<=length&&p.integer_delta_square_sum>0&&
   p.integer_delta_square_sum<=length*span*span&&p.primitive_emit_calls===1&&p.primitive_decode_calls===1,"changed numeric emission");
  }
  if(!h)need(p.reused_input_bytes,"text and zero gate copy");
 }
 need(heads===(eq(beta,Z)?0:18)&&emits<=18&&decodes===4+emits,"whole actual operation totals");
 const desc=rows.map(p=>({mode:p.mode,bytes:p.bytes,sha256:p.sha256,head_f32_sha256:p.head_f32_sha256}));
 need(item.payload_bytes===rows.reduce((n,p)=>n+p.bytes,0)&&item.payload_manifest_sha256===digest(desc),"whole standard payload manifest");
 return{initial:1,policy:3,pre_flow:3,post_flow:6,head:heads,emit:emits,decode:decodes,feedback:28};
}

function compact(items,family) {
 need(items.length===8&&items.every(x=>same(x.beta,items[0].beta)),"one fixed beta per family");
 need(FAMILIES.includes(family)&&items.length===8&&same(items.map(x=>x.video_id),E.IDS),"fixed complete TRAIN8 family");
 const roots=new Set(),children=new Map(),childNodes=new Map(),classContext=new Map();
 return items.map((item,c)=>{
  need(item.schema===COMPACT&&item.family===family&&Number.isInteger(item.root_class)&&item.root_class===c&&
       item.nodes.length===3&&item.leaf_quality.length===7&&item.child_classes.length===2&&
       item.child_feedback_f32_hex.length===2&&item.payload_count===28&&same(item.actual_counters,ledgerCounters(item)),"full compact seven-leaf dimensions");
  validateControls(item);
  const ls=item.nodes.map(node=>{
   need(/^[0-9a-f]{64}$/.test(node.public_history_sha256)&&node.integer_counts.every(Number.isInteger),"whole actual actor identity");
   return laws(node);
  });
  need(same(item.allocations,item.nodes.map(n=>choose(n,family))),"allocation independently recomputed from actual F32 words");
  const root=item.nodes[0].public_history_sha256;need(!roots.has(root),"eight distinct original root digests");roots.add(root);
  for(let n=0;n<2;n++){
   const node=item.nodes[n+1],key=node.public_history_sha256;
   if(!children.has(key))children.set(key,children.size);
   const id=children.get(key);need(Number.isInteger(item.child_classes[n])&&item.child_classes[n]===id,"canonical literal-public class index");
   if(!classContext.has(id))classContext.set(id,c);if(!childNodes.has(id))childNodes.set(id,node);
   need(classContext.get(id)===c&&same(childNodes.get(id),node),"same actor at tied history and no cross-root collision");
  }
  if(item.child_classes[0]===item.child_classes[1])need(same(item.leaf_quality.slice(1,4),item.leaf_quality.slice(4,7))&&
    item.child_feedback_f32_hex[0]===item.child_feedback_f32_hex[1]&&same(item.allocations[1],item.allocations[2]),"deterministic aliased subtree, both physical masses kept");
  const masses=sevenMasses(ls);
  const quality=item.leaf_quality.map(row=>{
   need(row.length===4,"four actual modality scores");const q=row.map(F);
   need(q.every(x=>cmp(x,Z)>=0&&cmp(x,O)<=0),"actual quality unit interval");return q;
  });
  const joint=quality.map(q=>add(div(sum(q),R(8)),div(q.reduce((x,y)=>cmp(x,y)<=0?x:y),R(2))));
  if(c===7)need(roots.size===8&&children.size>=8&&children.size<=16,"all public classes of sixteen physical branches");
  return {item,masses,quality,joint};
 });
}
function assess(trees,scalePair) {
 need(trees.length===8&&E.SCALES.some(x=>same(x,scalePair)),"complete cohort and one registered price");
 const scale=F(scalePair),fees=[10,25,39].map(v=>mul(R(v,64),scale)),domain=[];
 const phis=trees.map((t,c)=>t.joint.map((value,j)=>{
  const depth=DEPTHS[j],reward=sub(value,fees[depth]),phi=rounded32(reward);
  if(cmp(reward,Z)<0||cmp(reward,O)>0||cmp(phi,Z)<0||cmp(phi,O)>0)domain.push({context:c,leaf:j,reward:P(reward),phi:P(phi),depth});
  return phi;
 }));
 const start=E.counters(),outputs={};let allQuality=true;
 for(const law of E.L){
  const rows=[];let flat=Z;
  for(let c=0;c<8;c++){
   const t=trees[c],w=t.masses[law];
   flat=add(flat,div(sum(w.map((v,j)=>mul(v,phis[c][j]))),R(8)));
   for(let mode=0;mode<4;mode++){
    const expected=sum(w.map((v,j)=>mul(v,t.quality[j][mode]))),floor=t.quality[0][mode],passed=cmp(expected,floor)>=0;
    rows.push({context:c,mode,expected:P(expected),raw_input_floor:P(floor),passed});allQuality=allQuality&&passed;
   }
  }
  const profiles={};
  for(const arm of E.ARMS){
   if(domain.length){profiles[arm]={available:false,domain_failures:domain,unsupported_legal_menu_contexts:[],no_clipping_or_partial_average:true};continue;}
   let glo=Z,ghi=Z;const records=[];
   for(let c=0;c<8;c++){
    const t=trees[c],weights=t.masses[law],low=[phis[c][0]],high=[phis[c][0]],outer=[weights[0]],groupsMap=new Map();
    for(let n=0;n<2;n++){
     const key=t.item.child_classes[n],entry=groupsMap.get(key)||{node:t.item.nodes[n+1],indices:[]};
     need(same(entry.node,t.item.nodes[n+1]),"one actor at tied public history");
     entry.indices.push(1+3*n,2+3*n,3+3*n);groupsMap.set(key,entry);
    }
    const groups=[];
    for(const [key,entry]of groupsMap){
     const indices=entry.indices,ws=indices.map(j=>weights[j]),vs=indices.map(j=>phis[c][j]),mass=sum(ws),loc=local(vs,ws,arm);
     low.push(loc.box[0]);high.push(loc.box[1]);outer.push(mass);
     groups.push({public_sha256:publicClass("child",key),members:indices.map(j=>[c,j]),mass:P(mass),zero_reach:false,local:loc.certificate});
    }
    need(eq(sum(outer),O),"complete conditional root mass");
    const lo=local(low,outer,arm),hi=low.every((v,j)=>eq(v,high[j]))?lo:local(high,outer,arm),box=[lo.box[0],hi.box[1]];
    records.push({root_public_sha256:publicClass("root",c),contexts:[c],prior:["1","8"],groups,
     root_lower_evaluation:lo.certificate,root_upper_evaluation:hi.certificate,value_interval:box.map(P)});
    glo=add(glo,div(box[0],R(8)));ghi=add(ghi,div(box[1],R(8)));
   }
   profiles[arm]={available:true,interval:[P(glo),P(ghi)],root_public_classes:records,
    terminal_source:"actual codec net payoff rounded to original Q32",unquantized_abs_error_bound:["1","8589934592"],
    class:"this full checkpoint and fresh actual public partition",old_fixed_catalog_global_upper_applies:false};
  }
  if(profiles.mean.available)need(same(profiles.mean.interval,[P(flat),P(flat)]),"independent flat/two-level exact mean identity");
  outputs[law]={profiles,quality:rows,mean_flat:P(flat)};
 }
 const now=E.counters(),controls=trees.every(t=>t.item.controls_distinct===true);
 return{schema:SCHEMA,family:trees[0].item.family,beta:trees[0].item.beta,restoration_only:true,
 numeric_zero_gate_has_no_head_gradient:eq(F(trees[0].item.beta),Z),laws:outputs,domain_failures:domain,
  all96_raw_restoration_floors_pass:allQuality,all_control_states_distinct_at_every_node:controls,
  control_gate:"four frozen vertex controls at every actual seven-leaf actor state",
  eligible:domain.length===0&&allQuality&&controls,
  exact_work:{inverse_calls:now.inverse_calls-start.inverse_calls,inverse_comparisons:now.inverse_comparisons-start.inverse_comparisons,local_evaluations:now.local_evaluations-start.local_evaluations},
  fee_profile:fees.map(P),old_literal_floor_gate_claimed:false,encoder_calls_this_run:0};
}
function verifyAudit(trees,audit,rawRows,scalePair) {
 need(audit.contexts.length===8&&audit.price_family.length===3&&same(audit.price_family.map(x=>x.scale),E.SCALES),"complete seven-leaf audit and all prices");
 const raw=new Map(rawRows.filter(x=>x.split==="train").map(x=>[x.video_id,x]));
 const fees=[10,25,39].map(x=>mul(R(x,64),F(scalePair)));
 let payloadBytes=0,records=0;
 for(let c=0;c<8;c++){
  const t=trees[c],it=t.item,tr=audit.contexts[c],floor=raw.get(E.IDS[c]);
  need(floor&&tr.schema==="hepta.r1.seven-leaf-residual-native-audit.v1"&&same(tr.beta,it.beta)&&same(tr.residual_ledger,it.residual_ledger)&&tr.video_id===E.IDS[c]&&tr.family===it.family&&
       same(tr.nodes,it.nodes)&&same(tr.controls,it.controls)&&same(tr.vertex_controls,it.vertex_controls)&&
       same(tr.actual_counters,ledgerCounters(it))&&same(tr.diagnostic_counters,{pre_flow:12})&&tr.new_encoder_calls===0,"whole actual seven-leaf audit structure");
  need(same(it.leaf_quality[0],floor.qualities.map(x=>x.exact)),"independently decoded original raw quality floors");
  need(tr.root_public_sha256===it.nodes[0].public_history_sha256&&
       same(tr.child_public_sha256,it.nodes.slice(1).map(x=>x.public_history_sha256)),"actual public digest linkage");
  need(tr.payloads.length===28&&tr.leaves.length===7&&it.payload_count===28&&
       it.payload_manifest_sha256===digest(tr.payloads)&&it.payload_bytes===tr.payloads.reduce((n,x)=>n+x.bytes,0),"complete descriptors not summaries");
  for(let j=0;j<28;j++){
   const p=tr.payloads[j],mode=j%4;
   need(p.mode===mode&&Number.isInteger(p.bytes)&&p.bytes>=0&&(mode===0||p.bytes>0)&&p.bytes<=32768&&
        /^[0-9a-f]{64}$/.test(p.sha256),"bounded full actual payload descriptor");
   need(mode!==0||p.bytes<=63,"canonical UTF8 permits an empty text payload");
   if(mode===2)need(p.bytes===32044,"complete PCM WAV length");
   if(mode===3)need(p.bytes===12616,"complete AVI length");
   need(same(p,{mode:it.residual_ledger[j].mode,bytes:it.residual_ledger[j].bytes,sha256:it.residual_ledger[j].sha256,head_f32_sha256:it.residual_ledger[j].head_f32_sha256}),"whole residual source ledger");
   payloadBytes+=p.bytes;records++;
  }
  for(let j=0;j<7;j++){
   const leaf=tr.leaves[j],depth=DEPTHS[j],reward=sub(t.joint[j],fees[depth]),phi=rounded32(reward);
   const count=mul(t.masses.legacy_hamilton16[j],R(1024));
   need(same(leaf.quality,it.leaf_quality[j])&&leaf.depth===depth&&
        same(leaf.payload_ids,[4*j,4*j+1,4*j+2,4*j+3]),"whole leaf quality and fixed payload topology");
   finiteHex(leaf.terminal_state_f32_hex,16,true);
   need(eq(F(leaf.fee),fees[depth])&&eq(F(leaf.reward),reward)&&eq(F(leaf.phi),phi)&&
        count[1]===1n&&Number.isInteger(leaf.count)&&BigInt(leaf.count)===count[0],"exact native net/Q32/physical count");
   let expected;
   if(j===0)expected=["STOP"];
   else {const n=j<4?0:1,sigma=n===0?-1:1,pos=(j-1)%3;
    expected=pos===0?[it.allocations[0],sigma,"STOP"]:
      [it.allocations[0],sigma,it.allocations[n+1],pos===1?-1:1];}
   need(same(leaf.path,expected),"complete physical private path remains audit-only");
  }
 }
 return {schema:"hepta.r1.seven-leaf-residual-audit-structural-check.v1",passed:true,contexts:8,physical_leaves:56,payload_instances:records,
  payload_bytes:payloadBytes,actual_raw_payloads_decoded_here:false,
  literal_public_history_rebuilt_here:false,full_media_and_native_provenance_still_required:true,
  new_model_calls:0,H_calls:0};
}
function compare(vertex,simultaneous) {
 need(same(vertex.beta,simultaneous.beta),"same registered residual gate for paired comparison");
 need(vertex.family==="adaptive_vertex"&&simultaneous.family==="simultaneous_dyadic16"&&
      vertex.price_family.length===3&&simultaneous.price_family.length===3&&
      same(vertex.price_family.map(x=>x.scale),E.SCALES)&&same(simultaneous.price_family.map(x=>x.scale),E.SCALES),"both complete predeclared families");
 const rows=[];
 for(let i=0;i<3;i++){
  const a=vertex.price_family[i].assessment,b=simultaneous.price_family[i].assessment,eligible=a.eligible===true&&b.eligible===true;
  for(const law of E.L){
   const differences={};
   for(const objective of E.ARMS){
    const left=a.laws[law].profiles[objective],right=b.laws[law].profiles[objective];
    if(!(left.available&&right.available)){differences[objective]={available:false,left_available:left.available,right_available:right.available,no_partial_average:true};continue;}
    const lo=sub(F(right.interval[0]),F(left.interval[1])),hi=sub(F(right.interval[1]),F(left.interval[0]));
    need(cmp(lo,hi)<=0,"paired exact interval");differences[objective]={available:true,simultaneous_minus_vertex:[P(lo),P(hi)]};
   }
   let separated=false;
   if(E.ARMS.every(x=>differences[x].available)){
    const m=differences.mean.simultaneous_minus_vertex.map(F),n=differences.implicit_cubic_q8over9.simultaneous_minus_vertex.map(F),tol=R(1,1n<<32n),negative=R(-1,1n<<32n);
    separated=eligible&&((cmp(m[1],negative)<0&&cmp(n[0],tol)>0)||(cmp(n[1],negative)<0&&cmp(m[0],tol)>0));
   }
   rows.push({scale:E.SCALES[i],law,both_logically_eligible:eligible,differences,strict_pairwise_preference_separation:separated});
  }
 }
 return{schema:"hepta.r1.seven-leaf-residual-pairwise-arithmetic.v1",rows,comparisons:18,primary_law:"fine64_q",
  same_checkpoint_and_native_provenance_verified_here:false,
  requires_complete_same_checkpoint_input_backend_budget_and_cold_outer_gate:true,
  family_optimality_or_generalization_claimed:false};
}
return{E,choose,sevenMasses,compact,assess,verifyAudit,compare,ledgerCounters,FAMILIES,DEPTHS,
 math_primitive_bodies_unchanged:true,scope:"Mathematical/compact/audit component only; not complete native H, checkpoint, raw-media or cold admission."};
}

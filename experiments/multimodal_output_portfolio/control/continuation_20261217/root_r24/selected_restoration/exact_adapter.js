function makeJ2ExactAdapter(I,mathSource){
"use strict";
if(I.pinText(mathSource).git_blob!=="bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f")throw Error("fixed independently qualified exact module");
const needle="\nreturn {need,same,digest,pin,R,F,P,add,sub,mul,div,cmp,eq,point,IDS,L,ARMS,SCALES,PER,compact,assess,verifyAudit,rounded32,";
if(mathSource.split(needle).length!==2)throw Error("unique terminal export adapter");
const exportOnly=needle.replace("return {","return {Z,O,sum,laws,leafLaw,");
const adapted=mathSource.replace(needle,exportOnly);
if(adapted.replace(exportOnly,needle)!==mathSource)throw Error("exact primitive bodies remain byte-identical");
const E=eval("("+adapted+")")(I);
const {need,same,R,F,P,add,sub,mul,div,cmp,eq,sum,Z,O,laws,leafLaw,digest}=E;
const ROUTES={
 identity:{kind:"residual",alpha:["0","1"],text:"copy"},
 selected_overwrite:{kind:"overwrite",alpha:["1","1"],text:"head"},
 selected_residual_quarter:{kind:"residual",alpha:["1","4"],text:"head"},
 numeric_identity_text_head:{kind:"residual",alpha:["0","1"],text:"head"}
};
function counts(route){
 need(Object.prototype.hasOwnProperty.call(ROUTES,route),"one fixed restoration route");
 const h={identity:0,selected_overwrite:72,selected_residual_quarter:72,numeric_identity_text_head:18}[route];
 return{initial:1,policy:9,pre_flow:36,post_flow:72,head:h,emit:h,decode:4+h,feedback:292};
}
function finite16(hex,bounded){
 need(typeof hex==="string"&&/^[0-9a-f]{128}$/.test(hex),"complete16 actual F32 words");
 const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),d=new DataView(bytes.buffer);
 for(let j=0;j<16;j++){const x=d.getFloat32(4*j,true);need(Number.isFinite(x)&&(!bounded||Math.abs(x)<=1),"finite actual shared-latent word");}
}
function compact(items,route){
 const per=counts(route);
 need(items.length===8&&same(items.map(x=>x.video_id),E.IDS),"full fixed J2 TRAIN8");
 return items.map((item,c)=>{
  need(item.schema==="hepta.j2.selected-restoration.v1"&&item.route===route&&same(item.route_parameters,ROUTES[route]),"actual compact route");
  need(item.root_class===c&&item.nodes.length===9&&item.child_classes.length===8&&item.child_feedback_f32_hex.length===8&&item.leaf_quality.length===73&&same(item.actual_counters,per)&&item.payload_count===per.decode,"complete variable-payload J2 compact");
  need(item.child_classes.every(n=>Number.isInteger(n)&&0<=n&&n<64),"finite J2 public classes");
  const ls=item.nodes.map(laws),masses=Object.fromEntries(E.L.map(l=>[l,leafLaw(ls,l)]));
  const quality=item.leaf_quality.map(q=>{
   need(q.length===4,"four actual quality values");const v=q.map(F);
   need(v.every((x,j)=>cmp(x,Z)>=0&&cmp(x,O)<=0&&same(P(x),q[j])),"canonical exact modal quality");
   return v;
  });
  const joint=quality.map(q=>add(div(sum(q),R(8)),div(q.reduce((x,y)=>cmp(x,y)<=0?x:y),R(2))));
  return{item,quality,joint,masses};
 });
}
function verifyAudit(trees,audit,rawRoots,route){
 const per=counts(route),raw=new Map(rawRoots.rows.filter(x=>x.split==="train").map(x=>[x.video_id,x]));
 const files=new Map(rawRoots.raw_files.map(x=>[x.path,x])),roots=new Map(),children=new Map(),actors=new Map();
 need(audit.schema==="hepta.j2.route-audit.v1"&&audit.contexts.length===8&&audit.price_family.length===3&&same(audit.price_family.map(x=>x.scale),E.SCALES),"full actual route audit and price family");
 let controls=true,totalHeads=0,totalChanged=0;
 const contextSummary=[];
 for(let c=0;c<8;c++){
  const t=trees[c],it=t.item,tr=audit.contexts[c],r=raw.get(E.IDS[c]);
  need(r&&tr.video_id===E.IDS[c]&&tr.schema==="hepta.j2.selected-restoration.v1"&&tr.route===route&&same(tr.route_parameters,ROUTES[route])&&same(it.nodes,tr.nodes)&&same(tr.actual_counters,per)&&tr.new_encoder_calls===0,"complete actual route identity");
  need(same(it.leaf_quality[0],r.qualities.map(x=>x.exact)),"original independent actual raw qualities");
  need(tr.leaves.length===73&&tr.events.length===72&&tr.payloads.length===per.decode&&it.payload_count===per.decode&&tr.payload_count===per.decode&&tr.transitions.length===9,"full physical paths and route-specific payload inventory");
  need(tr.root_public_sha256===it.nodes[0].public_history_sha256&&!roots.has(tr.root_public_sha256),"unique actual complete public root");
  roots.set(tr.root_public_sha256,c);
  need(tr.child_public_sha256.length===8,"all actual child public histories");
  for(let n=0;n<8;n++){
   const key=tr.child_public_sha256[n];need(/^[0-9a-f]{64}$/.test(key)&&key===it.nodes[n+1].public_history_sha256,"actual child transcript digest");
   if(!children.has(key))children.set(key,children.size);
   need(it.child_classes[n]===children.get(key),"canonical actual alias-sensitive child class");
  }
  const localControl=tr.transitions.map((v,n)=>{
   need(v.remaining===(n?1:2)&&v.input_state_f32_hex===it.nodes[n].state_f32_hex&&v.control_states_f32_hex.length===4,"all actual selected shared-latent transitions");
   finite16(v.input_state_f32_hex,false);finite16(v.feedback_f32_hex,false);
   for(const x of v.control_states_f32_hex)finite16(x,true);
   need(v.feedback_f32_hex===(n?it.child_feedback_f32_hex[n-1]:it.root_feedback_f32_hex),"actual committed-feedback words in compact");
   need(v.distinct_control_states===new Set(v.control_states_f32_hex).size,"actual distinct control count");
   return v.distinct_control_states===4;
  }).every(Boolean);
  need(it.controls_distinct===localControl,"actual control eligibility, not an assumed pass");controls=controls&&localControl;
  for(let n=0;n<9;n++){
   const node=it.nodes[n],key=node.public_history_sha256;
   need(node.remaining_refines===(n?1:2)&&same(node.completed_modalities,[true,true,true,true]),"same actual five-action completion state");
   if(actors.has(key))need(same(actors.get(key),node),"one actual actor per complete public transcript");else actors.set(key,node);
  }
  need(it.payload_manifest_sha256===digest(tr.payloads)&&it.payload_bytes===tr.payloads.reduce((n,x)=>n+x.bytes,0),"complete descriptor digest and retained byte accounting");
  for(let j=0;j<tr.payloads.length;j++){
   const p=tr.payloads[j],m=p.mode;
   need(Number.isInteger(m)&&m>=0&&m<4&&Number.isInteger(p.bytes)&&p.bytes>0&&/^[0-9a-f]{64}$/.test(p.sha256)&&((m===0&&p.bytes<=63)||(m!==0&&p.bytes===[0,3172,32044,12616][m])),"canonical actual selected payload descriptor");
   need(j<4?p.mode===j&&p.head_f32_sha256===null:/^[0-9a-f]{64}$/.test(p.head_f32_sha256),"original input versus emitted head descriptor");
   if(j<4){
    const ext=["text.txt","image.png","audio.wav","video.avi"][j],f=files.get("originals/packets/"+String(r.index).padStart(2,"0")+"/inputs."+ext);
    need(f&&p.bytes===f.bytes&&p.sha256===f.sha256,"whole original input payload binding");
   }
  }
  let next=4,heads=0,changed=0;const payloadQuality=new Map();
  for(let j=0;j<73;j++){
   const v=tr.leaves[j],ids=v.payload_ids,depth=j===0?0:(j-1)%9===0?1:2;
   need(ids.length===4&&ids.every((id,m)=>Number.isInteger(id)&&id>=0&&id<tr.payloads.length&&tr.payloads[id].mode===m),"complete selected references with correct modality");
   need(same(v.quality,it.leaf_quality[j])&&v.depth===depth,"actual compact versus full leaf qualities");
   finite16(v.terminal_state_f32_hex,false);
   for(let m=0;m<4;m++){
    const id=ids[m];if(payloadQuality.has(id))need(same(payloadQuality.get(id),v.quality[m]),"same referenced payload has same actual quality");
    else payloadQuality.set(id,v.quality[m]);
   }
   let path=["STOP"];
   if(j===0)need(same(ids,[0,1,2,3]),"exact original root portfolio");
   else{
    const branch=Math.floor((j-1)/9),pos=(j-1)%9,a=branch>>1,sigma=branch%2?1:-1,selected=depth===1?a:Math.floor((pos-1)/2);
    path=depth===1?[a,sigma,"STOP"]:[a,sigma,selected,(pos-1)%2?1:-1];
    const prev=tr.leaves[depth===1?0:1+9*branch].payload_ids,event=tr.events[j-1],usesHead=route!=="identity"&&(route!=="numeric_identity_text_head"||selected===0);
    need(event.selected_mode===selected&&event.before===prev[selected]&&event.after===ids[selected]&&ids.every((id,m)=>m===selected||id===prev[m]),"selected-only commit; all unselected references preserved");
    need(event.head_attempted===usesHead,"alpha0 precedes all head/emit/decode work");
    if(usesHead){
     need(ids[selected]===next++&&event.route===(selected===0?"original-utf8-head":ROUTES[route].kind)&&same(event.alpha,selected===0?null:ROUTES[route].alpha),"one sequential actual selected emission");
     heads++;
    }else need(ids[selected]===prev[selected]&&event.route==="original-bytes-identity","exact original-byte identity by reference");
    if(tr.payloads[ids[selected]].sha256!==tr.payloads[prev[selected]].sha256)changed++;
   }
   const fee=R([10,25,39][depth],64),net=sub(t.joint[j],fee),phi=E.rounded32(net),mass=mul(t.masses.legacy_hamilton16[j],R(1024));
   need(same(v.path,path)&&eq(F(v.fee),fee)&&eq(F(v.reward),net)&&eq(F(v.phi),phi)&&mass[1]===1n&&BigInt(v.count)===mass[0],"full physical path and original exact fee/Q32/mass");
   if(route==="identity")need(same(ids,[0,1,2,3])&&same(v.quality,it.leaf_quality[0]),"all-four exact restoration identity");
   if(route==="numeric_identity_text_head")need(same(ids.slice(1),[1,2,3])&&same(v.quality.slice(1),it.leaf_quality[0].slice(1)),"all numerical raw-byte identities");
  }
  const reuse=tr.reuse;
  need(next===per.decode&&heads===per.head&&same(it.reuse,reuse)&&reuse.unselected_payload_references===216&&reuse.selected_exact_byte_references===72-heads&&reuse.selected_emissions===heads&&reuse.selected_bytes_changed===changed&&Number.isInteger(reuse.selected_decoded_changed)&&reuse.selected_decoded_changed>=0&&reuse.selected_decoded_changed<=changed,"complete actual reuse and emission accounting");
  totalHeads+=heads;totalChanged+=changed;contextSummary.push({video_id:E.IDS[c],payloads:per.decode,heads,selected_bytes_changed:changed,controls_distinct:localControl});
 }
 const grouping={root_classes:roots.size,child_classes:children.size,physical_child_branches:64,physical_leaves:584,alias_branches_retained:64-children.size,class_sizes:Array.from({length:children.size},(_,i)=>trees.reduce((n,t)=>n+t.item.child_classes.filter(x=>x===i).length,0))};
 need(grouping.root_classes===8&&grouping.child_classes>=32&&grouping.child_classes<=64&&grouping.class_sizes.reduce((a,b)=>a+b,0)===64,"all physical branches retained in actual finite public partition");
 if(route==="identity")need(children.size===32&&grouping.class_sizes.every(x=>x===2),"identity keeps both latent innovation branches in each public class");
 if(route==="numeric_identity_text_head")need(children.size<=40,"only text commits may distinguish outcomes");
 return{grouping,controls_distinct:controls,emitted_payloads:totalHeads,selected_bytes_changed:totalChanged,contexts:contextSummary,full_generated_media_independently_decoded:false};
}
function summary(assessment){
 return{eligible:assessment.eligible,domain_failure_count:assessment.domain_failures.length,all96_raw_restoration_floors_pass:assessment.all96_raw_restoration_floors_pass,all_control_states_distinct_at_every_node:assessment.all_control_states_distinct_at_every_node,fee_profile:assessment.fee_profile,profiles:Object.fromEntries(Object.entries(assessment.laws).map(([law,row])=>[law,Object.fromEntries(Object.entries(row.profiles).map(([arm,v])=>[arm,v.available?{available:true,interval:v.interval}:{available:false}]))])),whole_assessment_sha256:digest(assessment)};
}
function paired(current,reference){
 need(current.length===reference.length&&current.length===3,"full paired fixed price families");
 return current.map((row,n)=>{
  const old=reference[n],a=row.assessment,b=old.assessment,quality=[],objectives={};need(same(row.scale,old.scale),"same fixed preference price");
  for(const law of E.L){
   const aa=a.laws[law],bb=b.laws[law];
   for(let j=0;j<32;j++){
    const q=aa.quality[j],p=bb.quality[j];
    need(q.context===p.context&&q.mode===p.mode&&same(q.raw_input_floor,p.raw_input_floor),"same original paired raw floor");
    quality.push({law,context:q.context,mode:q.mode,expected_delta:P(sub(F(q.expected),F(p.expected))),new_passed:q.passed,reference_passed:p.passed});
   }
   objectives[law]={};for(const arm of E.ARMS){
    const v=aa.profiles[arm],u=bb.profiles[arm],available=v.available&&u.available;
    objectives[law][arm]={both_available:available,new_minus_reference_interval:available?[P(sub(F(v.interval[0]),F(u.interval[1]))),P(sub(F(v.interval[1]),F(u.interval[0])))]:null};
   }
  }
  return{scale:row.scale,quality,global_objectives:objectives,new_eligible:a.eligible,reference_eligible:b.eligible};
 });
}
function assess(trees,scalePair){
 const result=E.assess(trees,scalePair);
 for(const row of Object.values(result.laws))for(const profile of Object.values(row.profiles)){
  if(profile.available===false)profile.no_clipping_or_partial_average=true;
 }
 return result;
}
function deficits(assessment){
 let worst=Z,squared=Z;const rows=[];
 for(const law of E.L)for(const row of assessment.laws[law].quality){
  const d=sub(F(row.raw_input_floor),F(row.expected)),value=cmp(d,Z)>0?d:Z;
  if(cmp(value,worst)>0)worst=value;squared=add(squared,mul(value,value));
  rows.push({law,context:row.context,mode:row.mode,deficit:P(value)});
 }
 need(rows.length===96,"all original diagnostic quality deficits");
 return{scale:"one for every normalized modality quality",maximum_deficit:P(worst),sum_squared_deficits:P(squared),rows,role:"diagnostic only; no new optimization or changed J1 acceptance"};
}
return{E,counts,compact,verifyAudit,summary,paired,assess,deficits,ROUTES,math_body_unchanged:true,only_change:"terminal return export of existing Z/O/sum/laws/leafLaw; all mathematical function bodies byte-identical"};
}

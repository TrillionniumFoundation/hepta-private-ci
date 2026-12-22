function checkR2ReceiverSource(x,I){
"use strict";
const checks=[],need=(v,m)=>{if(!v)throw Error(m);checks.push(m);};
const pins={old:"3ff818391fec5f842a5db54d2484d20f5a841c8e",receiver:"61b0a4deac3cb46620f6f356b550309da41e8d8c",
delta:"f7c5b878abc7d2f21364fbcfeb3e6dc7ab4371a4",math:"bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f",
gzip:"38b13cb405c5ef89e08c58ea056c236280edb3ea",adapter:"e21913fd7b3bda0849385da1a3660c43765e6242",
builder:"cb53ab07e1841395f22fa409b287ccd862731cfd",baseline:"f6369df72af75df37b546231dcde1adfcc1a4321",
binary:"eb086125e40e7045467358b97ab12c443529d975"};
for(const[n,p]of Object.entries(pins))need(I.pinText(x[n]).git_blob===p,"whole "+n);
const edits=JSON.parse(x.delta).edits;let s=x.old;
need(edits.length===55,"complete finite adaptation deltas");
for(let j=0;j<edits.length;j++){const e=edits[j],count=s.split(e.before).length-1;
need(count===(e.all?e.count:1),"exact receiver edit occurrences "+j);
s=e.all?s.split(e.before).join(e.after):s.replace(e.before,e.after);}
need(s===x.receiver,"entire new actual receiver exact reconstruction");
const part=(body,a,b)=>{const i=body.indexOf(a),j=body.indexOf(b,i+1);if(i<0||j<0)throw Error("helper boundaries");return body.slice(i,j);};
for(const[a,b]of[["function binary64(","function ascii("],["function ascii(","function pinBytes("],
["function pinBytes(","function p3("],["function p3(","const actual="],["function sphere(","const originalSphere="],
["function summary(","const family=[]"]])need(part(x.old,a,b)===part(x.receiver,a,b),"unchanged helper "+a);
need(typeof eval("("+x.receiver+")")==="function","valid pure JS receiver syntax only");
for(const text of[
'launch.reused===false','s.output_complete&&s.output_durable','same(outer.retained_output_files,manifest.files)',
'same(command.argv,[cfg.python.requested,"-I","-B"','resources.schema==="hepta-rog-private-process-resource-v1"',
'outer.staged_postimage_count===(isStep?26:25)',
'inner.logical_eligible===eligible&&outer.logical_eligible===eligible&&hf.logical_eligible===eligible',
'eligible=family.every(row=>row.assessment.eligible)',
'accepted=eligible&&improvement!==null&&cmp(improvement,R(1,1n<<32n))>0&&mediaImproved',
'step.actual_all_three_prices_eligible===eligible','NO_STRICT_GROSS_MEDIA_IMPROVEMENT',
'new_R2_full_media_cold_verified:false','new_encoder_VJP_calls===0',
'dual.floating_gap_is_estimated_only===true','candidateSphere.inside'
])need(x.receiver.includes(text),"retained actual/negative scope "+text);
const J=eval("("+x.adapter+")")(I,x.math),E=J.E,{same,R,F,P,sub,cmp}=E;
const B=new Function(x.binary)(),current=B.b64decode(x.currentBase64),actualPin=B.pinBytes(current);
need(actualPin.git_blob==="6e23126d078e4eadb22154bd8598bcd25d83f877","whole actual common checkpoint used only for JS byte tests");
const originalSphere=JSON.parse(x.baseline).whole_original_sphere,pinBytes=a=>B.pinBytes(a);
const audio=eval("("+part(x.receiver,"function verifySharedAudioBytes(","const candidate=").trim()+")");
const shapes=[["adapter_w",12288],["adapter_b",16],["flow1_w",1408],["flow1_b",32],["flow2_w",512],["flow2_b",16],["policy_w",110],["policy_b",5]];
for(let m=0;m<4;m++)for(const k of["w","b"])shapes.push(["head"+m+"_"+k,[16448,3072,16000,12288][m]*(k==="w"?16:1)]);
const proposal={changed_words_by_parameter:Object.fromEntries(shapes.map(([n])=>[n,0])),checkpoint_sha256:actualPin.sha256,
proposal_created:false,all827123_shared_words_included:true,new_parameters:0,trust_radius:1/256,F64_direction_l2:0,
F32_only_after_subspace_update:true,all_nonaudio_and_outside_support_parameters_frozen:true,radial_whole_parameter_projection_performed:false};
const identity=audio(current,current,proposal);
need(identity.shared_subspace_words===136000&&Object.values(identity.changed_words_by_parameter).every(x=>x===0),"synthetic identity subspace case, not an R2 model output");
let offset=0;for(const[n,count]of shapes){if(n==="head2_w")break;offset+=count;}
const allowed=new Uint8Array(current);allowed[4*(offset+4000*16)]^=1;
const p={...proposal,changed_words_by_parameter:{...proposal.changed_words_by_parameter,head2_w:1},checkpoint_sha256:pinBytes(allowed).sha256,proposal_created:true};
need(audio(allowed,current,p).changed_words_by_parameter.head2_w===1,"one synthetic allowed-coordinate mutation; no native or feasibility claim");
for(const[index,name]of[[0,"nonaudio"],[4*offset,"outside damage support"]]){
const bytes=new Uint8Array(current);bytes[index]^=1;let rejected=false;
try{audio(bytes,current,{...proposal,checkpoint_sha256:pinBytes(bytes).sha256,proposal_created:true});}catch(_){rejected=true;}
need(rejected,"synthetic forbidden parameter change rejected: "+name);
}
return{schema:"hepta.r2.actual-receiver-source-check.v1",passed:true,checks:checks.length,check_names:checks,
input_pins:Object.fromEntries(Object.entries(pins).map(([n])=>[n,I.pinText(x[n])])),current:actualPin,
unchanged_mathematical_primitives:true,whole_R2_actual_record_replayed:false,synthetic_byte_cases_only:true,
native_compile:false,model_calls:0,H_calls:0,refs_changed:0};
}

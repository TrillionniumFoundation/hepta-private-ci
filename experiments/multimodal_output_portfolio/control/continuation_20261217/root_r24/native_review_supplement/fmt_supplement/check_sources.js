function checkR24SupplementFmtSources(input,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
const pin=s=>I.pinText(s),p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const pins={donorCarrier:"96cb250a615d43585b576a12707456b4492a0852",donorReceiver:"8c68314d005ea0bb88ab3183b4d2d31afb81d4ac",templateRequest:"bf32d31258c6a5e087a745f1e99d70d4d5fc5cca",contextEvidence:"1b93c23f57c7b0fa5c949851fa226fa84b8aabdc",carrier:"86a08a80bfc7ce872256da4db00d8616c6ef2a50",builder:"1c016fe6cb735aa45813bd2d046b396513b6d580",receiver:"5b80fb36f2310eb5dded97074e579131cdd139b0"};
for(const[k,h]of Object.entries(pins))need(pin(input[k]).git_blob===h,"whole fixed source "+k);
function inverse(candidate,raw,donor){
 let text=candidate;const deltas=JSON.parse(raw);
 for(const d of deltas.slice().reverse()){
  if(d.after===""){need(d.before==='SOURCE_LIST_GIT = "dbc83fdc468f72f78d295efcaab6ad5768347903"\n',"only deleted old list constant");text=text.replace("SOURCE_PREFIX = ",d.before+"SOURCE_PREFIX = ");}
  else{need(text.split(d.after).length===2,"unique exact inverse");text=text.replace(d.after,d.before);}
 }
 need(text===donor,"full donor reconstruction");
 return deltas.length;
}
const carrierDeltaCount=inverse(input.carrier,input.carrierDeltas,input.donorCarrier),receiverDeltaCount=inverse(input.receiver,input.receiverDeltas,input.donorReceiver);
function py(src,name){
 const lines=src.split("\n"),a=lines.findIndex(x=>x.startsWith("def "+name+"("));need(a>=0,"actual Python function");
 let b=a+1;while(b<lines.length&&(lines[b].trim()===""||/^[ \t]/.test(lines[b])))b++;
 return lines.slice(a,b).join("\n").trimEnd();
}
for(const name of ["need","pin","expected","canonical","remaining","file_pin","read_regular","verify","write_new","tool_state","child_limits","memory_observation","capture","git","changed_paths","retain_formatted_sources"])
 need(py(input.carrier,name)===py(input.donorCarrier,name),"unchanged actual function "+name);
need(!input.carrier.includes("SOURCE_LIST_GIT")&&!input.carrier.includes("1690465")&&!input.carrier.includes("== 138"),"no final-list or count constant cycle");
need(input.carrier.includes('pin(raw_input)["sha256"] == sys.argv[1]')&&input.carrier.includes('pin(actual_carrier) == expected(cfg["carrier_source"])'),"actual input and source binding remain");
need(input.carrier.includes('time.monotonic() - START <= PUBLICATION_SECONDS, "deadline after publication"'),"final successful publication deadline remains");
const freeze=new Function(input.builder+";return freezeR24SupplementFmt;")();
const makeReceiver=new Function(input.receiver+";return makeR24SupplementFmtReceiver;")();
const original=JSON.parse(input.templateRequest),oldContext=JSON.parse(input.contextEvidence);
const prefix="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/supplemental_fmt_source_fixture/";
const definitions=[["CARRIER.py",input.carrier],["packet_builder.js",input.builder],["receiver.js",input.receiver]];
const files=definitions.map(([name,body])=>({path:prefix+name,...pin(body),role:"Explicit synthetic source-package fixture; no native result"}));
const sourceList=JSON.stringify({schema:"hepta.R24.source-format-input-list.v1",repository:"TrillionniumFoundation/hepta-private-ci",publication_parent:oldContext.publication_parent,files,count:files.length,total_bytes:files.reduce((n,r)=>n+r.bytes,0)})+"\n";
const context=JSON.stringify({schema:"hepta.R24.synthetic-format-context.v1",publication_parent:oldContext.publication_parent,source_list:pin(sourceList),original_complete_tree_responses:oldContext.original_complete_tree_responses,scope:"Synthetic binding fixture, not a newly observed native source tree."})+"\n";
const fInput={templateRequest:input.templateRequest,carrier:input.carrier,sourceList,contextEvidence:context,batchId:"source-fixture-only",partitions:[files.map(r=>r.path)],contents:Object.fromEntries(definitions.map(([name,body])=>[pin(body).git_blob,body]))};
const packet=freeze(fInput,I);need(packet.requests.length===1&&packet.inputs.length===1,"single synthetic part");
const request=JSON.parse(packet.requests[0].content),cfg=JSON.parse(request.stdin),binding=packet.receiver_binding;
need(eq(cfg.files.map(r=>p(r)),files.map(p))&&cfg.files[0].content===request.args[3],"carrier includes its own exact source without circular list constant");
need(eq(cfg.partitions,[files.map(r=>r.path)])&&eq(cfg.support,JSON.parse(original.stdin).support)&&eq(cfg.tools,JSON.parse(original.stdin).tools),"same whole support/tools, complete synthetic partition");
for(const key of ["host","executable","cwd","env","cpu_quota_percent","memory_max_bytes","nice","timeout_seconds"])need(eq(request[key],original[key]),"unchanged actual request setting "+key);
need(eq(cfg.limits,JSON.parse(original.stdin).limits)&&pin(request.stdin).bytes<=1024*1024&&request.args[4]===pin(request.stdin).sha256,"same caps and exact full stdin hash");
need(eq(binding.counts,[3])&&eq(binding.selected,[0])&&binding.total_count===3&&binding.total_bytes===files.reduce((n,r)=>n+r.bytes,0),"derived exact count and selector metadata");
const receiver=makeReceiver(I,binding),result="{}\n",manifest=JSON.stringify({schema:"hepta.R24.supplemental.fmt-manifest.v1",batch_id:fInput.batchId,part:0,files:[{path:"RESULT.json",...pin(result)}],output_total_bytes:pin(result).bytes})+"\n";
const planInput={request:packet.requests[0].content,result,manifest};
const plan=receiver.plan(planInput);need(plan.missing_unique.length===0&&plan.declared_files===1&&plan.source_gate.includes("does not accept"),"synthetic reception plan is not acceptance");
let refused=false;try{receiver.verify(planInput);}catch(e){refused=/whole original H launch/.test(String(e));}need(refused,"no native acceptance from synthetic planning data");
const rejects=[];
function negative(name,edit){const bad=JSON.parse(JSON.stringify(fInput));edit(bad);let failed=false;try{freeze(bad,I);}catch{failed=true;}need(failed,"reject "+name);rejects.push(name);}
negative("missing partition source",x=>x.partitions[0].pop());
negative("duplicate partition source",x=>x.partitions[0].push(x.partitions[0][0]));
negative("reordered partition source",x=>x.partitions[0].reverse());
negative("changed source body",x=>x.contents[files[0].git_blob]+=" ");
negative("changed carrier",x=>x.carrier+=" ");
negative("unsafe root identifier",x=>x.batchId="../existing");
negative("changed H profile",x=>{const r=JSON.parse(x.templateRequest);r.memory_max_bytes*=2;x.templateRequest=JSON.stringify(r);});
negative("different publication parent",x=>{const c=JSON.parse(x.contextEvidence);c.publication_parent="0".repeat(40);x.contextEvidence=JSON.stringify(c);});
negative("wrong source-list identity in context",x=>{const c=JSON.parse(x.contextEvidence);c.source_list.git_blob="0".repeat(40);x.contextEvidence=JSON.stringify(c);});
return {schema:"hepta.R24.supplemental.fmt-source-review.v1",status:"PASS_SOURCE_BINDING_ONLY",inputs:Object.fromEntries(Object.keys(pins).concat(["carrierDeltas","receiverDeltas"]).map(k=>[k,pin(input[k])])),carrier_delta_count:carrierDeltaCount,receiver_delta_count:receiverDeltaCount,
 full_donor_reconstructed:true,unchanged_functions:16,synthetic_fixture:{source_list:pin(sourceList),context:pin(context),request:p(packet.requests[0]),input:p(packet.inputs[0]),self_listed_carrier:true,no_native_execution:true},synthetic_rejections:rejects,
 actual_supplemental_final_list_frozen:false,actual_supplemental_H_launched:false,actual_Python_compile_or_native_execution:false,original_limits_unchanged:true,checks};
}

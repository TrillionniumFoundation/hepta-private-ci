function checkReviewedResearchFmt03(t,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("fmt03 static: "+m);};
const pin=s=>I.pinText(s), clone=x=>JSON.parse(JSON.stringify(x));
const fixed={builderSource:"e413c2072d9c5a55331b50866f6a62c9ac753b91",priorContext:"cf9d3af2c1e562aa9193dcb3145e7fce141f2428",
 carrier:"86a08a80bfc7ce872256da4db00d8616c6ef2a50",genericBuilder:"1c016fe6cb735aa45813bd2d046b396513b6d580",
 receiver:"5b80fb36f2310eb5dded97074e579131cdd139b0",templateRequest:"bf32d31258c6a5e087a745f1e99d70d4d5fc5cca",
 priorRequest:"d5b99016bc7b1c61667d2bd06b44450c6054d23e",priorInput:"d975ff46af47c7083e6540ac02a20f5b11bc88de",
 priorAcceptance:"7532d6399e61f8983691179a85525413d7655da0"};
for(const[k,h]of Object.entries(fixed))need(typeof t[k]==="string" && pin(t[k]).git_blob===h,"full frozen input "+k);
const prior=JSON.parse(t.priorInput),ctx=JSON.parse(t.priorContext);
const prefix="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24";
const paths={root:"",experiments:"experiments",multimodal_output_portfolio:"experiments/multimodal_output_portfolio",
 control:"experiments/multimodal_output_portfolio/control",continuation:"experiments/multimodal_output_portfolio/control/continuation_20261217",
 root_r24:prefix,reference_head_rne:prefix+"/reference_head_rne",reference_head_rne_hia:prefix+"/reference_head_rne/hia",
 ".cargo":".cargo",scripts:"scripts","codex-rs":"codex-rs",native_review_supplement:prefix+"/native_review_supplement",
 fmt_supplement:prefix+"/native_review_supplement/fmt_supplement"};
const trees={};for(const r of ctx.original_complete_tree_responses){need(Object.hasOwn(paths,r.name),"known actual directory");trees[paths[r.name]]=r.raw;}
const a={carrier:t.carrier,builder:t.genericBuilder,receiver:t.receiver,templateRequest:t.templateRequest,
 priorRequest:t.priorRequest,priorInput:t.priorInput,priorAcceptance:t.priorAcceptance,rootCargoConfig:ctx.root_cargo_config.raw,
 sourceList:prior.source_list.content,contents:Object.fromEntries(prior.files.map(r=>[r.git_blob,r.content])),
 commit:ctx.complete_actual_commit.raw,trees,batchId:"r26-fmt03-static-check"};
const generic=eval("("+t.genericBuilder+")"),build=eval("("+t.builderSource+")");
const old=generic({templateRequest:a.templateRequest,carrier:a.carrier,sourceList:a.sourceList,contextEvidence:t.priorContext,
 batchId:prior.batch_id,partitions:prior.partitions,contents:a.contents},I);
need(old.inputs.length===1 && old.requests.length===1,"complete previous actual part");
need(old.inputs[0].content===t.priorInput && old.requests[0].content===t.priorRequest,"old INPUT and REQUEST whole reconstruction");
const b=build(a,I);
need(b.packet.inputs.length===1 && b.packet.receiver_binding.total_count===37 &&
 b.packet.receiver_binding.selected[0]===0 && b.default_selector_formats_these_Python_or_JS_sources===false,
 "fresh static-only former37 fixture");
need(b.packet.inputs[0].bytes<=1048576 && JSON.parse(b.packet.requests[0].content).stdin===b.packet.inputs[0].content,"whole fresh stdin identity");
const rejects=[];
function rejected(name,changed,fragment) {
 let message=null;try{build(changed,I);}catch(e){message=String(e.message);}
 need(typeof message==="string" && message.includes(fragment),"specified rejection "+name);rejects.push({name,message});
}
let v=clone(a);v.batchId=prior.batch_id;rejected("reuse prior actual root",v,"new batch cannot reuse prior actual root");
v=clone(a);let l=JSON.parse(v.sourceList);l.publication_parent="0".repeat(40);v.sourceList=JSON.stringify(l)+"\n";
rejected("wrong fixed parent",v,"list binds the supplied actual fixed commit");
v=clone(a);v.contents[prior.files[0].git_blob]+="\n";rejected("changed inline source",v,"whole source ");
v=clone(a);delete v.trees[prefix];rejected("missing actual source directory",v,"whole parent tree for ");
v=clone(a);let tree=JSON.parse(v.trees[""]);tree.tree.pop();v.trees[""]=JSON.stringify(tree)+"\n";
rejected("omitted immediate Git tree entry",v,"whole Merkle tree ");
v=clone(a);l=JSON.parse(v.sourceList);l.files[0].path=prefix+"/.git/fixture.js";v.sourceList=JSON.stringify(l)+"\n";
rejected("unsafe publication path",v,"unique reviewed research Python/JavaScript path");
v=clone(a);l=JSON.parse(v.sourceList);l.files[0].path=prefix+"/fixture.rs";v.sourceList=JSON.stringify(l)+"\n";
rejected("unreviewed Rust scope",v,"unique reviewed research Python/JavaScript path");
const payload="/*\n"+'λ"\\\n'.repeat(70000)+"*/\n",payloadPin=pin(payload);
const files=[0,1].map(i=>({path:prefix+"/_fmt03_partition_fixture/source"+i+".js",...payloadPin,
 role:"Synthetic UTF8/JSON-escape transport-boundary fixture; not a publication source or executable request"}));
const synthetic={schema:"hepta.R24.source-format-input-list.v1",repository:"TrillionniumFoundation/hepta-private-ci",
 publication_parent:JSON.parse(a.sourceList).publication_parent,files,count:2,total_bytes:2*payloadPin.bytes,
 scope:"Pure JS partition-boundary test. Never dispatch or publish as reviewed scientific code."};
const split=build({...a,sourceList:JSON.stringify(synthetic,null,2)+"\n",contents:{[payloadPin.git_blob]:payload},
 batchId:"r26-fmt03-split-static"},I);
need(split.packet.inputs.length===2 && split.packet.receiver_binding.counts.every(x=>x===1),"UTF8 escaped payload forces two bounded parts");
for(let i=0;i<2;i++){
 const ip=split.packet.inputs[i],request=JSON.parse(split.packet.requests[i].content),cfg=JSON.parse(ip.content);
 need(ip.bytes===I.utf8(ip.content).length && ip.bytes<=1048576 && request.stdin===ip.content,"exact UTF8 whole stdin cap "+i);
 need(cfg.files.length===1 && cfg.files[0].content===payload && cfg.part===i && cfg.partitions.length===2,"whole source not split or dropped "+i);
 need(request.memory_max_bytes===536870912 && request.cpu_quota_percent===100 && request.nice===15 &&
 request.timeout_seconds===100 && cfg.limits.work_seconds===80 && cfg.limits.publication_seconds===95,"original resource profile "+i);
}
const tooLarge="/*"+"x".repeat(1048576)+"*/\n",tooPin=pin(tooLarge),largeList=clone(synthetic);
largeList.files=[{path:prefix+"/_fmt03_partition_fixture/oversized.js",...tooPin,role:"Synthetic non-dispatch overflow fixture"}];
largeList.count=1;largeList.total_bytes=tooPin.bytes;
rejected("single source cannot fit original stdin",
 {...a,sourceList:JSON.stringify(largeList)+"\n",contents:{[tooPin.git_blob]:tooLarge},batchId:"r26-fmt03-large-static"},
 "one complete source cannot fit original stdin cap");
const reversed=Object.fromEntries(Object.entries(a.trees).reverse()),same=build({...a,trees:reversed},I);
need(same.context_evidence.content===b.context_evidence.content &&
 same.packet.requests[0].content===b.packet.requests[0].content,"independent fetch order cannot change context or request");
const R=eval("("+t.receiver+")")(I,split.packet.receiver_binding);
need(["plan","verify","verifyBatch"].every(k=>typeof R[k]==="function"),"unchanged actual receiver accepts frozen multipart binding");
return {schema:"hepta.reviewed-research-fmt-static-result.v1",passed:true,checks,full_inputs:Object.fromEntries(Object.keys(fixed).map(k=>[k,pin(t[k])])),
 old_actual_INPUT_REQUEST_recreated_whole:true,old_actual_job:"1a29ec3cb3b-d253-bc82",
 fixture_context_checks:b.context_result.checks,fixture_sources:37,fixture_default_selected:0,
 fixture_request:b.packet.requests.map(p=>({bytes:p.bytes,sha256:p.sha256,git_blob:p.git_blob})),
 multipart_UTF8_escape_fixture:{sources:2,parts:2,source:payloadPin,inputs:split.packet.inputs.map(p=>({bytes:p.bytes,sha256:p.sha256,git_blob:p.git_blob})),
 total_original_bytes:2*payloadPin.bytes,never_dispatch:true},
 rejected:rejects,tree_input_order_invariant:true,H_calls:0,native_calls:0,model_calls:0,
 actual_ROOT_batch03_frozen:false,
 clarification:"All new REQUESTs in this static result are non-dispatch test fixtures. Actual batch03 still needs ROOT's complete frozen source list and current fixed-commit trees.",
 refs_changed:false};
}

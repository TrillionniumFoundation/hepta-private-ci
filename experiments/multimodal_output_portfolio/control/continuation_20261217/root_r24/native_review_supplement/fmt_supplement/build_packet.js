function freezeR24SupplementFmt(input,I) {
"use strict";
const need=(v,m)=>{if(!v)throw Error(m);};
const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
const pin=s=>I.pinText(s), p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const PREFIX="experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/";
const DEP=PREFIX+"parameter_request_bounds/native_v3/actual/dependency_workspace/";
need(pin(input.templateRequest).git_blob==="bf32d31258c6a5e087a745f1e99d70d4d5fc5cca","whole actual donor request");
need(pin(input.carrier).git_blob==="86a08a80bfc7ce872256da4db00d8616c6ef2a50","exact generic carrier source");
const template=JSON.parse(input.templateRequest),base=JSON.parse(template.stdin),list=JSON.parse(input.sourceList);
need(list.schema==="hepta.R24.source-format-input-list.v1"&&list.repository==="TrillionniumFoundation/hepta-private-ci"&&Array.isArray(list.files)&&list.files.length>0&&list.count===list.files.length&&Number.isSafeInteger(list.total_bytes)&&list.total_bytes===list.files.reduce((n,r)=>n+r.bytes,0)&&/^[0-9a-f]{40}$/.test(list.publication_parent),"whole final source list");
need(typeof input.batchId==="string"&&/^[a-z0-9][a-z0-9-]{0,31}$/.test(input.batchId),"fresh bounded batch identity");
need(input.contents&&typeof input.contents==="object"&&!Array.isArray(input.contents),"whole final sources");
const rows=new Map();
for(const r of list.files){
 need(typeof r.path==="string"&&r.path.startsWith(PREFIX)&&!r.path.includes("\\")&&!/[\x00-\x1f\x7f]/.test(r.path)&&r.path.split("/").every(x=>x&&x!=="."&&x!==".."&&x!==".git")&&!rows.has(r.path),"ordinary unique fixed path");
 need(Number.isSafeInteger(r.bytes)&&r.bytes>=0&&r.bytes<=2*1024*1024&&typeof r.role==="string"&&/^[0-9a-f]{40}$/.test(r.git_blob)&&/^[0-9a-f]{64}$/.test(r.sha256),"complete bounded source pin");
 need(typeof input.contents[r.git_blob]==="string"&&eq(pin(input.contents[r.git_blob]),p(r)),"whole source content "+r.path);
 rows.set(r.path,r);
}
need(Array.isArray(input.partitions)&&input.partitions.length>=1&&input.partitions.length<=16&&input.partitions.every(x=>Array.isArray(x)&&x.length>=1&&x.length<=74&&x.every(p=>typeof p==="string")),"bounded frozen parts");
const flat=input.partitions.flat(),paths=list.files.map(r=>r.path);
need(flat.length===paths.length&&new Set(flat).size===paths.length&&eq([...flat].sort(),[...paths].sort()),"complete disjoint partition");
const parts=input.partitions.map(part=>list.files.filter(r=>part.includes(r.path)));
need(eq(parts.map(x=>x.map(r=>r.path)),input.partitions),"preserved original order within parts");
const context=JSON.parse(input.contextEvidence);
need(context.publication_parent===list.publication_parent&&eq(p(context.source_list),pin(input.sourceList)),"whole ROOT context record bound to final list and parent");
need(Array.isArray(context.original_complete_tree_responses)&&context.original_complete_tree_responses.length>0&&context.original_complete_tree_responses.every(x=>typeof x.raw==="string"&&JSON.parse(x.raw).truncated===false),"full bounded upstream context records, ROOT still reviews membership");
for(const part of parts){
 const present=new Set(part.map(r=>r.path));
 for(const row of part.filter(r=>r.path.endsWith(".rs"))){
  if(row.path.startsWith(DEP)){
   const suffix=row.path.slice(DEP.length).split("/");
   need(suffix[0]==="codex-rs"&&["hepta-types","hepta-plasticity"].includes(suffix[1]),"original supported dependency context");
   need(present.has(DEP+"codex-rs/"+suffix[1]+"/Cargo.toml")&&present.has(DEP+"codex-rs/Cargo.toml"),"actual adjacent context cannot be split from Rust");
  }else{
   const components=row.path.split("/");components.pop();
   while(components.length){need(!rows.has(components.join("/")+"/Cargo.toml"),"standalone publication source must not omit known Cargo context");components.pop();}
  }
 }
}
const inputs=[],requests=[],counts=parts.map(x=>x.length),bytes=parts.map(x=>x.reduce((n,r)=>n+r.bytes,0)),selected=parts.map(x=>x.filter(r=>r.path.endsWith(".rs")).length);
for(let part=0;part<parts.length;part++){
 const root="/home/qian-qi/HeptaRuntimeTasks/ndu-r24-fmt-supplement-"+input.batchId+"-part"+String(part).padStart(2,"0")+"-v1";
 const cfg={schema:"hepta.R24.supplemental.fmt-input.v1",batch_id:input.batchId,part,partitions:input.partitions,root,limits:base.limits,
  source_list:{...pin(input.sourceList),content:input.sourceList},files:parts[part].map(r=>({...r,content:input.contents[r.git_blob]})),
  support:base.support,tools:base.tools,formatter_uv:base.formatter_uv,carrier_source:pin(input.carrier),context_evidence:pin(input.contextEvidence),
  prior_tool_qualification:base.prior_tool_qualification,
  prior_formatter_qualification:{ROOT_batch:"f4d0a59f2350f89cc60579d701e6587ecd9351f2",independent_peer:"e01f7dc8215870f0eb8ef26360571114e35d1998"},
  closure:"Complete frozen disjoint supplemental parts; same resource limits, actual default selector, originals and all postimages retained. No semantic/model execution or automatic source replacement."};
 const stdin=JSON.stringify(cfg)+"\n",ip=pin(stdin);need(ip.bytes<=1024*1024,"whole original stdin cap");
 const request={...template,args:["-I","-B","-c",input.carrier,ip.sha256],stdin,idempotency_key:"ndu-r24-fmt-supplement-"+input.batchId+"-part"+String(part).padStart(2,"0")+"-v1-"+pin(input.carrier).sha256.slice(0,12)+"-"+ip.sha256.slice(0,12)};
 const text=JSON.stringify(request,null,2)+"\n";
 inputs.push({...ip,content:stdin});requests.push({...pin(text),content:text});
}
return {schema:"hepta.R24.supplemental.fmt-frozen-packet.v1",source_list:pin(input.sourceList),carrier:pin(input.carrier),context_evidence:pin(input.contextEvidence),batch_id:input.batchId,
 inputs,requests,receiver_binding:{schema:"hepta.R24.supplemental.fmt-receiver-binding.v1",batch_id:input.batchId,source_list:pin(input.sourceList),carrier:pin(input.carrier),
  inputs:inputs.map(p),requests:requests.map(p),counts,bytes,selected,total_count:paths.length,total_bytes:list.total_bytes},
 scope:"JSON preparation only. ROOT must independently review complete upstream tree membership/absence, frozen request, and perform the unique actual H call. No native execution, model calls, registry/ref changes or current-tool observation by this function."};
}

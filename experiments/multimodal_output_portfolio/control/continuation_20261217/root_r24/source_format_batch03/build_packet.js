function freezeReviewedResearchFmt03(input, I) {
"use strict";
let checks = 0;
const need = (v, m) => { checks++; if (!v) throw Error("reviewed research fmt: " + m); };
const pin = s => I.pinText(s);
const p3 = p => ({bytes:p.bytes, sha256:p.sha256, git_blob:p.git_blob});
const equalPin = (a,b) => a.bytes===b.bytes && a.sha256===b.sha256 && a.git_blob===b.git_blob;
const prefix = "experiments/multimodal_output_portfolio/control/continuation_20261217/root_r24/";
const fixed = {
 carrier:"86a08a80bfc7ce872256da4db00d8616c6ef2a50",
 builder:"1c016fe6cb735aa45813bd2d046b396513b6d580",
 receiver:"5b80fb36f2310eb5dded97074e579131cdd139b0",
 templateRequest:"bf32d31258c6a5e087a745f1e99d70d4d5fc5cca",
 priorRequest:"d5b99016bc7b1c61667d2bd06b44450c6054d23e",
 priorInput:"d975ff46af47c7083e6540ac02a20f5b11bc88de",
 priorAcceptance:"7532d6399e61f8983691179a85525413d7655da0",
 rootCargoConfig:"997a73ad9294548674ff7c9dd8f2b0fb8e38c00f"
};
for(const [key,git] of Object.entries(fixed))
 need(typeof input[key]==="string" && pin(input[key]).git_blob===git, "complete unchanged dependency "+key);
need(typeof input.batchId==="string" && /^[a-z0-9][a-z0-9-]{0,31}$/.test(input.batchId), "bounded explicit fresh batch id");
const priorRequest=JSON.parse(input.priorRequest), prior=JSON.parse(input.priorInput), actual=JSON.parse(input.priorAcceptance);
need(priorRequest.stdin===input.priorInput && priorRequest.args[3]===input.carrier, "whole prior actual request/input/carrier");
need(actual.all_required_fmt_completed===true && actual.source_paths===37 && actual.selected_rust_paths===0 &&
 actual.excluded_paths===37 && actual.new_semantic_or_neural_qualification===false &&
 actual.parts.length===1 && actual.parts[0].job_id==="1a29ec3cb3b-d253-bc82" &&
 equalPin(actual.parts[0].original_pins.request,pin(input.priorRequest)), "actual previous formatter qualification");
need(input.batchId!==prior.batch_id, "new batch cannot reuse prior actual root");
need(typeof input.sourceList==="string" && typeof input.commit==="string", "whole new list and fixed commit");
const list=JSON.parse(input.sourceList), commit=JSON.parse(input.commit);
need(list.schema==="hepta.R24.source-format-input-list.v1" && list.repository==="TrillionniumFoundation/hepta-private-ci" &&
 /^[0-9a-f]{40}$/.test(list.publication_parent) && list.publication_parent===commit.sha &&
 commit.tree && /^[0-9a-f]{40}$/.test(commit.tree.sha), "list binds the supplied actual fixed commit");
need(Array.isArray(list.files) && list.count===list.files.length && list.count>=1 && list.count<=1184 &&
 Number.isSafeInteger(list.total_bytes) && list.total_bytes===list.files.reduce((n,r)=>n+r.bytes,0), "complete finite list");
need(input.contents && typeof input.contents==="object" && !Array.isArray(input.contents), "whole new source map");
const safe = path => typeof path==="string" && path.length<=2048 && !path.startsWith("/") &&
 !/[\\\x00-\x1f\x7f]/.test(path) && path.split("/").every(x=>x && x!=="." && x!==".." && x!==".git");
const names=new Set();
for(const row of list.files) {
 need(safe(row.path) && row.path.startsWith(prefix) && /\.(py|js)$/.test(row.path) &&
 !names.has(row.path), "unique reviewed research Python/JavaScript path"); names.add(row.path);
 need(Number.isSafeInteger(row.bytes) && row.bytes>0 && row.bytes<=2*1024*1024 && typeof row.role==="string" &&
 /^[0-9a-f]{40}$/.test(row.git_blob) && /^[0-9a-f]{64}$/.test(row.sha256), "complete bounded source pin");
 need(typeof input.contents[row.git_blob]==="string" &&
 equalPin(pin(input.contents[row.git_blob]),row), "whole source "+row.path);
}
need(input.trees && typeof input.trees==="object" && !Array.isArray(input.trees), "complete directory-keyed shallow tree originals");
const directories=Object.keys(input.trees).sort();
need(directories.length>=4 && directories.length<=256 && directories.includes(""), "bounded current tree set");
const trees={}, used=new Set(), links=[];
const byteCompare=(a,b)=>{const x=I.utf8(a),y=I.utf8(b);for(let i=0;i<Math.min(x.length,y.length);i++)if(x[i]!==y[i])return x[i]-y[i];return x.length-y.length;};
function treeHash(entries) {
 need(Array.isArray(entries) && entries.length<=2000, "bounded whole immediate tree");
 const seen=new Set(), chunks=[];
 for(const e of entries.slice().sort((a,b)=>byteCompare(a.path+(a.type==="tree"?"/":""),b.path+(b.type==="tree"?"/":"")))) {
  need(typeof e.path==="string" && e.path.length>0 && !e.path.includes("/") && !e.path.includes("\0") &&
   !seen.has(e.path) && /^[0-9a-f]{40}$/.test(e.sha), "unique ordinary Git tree name"); seen.add(e.path);
  const modeType={"040000":"tree","100644":"blob","100755":"blob","120000":"blob","160000":"commit"};
  need(modeType[e.mode]===e.type, "actual Git entry mode/type");
  if(e.type==="blob")need(Number.isSafeInteger(e.size) && e.size>=0, "actual blob size");
  const a=I.utf8((e.mode==="040000"?"40000":e.mode)+" "+e.path+"\0");
  const b=Uint8Array.from(e.sha.match(/../g).map(x=>parseInt(x,16))), c=new Uint8Array(a.length+b.length);
  c.set(a);c.set(b,a.length);chunks.push(c);
 }
 const size=chunks.reduce((n,x)=>n+x.length,0), h=I.utf8("tree "+size+"\0"), raw=new Uint8Array(h.length+size);
 raw.set(h);let at=h.length;for(const x of chunks){raw.set(x,at);at+=x.length;}return I.sha1(raw);
}
let treeBytes=0;
for(const path of directories) {
 need((path==="" || safe(path)) && path.split("/").length<=32 && typeof input.trees[path]==="string", "ordinary context directory");
 const raw=input.trees[path];treeBytes+=I.utf8(raw).length;
 need(treeBytes<=4*1024*1024, "bounded whole tree response bytes");
 const t=JSON.parse(raw);
 need(t.truncated===false && /^[0-9a-f]{40}$/.test(t.sha) && treeHash(t.tree)===t.sha, "whole Merkle tree "+path);
 trees[path]=t;
}
need(trees[""].sha===commit.tree.sha, "complete root matches current commit");
for(const path of directories.filter(x=>x!=="")) {
 const slash=path.lastIndexOf("/"), parent=slash<0?"":path.slice(0,slash), name=path.slice(slash+1);
 need(trees[parent], "whole parent tree for "+path);
 const e=trees[parent].tree.find(x=>x.path===name);
 need(e && e.mode==="040000" && e.type==="tree" && e.sha===trees[path].sha, "current parent/child membership "+path);
 links.push({parent,name,child:path,sha:e.sha});
}
const configNames=["Cargo.toml","rustfmt.toml",".rustfmt.toml","rust-toolchain","rust-toolchain.toml","pyproject.toml","ruff.toml",".ruff.toml"];
const checkedAncestors=new Map();
function sourceDirectory(path) {
 need(trees[path], "missing complete source ancestor "+path);
 if(!checkedAncestors.has(path)) {
  const t=trees[path], configs=t.tree.filter(x=>configNames.includes(x.path)), agents=t.tree.filter(x=>x.path==="AGENTS.md");
  need(configs.length===0, "new ancestor config needs separate reviewed formatter context "+path);
  need(agents.length===(path===""?1:0), "new nested AGENTS needs separate reviewed context "+path);
  if(path==="")need(agents[0].sha==="faa57cc0db48123e1011f1eb47692cd3bbbcfc3a", "unchanged root instructions");
  checkedAncestors.set(path,{path,tree:t.sha,absent_config_names:configNames.slice(),agents:agents.map(x=>({name:x.path,git_blob:x.sha}))});
 }
 used.add(path);return trees[path];
}
const sourceRecords=[];
for(const row of list.files) {
 const parts=row.path.split("/");let directory="",firstMissing=null,existing=null;
 for(let i=0;i<parts.length;i++) {
  const t=sourceDirectory(directory), e=t.tree.find(x=>x.path===parts[i]);
  if(!e){firstMissing=directory?directory+"/"+parts[i]:parts[i];break;}
  if(i===parts.length-1) {
   need(e.type==="blob" && ["100644","100755"].includes(e.mode) && e.sha===row.git_blob && e.size===row.bytes,
    "existing leaf differs: reviewed update needs a separate explicit preimage contract "+row.path);
   existing={mode:e.mode,git_blob:e.sha,bytes:e.size};
  } else {
   need(e.type==="tree" && e.mode==="040000", "source ancestor must be an ordinary directory");
   directory=directory?directory+"/"+parts[i]:parts[i];
  }
 }
 need(firstMissing!==null || existing!==null, "complete path decision");
 sourceRecords.push({path:row.path,...p3(row),status:firstMissing?"absent":"identical_existing",first_missing:firstMissing,existing});
}
const support=prior.support.map(row=>{
 const slash=row.path.lastIndexOf("/"),parent=slash<0?"":row.path.slice(0,slash),name=row.path.slice(slash+1);
 need(trees[parent], "whole formatter support parent "+parent);
 const e=trees[parent].tree.find(x=>x.path===name);
 need(e && e.type==="blob" && e.mode==="100644" && e.sha===row.git_blob && e.size===row.bytes &&
 equalPin(pin(row.content),row), "same full formatter support at new parent "+row.path);
 used.add(parent);return {path:row.path,...p3(row)};
});
need(trees[".cargo"] && trees[".cargo"].tree.length===1 && trees[".cargo"].tree[0].path==="config.toml" &&
 trees[".cargo"].tree[0].sha===fixed.rootCargoConfig, "unchanged narrow root Cargo context");
used.add(".cargo");
const format=prior.support.find(x=>x.path==="scripts/format.py").content;
need(format.includes('(("sdk/python",), python_sdk_formatter_group)') &&
 format.includes('(("scripts", ".github"), python_scripts_formatter_group)') &&
 format.includes('selected = {path for path in paths if path.endswith(".rs")}'), "actual default source selector");
const contextResult={schema:"hepta.reviewed-research-fmt-context.v1",passed:true,publication_parent:list.publication_parent,
 root_tree:commit.tree.sha,whole_shallow_trees:directories.length,links,
 source_ancestors:[...checkedAncestors.values()],source_records:sourceRecords,support,
 source_count:list.count,source_bytes:list.total_bytes,
 expected_default_selected_paths:[],expected_default_excluded_paths:list.files.map(r=>r.path),
 new_semantic_or_neural_qualification:false,checks};
const context={
 schema:"hepta.R24.supplemental-actual-source-context.v1",publication_parent:list.publication_parent,
 source_list:pin(input.sourceList),complete_actual_commit:{raw:input.commit,pin:pin(input.commit)},
 original_complete_tree_responses:directories.map(path=>({name:path||"root",raw:input.trees[path],pin:pin(input.trees[path])})),
 root_cargo_config:{raw:input.rootCargoConfig,pin:pin(input.rootCargoConfig)},
 formatter_source:{git_blob:"4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb"},
 context_result:contextResult,prior_actual_acceptance:pin(input.priorAcceptance),
 truth_boundary:"Actual default just fmt is required. These experiments Python/JS paths are excluded by its selector. No language-format, semantic, native-model, or repository-wide qualification is inferred."
};
const contextText=JSON.stringify(context,null,2)+"\n";
const freeze=eval("("+input.builder+")");
let partitions=input.partitions;
if(partitions===undefined) {
 const dummy=JSON.parse(input.priorInput);
 Object.assign(dummy,{batch_id:input.batchId,part:15,
  root:"/home/qian-qi/HeptaRuntimeTasks/ndu-r24-fmt-supplement-"+input.batchId+"-part15-v1",
  partitions:Array.from({length:16},(_,i)=>i===0?list.files.map(r=>r.path):[]),
  source_list:{...pin(input.sourceList),content:input.sourceList},files:[],context_evidence:pin(contextText)});
 const overhead=I.utf8(JSON.stringify(dummy)+"\n").length+512;
 need(overhead<1024*1024, "whole list and context metadata fit original stdin bound");
 partitions=[];let part=[],bytes=overhead;
 for(const row of list.files) {
  const weight=I.utf8(JSON.stringify({...row,content:input.contents[row.git_blob]})).length+1;
  need(overhead+weight<=1024*1024, "one complete source cannot fit original stdin cap "+row.path);
  if(part.length===74 || bytes+weight>1024*1024){partitions.push(part);part=[];bytes=overhead;}
  part.push(row.path);bytes+=weight;
 }
 if(part.length)partitions.push(part);
 need(partitions.length<=16, "at most original sixteen bounded parts");
}
const packet=freeze({templateRequest:input.templateRequest,carrier:input.carrier,sourceList:input.sourceList,
 contextEvidence:contextText,batchId:input.batchId,partitions,contents:input.contents},I);
need(packet.inputs.every(x=>x.bytes<=1048576) && packet.receiver_binding.selected.every(x=>x===0),
 "actual frozen packet meets unchanged byte limit and excludes all language targets");
return {schema:"hepta.reviewed-research-fmt-prepared.v1",
 context_result:contextResult,context_evidence:{...pin(contextText),content:contextText},packet,
 fresh_root_still_requires_actual_native_confirmation:true,
 no_H_calls:true,no_native_or_model_execution:true,no_ref_mutation:true,
 default_selector_formats_these_Python_or_JS_sources:false};
}

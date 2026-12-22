// B66 fixed-snapshot audit verifier. Pure JS; no filesystem, network or repository execution.
// pinText is supplied from normal Git helper 1fbd35d69d8e24fd9fa5d09de2212a68bf77990a.
function verifyB66(input,pinText) {
 const checks=[];
 function need(name,ok){checks.push({name,pass:!!ok});if(!ok)throw Error(name);}
 const {scope,readset,index,b65,docs,codes,sources}=input;
 need("fixed_commit",scope.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&readset.source_commit===scope.source_commit);
 need("fixed_tree",scope.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2"&&readset.source_tree===scope.source_tree);
 need("scope_count",scope.files.length===50&&readset.files.length===50);
 need("unique_paths_blobs",new Set(scope.files.map(x=>x.path)).size===50&&new Set(scope.files.map(x=>x.git_blob)).size===50);
 need("exact_readset",JSON.stringify(scope.files.map(x=>x.path).sort())===JSON.stringify(readset.files.map(x=>x.path).sort()));
 need("984005_bytes",scope.files.reduce((n,x)=>n+x.bytes,0)===984005);
 need("21809_lines",readset.files.reduce((n,x)=>n+x.line_count,0)===21809);
 need("no_formal_overlap",scope.files.every(x=>!index.current_reviewed_files.some(y=>x.path===y.path)));
 need("no_B65_overlap",scope.files.every(x=>!b65.files.some(y=>x.path===y.path)));
 const parentByPath=new Map(docs.selected_direct_parents.map(x=>[x.path,x.response]));
 for(const f of scope.files) {
   const r=readset.files.find(x=>x.path===f.path),body=sources[f.path],pin=pinText(body);
   need("full_git_blob:"+f.path,pin.git_blob===f.git_blob&&pin.git_blob===r.git_blob);
   need("full_bytes_sha256:"+f.path,pin.bytes===f.bytes&&pin.bytes===r.bytes&&pin.sha256===r.sha256);
   need("semantic_read:"+f.path,r.semantic_read_complete===true&&r.native_execution===0&&r.new_coverage_awarded===0);
   const covered=new Set(r.read_ranges.flatMap(([a,b])=>Array.from({length:b-a+1},(_,i)=>a+i)));
   need("whole_range:"+f.path,Array.from({length:r.line_count},(_,i)=>i+1).every(x=>covered.has(x)));
   const t=parentByPath.get(f.tree_path),e=t.tree.find(x=>x.path===f.path.slice(f.tree_path.length+1));
   need("direct_tree:"+f.path,t.sha===f.tree_sha&&t.truncated===false&&e.sha===f.git_blob&&e.size===f.bytes&&e.type==="blob");
 }
 function lookup(p){
   if(p.startsWith("codex-rs/")) {
     const parts=p.split("/");
     if(parts.length===2)return codes.codex_rs_tree.tree.find(x=>x.path===parts[1]);
     const t=codes.recursive_subtrees.find(x=>x.path==="codex-rs/"+parts[1]);
     return t&&t.response.tree.find(x=>x.path===parts.slice(2).join("/"));
   }
   for(const [base,t] of [["docs/modules/",docs.modules_tree],["docs/architecture/",docs.architecture_tree],["docs/contracts/",docs.contracts_tree],["scripts/",codes.scripts_tree],["qualification/",codes.qualification_tree]])
      if(p.startsWith(base))return t.tree.find(x=>x.path===p.slice(base.length));
   return undefined;
 }
 const sourceObjects=[],operationPins=[];
 for(const f of scope.files.filter(x=>x.path.endsWith("/IMPLEMENTATION_MAP.json"))){
   const m=JSON.parse(sources[f.path]);
   for(const e of m.sourceObjects||[]){
     const t=lookup(e.path);need("source_path_resolved:"+f.path+":"+e.path,!!t);
     sourceObjects.push({map:f.path,path:e.path,declared:e.object,actual:t.sha,match:e.object===t.sha});
   }
   for(const e of m.operations||[])if(e.sourceBlob){
     const t=lookup(e.sourcePath);need("operation_path_resolved:"+f.path+":"+e.operation,!!t);
     operationPins.push({map:f.path,operation:e.operation,path:e.sourcePath,declared:e.sourceBlob,actual:t.sha,match:e.sourceBlob===t.sha,mode:m.mappingSourceIdentityMode||"path_only"});
   }
 }
 need("279_sourceObjects",sourceObjects.length===279);
 need("34_stale_sourceObjects",sourceObjects.filter(x=>!x.match).length===34);
 need("12_stale_sourceObject_maps",new Set(sourceObjects.filter(x=>!x.match).map(x=>x.map)).size===12);
 need("60_operation_pins",operationPins.length===60);
 need("40_stale_operation_pins",operationPins.filter(x=>!x.match).length===40);
 need("4_stale_operation_maps",new Set(operationPins.filter(x=>!x.match).map(x=>x.map)).size===4);
 need("stale_operation_mode_path_only",operationPins.filter(x=>!x.match).every(x=>x.mode==="path_only"));
 const m=JSON.parse(sources["docs/modules/learning.plasticity/IMPLEMENTATION_MAP.json"]);
 const c=JSON.parse(sources["docs/modules/learning.plasticity/CURRENT_STATE.json"]);
 for(const k of ["sourceRootPresent","productionImplementation","productCallerState","productionWriterState","claimBoundary"])
    need("current_projection:"+k,JSON.stringify(m[k])===JSON.stringify(c.current[k]));
 need("current_operations",JSON.stringify(c.operations)===JSON.stringify(m.operations.map(o=>Object.fromEntries(["operation","state","sourcePath","tests"].map(k=>[k,o[k]])))));
 need("current_gaps",JSON.stringify(c.remainingToTarget)===JSON.stringify({repositoryControlledGaps:m.repositoryControlledGaps,externalEvidenceGates:m.externalEvidenceGates}));
 need("formal_plus_zero",readset.formal_coverage_awarded===0);
 return {checks,check_count:checks.length,all_pass:true,sourceObjects,operationPins,native_execution:0,H_calls:0,ref_updates:0,formal_coverage_awarded:0};
}

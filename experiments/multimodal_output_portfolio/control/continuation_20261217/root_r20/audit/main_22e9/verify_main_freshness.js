function verifyFinalFreshness(proof,diff,indexRaw,I){
 function treeIdentity(tree, I) {
  if(tree.truncated===true || !Array.isArray(tree.tree)) throw Error("not a complete shallow tree");
  const paths=new Set(),chunks=[];let total=0;
  for(const e of tree.tree){
    if(typeof e.path!=="string"||e.path.includes("/")||e.path.includes("\0")||paths.has(e.path))throw Error("invalid shallow tree basename");paths.add(e.path);
    if(!/^[0-9a-f]{40}$/.test(e.sha)||!["blob","tree","commit"].includes(e.type))throw Error("invalid tree entry");
    if(e.type==="tree"&&e.mode!=="040000"||e.type==="commit"&&e.mode!=="160000"||e.type==="blob"&&!["100644","100755","120000"].includes(e.mode))throw Error("tree mode/type mismatch");
    const prefix=I.utf8(e.mode.replace(/^0+/,"")+" "+e.path+"\0"),oid=new Uint8Array(20);for(let i=0;i<20;i++)oid[i]=parseInt(e.sha.slice(2*i,2*i+2),16);
    chunks.push(prefix,oid);total+=prefix.length+20;
  }
  const header=I.utf8("tree "+total+"\0"),whole=new Uint8Array(header.length+total);whole.set(header);let offset=header.length;
  for(const c of chunks){whole.set(c,offset);offset+=c.length;}
  const sha=I.sha1(whole);if(sha!==tree.sha)throw Error("actual Git tree identity mismatch "+tree.sha+" != "+sha);
  return {sha,entries:tree.tree.length,serialized_bytes:total,unique_basenames:true,complete:true};
}

 const need=(v,s)=>{if(!v)throw Error(s)},index=JSON.parse(indexRaw);
 need(I.pinText(indexRaw).git_blob==="f14736760c8317b3dfcba3c611c09f0069154c0d","prior index whole identity");
 need(index.source_commit===proof.base_commit&&index.source_tree===proof.base_tree&&index.entries.length===3363&&index.reviewed_count===3363,"prior fixed endpoint coverage");
 need(proof.base_tree===diff.base_tree&&proof.target_tree===diff.target_tree,"same fixed trees");
 const trees=new Map();for(const t of proof.trees){need(!trees.has(t.sha),"unique tree");treeIdentity(t,I);trees.set(t.sha,t)}need(trees.size===131&&trees.size===proof.tree_count,"whole tree count131");
 const oldNew=[proof.base_commit,proof.target_commit];for(let i=0;i<2;i++)need(proof.commit_bindings[i].sha===oldNew[i]&&proof.commit_bindings[i].tree.sha===[proof.base_tree,proof.target_tree][i],"commit binding");
 const leaf=e=>e?{type:e.type,mode:e.mode,sha:e.sha,...(e.size===undefined?{}:{bytes:e.size})}:null,changes=[],cuts=[],sameLeaves=[],expanded=[];
 function entries(e){if(!e||e.type!=="tree")return new Map();const t=trees.get(e.sha);need(!!t,"every needed shallow tree supplied");return new Map(t.tree.map(x=>[x.path,x]))}
 function walk(path,b,a){
  if(b&&a&&b.type===a.type&&b.mode===a.mode&&b.sha===a.sha){(b.type==="tree"?cuts:sameLeaves).push({path,...b});return}
  const bt=b?.type==="tree",at=a?.type==="tree";
  if(!bt&&!at){changes.push({path,status:!b?"added":!a?"deleted":"modified",before:b,after:a});return}
  expanded.push({path,before_tree:bt?b.sha:null,after_tree:at?a.sha:null});
  if(bt&&!at&&a)changes.push({path,status:"added",before:null,after:a});
  if(at&&!bt&&b)changes.push({path,status:"deleted",before:b,after:null});
  const bm=entries(b),am=entries(a);
  for(const n of [...new Set([...bm.keys(),...am.keys()])].sort())walk(path?path+"/"+n:n,leaf(bm.get(n)),leaf(am.get(n)));
 }
 walk("",{type:"tree",mode:"040000",sha:proof.base_tree},{type:"tree",mode:"040000",sha:proof.target_tree});
 const normal=v=>Array.isArray(v)?v.map(normal):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,normal(v[k])])):v;
 const ordered=v=>v.slice().sort((a,b)=>a.path.localeCompare(b.path)||JSON.stringify(a).localeCompare(JSON.stringify(b)));
 const equal=(a,b)=>JSON.stringify(normal(ordered(a)))===JSON.stringify(normal(ordered(b)));
 need(equal(changes,diff.changes)&&equal(cuts,diff.identical_subtrees)&&equal(sameLeaves,diff.identical_leaves)&&equal(expanded,diff.expanded_pairs),"complete independent recursive reconstruction");
 const count=changes.reduce((a,x)=>(a[x.status]++,a),{added:0,modified:0,deleted:0});
 need(count.added===778&&count.modified===4&&count.deleted===0&&changes.length===782,"all782 leaves");
 const changed=new Map(changes.map(x=>[x.path,x]));let inherited=0;const invalidated=[];
 for(const e of index.entries){
  const c=changed.get(e.path),cut=cuts.find(x=>e.path.startsWith(x.path+"/")),same=sameLeaves.find(x=>x.path===e.path);
  if(c){need(c.before?.sha===e.git_blob&&c.before?.mode===e.mode,"changed prior path matches coverage");if(c.after?.sha!==e.git_blob||c.after?.mode!==e.mode){invalidated.push({path:e.path,before:e.git_blob,after:c.after?.sha??null});continue;}}
  else need(cut||same&&same.sha===e.git_blob&&same.mode===e.mode,"inherited exact identity proof");
  inherited++;
 }
 need(inherited===3362&&invalidated.length===1&&invalidated[0].path==="research/wsp_root_aware_three_arm_20261221_0b80/root_aware_edit/evaluate.py","3362 exact inherited and one explicit invalidation");
 return{schema:"hepta.mainfresh.independent-reconstruction.v3",tree_objects_verified:trees.size,changed_leaves:changes.length,counts:count,unchanged_subtree_cuts:cuts.length,expanded_pairs:expanded.length,inherited_prior_semantic_paths:inherited,invalidated_prior_semantic_paths:invalidated,target_leaf_denominator:14428+count.added-count.deleted,remaining_semantic_paths_before_new_read:14428+count.added-count.deleted-inherited,new_semantic_reviews:0,new_native_qualifications:0,compare_api_used:false,complete_change_inventory:true,complete_semantic_audit:false};
}

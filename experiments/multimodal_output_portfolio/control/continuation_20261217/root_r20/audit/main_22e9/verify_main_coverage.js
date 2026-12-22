function verifyCoverageLedger(indexRaw,priorRaw,reviewRaw,diffRaw,publicationRaw,I){
 let checks=0;const need=(v,s)=>{checks++;if(!v)throw Error(s);};
 for(const[raw,sha]of[[indexRaw,"2a2418d17488ce1c1db4172266a4cedfb74ece23"],[priorRaw,"f14736760c8317b3dfcba3c611c09f0069154c0d"],[reviewRaw,"ef9e476eb669f6d05e5c41ce7be6a3754288ba5b"],[diffRaw,"70129ebc59079c8b485b2def1d1f8b32e33839c7"],[publicationRaw,"f5ce0284d3c16ca4d9eea6d529c899bf2d0209b0"]])need(I.pinText(raw).git_blob===sha,"whole input identity");
 const index=JSON.parse(indexRaw),prior=JSON.parse(priorRaw),review=JSON.parse(reviewRaw),diff=JSON.parse(diffRaw),publication=JSON.parse(publicationRaw);
 need(index.source_commit===diff.target_commit&&index.source_tree===diff.target_tree&&publication.commit===index.source_commit&&review.target_commit===index.source_commit,"fixed endpoint binding");
 need(index.entries.length===3404&&index.reviewed_count===3404&&review.reviews.length===42,"declared coverage counts");
 const olds=new Map(prior.entries.map(e=>[e.path,e])),news=new Map(review.reviews.map(e=>[e.path,e])),changes=new Map(diff.changes.map(e=>[e.path,e])),actual=new Map();let inherited=0,newReads=0,nativeAccepted=0;
 for(const e of index.entries){
  need(!actual.has(e.path),"unique current path");actual.set(e.path,e);
  if(e.evidence_kind==="inherited_same_object"){
   const old=olds.get(e.path);need(old&&old.git_blob===e.git_blob&&old.mode===e.mode&&old.bytes===e.bytes,"old exact object and mode");
   need(!changes.has(e.path),"changed historical version never inherited");
   const p=e.identity_proof;
   if(p.kind==="unchanged_merkle_subtree")need(diff.identical_subtrees.some(x=>x.path===p.path&&x.sha===p.tree&&e.path.startsWith(x.path+"/")),"explicit identical cut");
   else need(p.kind==="identical_frontier_leaf"&&diff.identical_leaves.some(x=>x.path===e.path&&x.sha===e.git_blob&&x.mode===e.mode),"explicit identical frontier");
   inherited++;
  }else{
   const r=news.get(e.path),c=changes.get(e.path);need(r&&c&&c.after?.sha===e.git_blob&&r.after.sha===e.git_blob&&c.after.mode===e.mode&&r.after.bytes===e.bytes,"new review exact target");
   need(e.review==="ef9e476eb669f6d05e5c41ce7be6a3754288ba5b","full review record identity");
   if(e.evidence_kind==="existing_ROOT_native_and_peer_admission"){
    need(r.accepted_existing_ROOT_native_qualification===true&&publication.files.some(f=>f.path===e.path&&f.git_blob===e.git_blob&&f.bytes===e.bytes),"explicit existing ROOT publication");nativeAccepted++;
   }else{need(e.evidence_kind==="new_complete_semantic_review","new semantic kind");newReads++;}
  }
 }
 for(const old of prior.entries){const c=changes.get(old.path);if(c){need(c.before.sha===old.git_blob,"invalidated preimage");need(c.after.sha!==old.git_blob&&actual.get(old.path)?.git_blob===c.after.sha,"changed path explicitly requalified");}else need(actual.get(old.path)?.git_blob===old.git_blob,"no inherited omission");}
 for(const r of review.reviews)need(actual.get(r.path)?.git_blob===r.after.sha,"no new review omission");
 need(inherited===3362&&newReads===40&&nativeAccepted===2,"exact evidence-class partition");
 need(index.denominator===14428+diff.counts.added-diff.counts.deleted&&index.denominator-index.reviewed_count===11802,"denominator arithmetic");
 return{schema:"hepta.mainfresh.coverage-ledger-check.v1",checks,inherited_same_object:inherited,new_complete_reads:newReads,existing_ROOT_peer_accepted_versions:nativeAccepted,current_reviewed_paths:actual.size,target_leaf_denominator:index.denominator,remaining_semantic_paths:11802,full_repository_semantic_audit:false,new_native_runs:0,all_checks_passed:true};
}

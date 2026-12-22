function checkBatch4Coverage(prior,next,changed,newRows,extraLeaves,sourceTexts,pinText){
 let checks=0;const need=(c,m)=>{checks++;if(!c)throw Error(m);};
 need(next.source_commit===prior.source_commit&&next.source_tree===prior.source_tree,"same fixed snapshot");
 need(next.reviewed_count===next.entries.length&&next.reviewed_count===3476,"full current cardinality");
 need(newRows.length===15&&new Set(newRows.map(r=>r.path)).size===15,"fifteen unique complete new reviews");
 const old=new Map(prior.entries.map(r=>[r.path,r])),paths=new Set();let inherited=0,changedAdded=0,unchangedAdded=0;
 for(const e of next.entries){
  need(!paths.has(e.path),"unique indexed path");paths.add(e.path);
  const p=old.get(e.path);
  if(p){
   need(p.git_blob===e.git_blob&&p.mode===e.mode&&p.bytes===e.bytes,"identical inherited object");
   need(e.evidence_kind==="inherited_same_object_same_fixed_snapshot"&&e.prior_index===next.prior_index,"explicit inheritance kind/index");
   need(prior.entries[e.prior_index_row-1]?.path===e.path,"exact previous index row");inherited++;
  }else{
   const r=newRows.find(x=>x.path===e.path);need(!!r&&r.git_blob===e.git_blob&&r.bytes===e.bytes&&r.mode===e.mode&&r.review_note===e.review_note,"recorded full new review");
   need(e.evidence_kind==="new_complete_semantic_review"&&r.native_qualification===false,"source semantic scope");
   const p=pinText(sourceTexts[e.git_blob]);need(p.git_blob===e.git_blob&&p.bytes===e.bytes,"whole normal source identity");
   const change=changed.find(x=>x.path===e.path);
   if(change){need(change.after.sha===e.git_blob&&change.after.mode===e.mode&&change.after.bytes===e.bytes,"changed source binding");changedAdded++;}
   else{
    const extra=extraLeaves.rows[e.fixed_snapshot_leaf_binding_row-1];
    need(extraLeaves.source_commit===next.source_commit&&extraLeaves.source_tree===next.source_tree,"extra same snapshot");
    need(!!extra&&extra.path===e.path&&extra.git_blob===e.git_blob&&extra.mode===e.mode&&extra.bytes===e.bytes,"additional fixed shallow-tree leaf binding");unchangedAdded++;
   }
  }
 }
 need(inherited===3461&&inherited===prior.entries.length,"all prior rows inherited once");
 need(changedAdded===13&&unchangedAdded===2,"new change/dependency denominators");
 need(next.denominator===prior.denominator&&next.denominator===15206&&next.inferred_remaining_paths===11730,"preserved complete remaining denominator");
 const executable=changed.filter(r=>r.category==="recognized_executable_source"),covered=executable.filter(r=>paths.has(r.path));
 need(changed.length===782&&changed.filter(r=>paths.has(r.path)).length===112,"whole782 change coverage");
 need(executable.length===156&&covered.length===89,"source89 of156");
 need(changed.filter(r=>r.category==="python_source_template"&&!paths.has(r.path)).length===0,"templates remain fully read");
 need(changed.filter(r=>r.category==="declarative_HIA_Core"&&!paths.has(r.path)).length===0,"CoreJSON source remains fully read");
 need(next.new_native_qualification_by_this_agent===0&&next.all_repository_audit_complete===false,"no native/full-audit inflation");
 return{schema:"hepta.R21.semantic-batch4.increment-check.v1",checks,prior_rows:3461,inherited_identical:inherited,new_semantic_rows:15,
  new_changed_rows:changedAdded,new_unchanged_actual_dependencies:unchangedAdded,current_rows:3476,denominator:15206,remaining:11730,
  changed_total:782,changed_reviewed:112,changed_pending:670,recognized_sources:156,recognized_sources_reviewed:89,recognized_sources_pending:67,
  native_runs:0,all_repository_audit_complete:false};
}

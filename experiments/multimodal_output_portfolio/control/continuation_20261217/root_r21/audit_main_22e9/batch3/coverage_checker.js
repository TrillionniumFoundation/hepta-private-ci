function checkCoverageIncrement(prior,next,changed,sourceText,pinText){
 let checks=0;const need=(condition,label)=>{checks++;if(!condition)throw Error(label);};
 need(next.source_commit===prior.source_commit&&next.source_tree===prior.source_tree,"same fixed snapshot");
 need(next.reviewed_count===next.entries.length,"coverage cardinality");
 const paths=new Set();const old=new Map(prior.entries.map(x=>[x.path,x]));let inherited=0,added=0;
 for(const e of next.entries){
  need(!paths.has(e.path),"unique path "+e.path);paths.add(e.path);
  const p=old.get(e.path);
  if(p){
   need(p.git_blob===e.git_blob&&p.mode===e.mode&&p.bytes===e.bytes,"identical inherited object "+e.path);
   need(e.evidence_kind==="inherited_same_object_same_fixed_snapshot","inheritance kind");
   need(e.prior_index===next.prior_index&&prior.entries[e.prior_index_row-1]?.path===e.path,"exact prior row link");inherited++;
  }else{
   const row=changed.find(r=>r.path===e.path);
   need(!!row&&row.after.sha===e.git_blob&&row.after.mode===e.mode&&row.after.bytes===e.bytes,"changed leaf binding "+e.path);
   need(pinText(sourceText[e.git_blob]).git_blob===e.git_blob,"normal source identity "+e.path);
   need(e.evidence_kind==="new_complete_semantic_review"&&!!e.review_note,"new semantic evidence");added++;
  }
 }
 need(inherited===prior.entries.length,"no dropped prior row");
 need(added===44,"exact forty-four new full reads");
 need(changed.filter(r=>r.category==="python_source_template"&&!paths.has(r.path)).length===0,"both templates read");
 need(changed.filter(r=>r.category==="declarative_HIA_Core"&&!paths.has(r.path)).length===0,"four CoreJSON read");
 need(next.new_native_qualification_by_this_agent===0&&next.all_repository_audit_complete===false,"no native or full-repo inflation");
 need(next.denominator===prior.denominator&&next.inferred_remaining_paths===next.denominator-next.entries.length,"remaining denominator");
 const executable=changed.filter(r=>r.category==="recognized_executable_source");
 const sourceCovered=executable.filter(r=>paths.has(r.path)).length;
 need(executable.length===156&&sourceCovered===79,"changed source accounting");
 return{schema:"hepta.R21.semantic-batch3.increment-check.v1",checks,prior_count:prior.entries.length,inherited_identical:inherited,added_semantic_rows:added,
  current_count:next.entries.length,denominator:next.denominator,remaining:next.inferred_remaining_paths,
  changed_recognized_source_total:executable.length,changed_recognized_source_reviewed:sourceCovered,
  changed_recognized_source_pending:executable.length-sourceCovered,
  templates_pending:changed.filter(r=>r.category==="python_source_template"&&!paths.has(r.path)).length,
  source_only:true,native_runs:0,refs_changed:false};
}


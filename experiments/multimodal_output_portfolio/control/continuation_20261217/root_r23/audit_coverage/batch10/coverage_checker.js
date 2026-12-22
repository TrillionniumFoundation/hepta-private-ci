function checkBatch10Coverage(prior,next,changes,rows,texts,pinText){
 let checks=0;const need=(ok,msg)=>{checks++;if(!ok)throw Error(msg);};
 need(prior.source_commit===next.source_commit&&prior.source_tree===next.source_tree,"same fixed snapshot");
 need(next.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&next.source_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","exact fixed source commit/tree");
 need(pinText(JSON.stringify(prior,null,2)+"\n").git_blob===next.prior_index&&next.prior_index==="6c68a09d51767fcc15f1550939df60b00d032716","whole preceding index identity");
 need(prior.reviewed_count===3584&&next.reviewed_count===3633&&next.entries.length===3633,"exact complete cardinalities");
 need(rows.length===49&&new Set(rows.map(r=>r.path)).size===49,"49 distinct new source/record rows");
 need(pinText(JSON.stringify(rows,null,2)+"\n").git_blob===next.new_semantic_rows.git_blob,"whole new review rows identity");
 const old=new Map(prior.entries.map(r=>[r.path,r])),newRows=new Map(rows.map(r=>[r.path,r])),changed=new Map(changes.map(r=>[r.path,r])),seen=new Set();
 let inherited=0,added=0,sourceAdded=0,recordsAdded=0;
 for(const e of next.entries){
  need(!seen.has(e.path),"unique current path");seen.add(e.path);
  const p=old.get(e.path);
  if(p){
   need(p.git_blob===e.git_blob&&p.mode===e.mode&&p.bytes===e.bytes,"identical inherited blob/mode/bytes");
   need(p.review_note===e.review_note&&p.category===e.category&&p.native_qualification===e.native_qualification,"inherited semantic scope unchanged");
   need(e.evidence_kind==="inherited_same_object_same_fixed_snapshot"&&e.prior_index===next.prior_index,"explicit exact inheritance");
   need(prior.entries[e.prior_index_row-1]?.path===e.path,"actual preceding row index");inherited++;
  }else{
   const r=newRows.get(e.path);need(!!r&&e.git_blob===r.git_blob&&e.bytes===r.bytes&&e.mode===r.mode&&e.review_note===r.review_note,"complete new semantic review record");
   need(e.evidence_kind==="new_complete_semantic_review"&&r.native_qualification===false,"no invented native qualification");
   need(typeof texts[e.git_blob]==="string","complete actual source/record body");
   const actual=pinText(texts[e.git_blob]);need(actual.git_blob===e.git_blob&&actual.bytes===e.bytes,"whole fixed bytes and identities");
   need(e.category==="recognized_executable_source"||e.category==="saved_original_runtime_record_or_protocol","exact new review categories");
   added++;if(e.category==="recognized_executable_source")sourceAdded++;else recordsAdded++;
  }
  const ch=changed.get(e.path);
  if(ch)need(ch.after.sha===e.git_blob&&ch.after.mode===e.mode&&ch.after.bytes===e.bytes,"every covered changed path binds exact target leaf");
 }
 need(inherited===3584&&added===49&&sourceAdded===25&&recordsAdded===24,"exact inherited/new source/record split");
 need(next.denominator===prior.denominator&&next.denominator===15206&&next.inferred_remaining_paths===11573,"unchanged chain-derived denominator");
 const covered=changes.filter(r=>seen.has(r.path)),sources=changes.filter(r=>r.category==="recognized_executable_source");
 need(changes.length===782&&new Set(changes.map(r=>r.path)).size===782&&covered.length===269,"complete782 changed inventory with269 reviewed");
 need(sources.length===156&&sources.every(r=>seen.has(r.path)),"all156 recognized changed sources reviewed");
 need(changes.filter(r=>["python_source_template","declarative_HIA_Core"].includes(r.category)&&!seen.has(r.path)).length===0,"prior template/CoreJSON semantic coverage retained");
 need(next.changed_executable_coverage.recognized_changed_sources===156&&next.changed_executable_coverage.reviewed===156&&next.changed_executable_coverage.pending===0,"explicit executable coverage subdenominator");
 need(next.new_native_qualification_by_this_agent===0&&next.all_repository_audit_complete===false&&next.changed_executable_coverage.does_not_count_unchanged_unreviewed_sources===true,"native/full-repository boundaries explicit");
 return {schema:"hepta.R23.semantic-batch10.increment-check.v1",checks,prior_rows:3584,inherited_identical:inherited,new_semantic_rows:added,new_recognized_sources:sourceAdded,new_original_text_records:recordsAdded,current_rows:3633,denominator:15206,remaining:11573,changed_total:782,changed_reviewed:269,changed_pending:513,recognized_sources_total:156,recognized_sources_reviewed:156,recognized_sources_pending:0,unchanged_subtree_remaining_from_prior_chain:11060,native_runs_by_this_agent:0,all_repository_audit_complete:false};
}

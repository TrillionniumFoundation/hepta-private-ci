function checkBatch9Coverage(prior,next,changes,rows,texts,binaryPins,pinText){
 let checks=0;const need=(ok,msg)=>{checks++;if(!ok)throw Error(msg);};
 need(prior.source_commit===next.source_commit&&prior.source_tree===next.source_tree,"same fixed snapshot");
 need(prior.reviewed_count===3549&&next.reviewed_count===3584&&next.entries.length===3584,"exact full cardinalities");
 need(rows.length===35&&new Set(rows.map(r=>r.path)).size===35,"35 distinct complete new reviews");
 const old=new Map(prior.entries.map(r=>[r.path,r])),newRows=new Map(rows.map(r=>[r.path,r])),changed=new Map(changes.map(r=>[r.path,r])),seen=new Set();
 let inherited=0,added=0,sourceAdded=0,binaryAdded=0;
 for(const e of next.entries){
  need(!seen.has(e.path),"unique current path");seen.add(e.path);
  const p=old.get(e.path);
  if(p){
   need(p.git_blob===e.git_blob&&p.mode===e.mode&&p.bytes===e.bytes,"identical inherited blob/mode/bytes");
   need(p.review_note===e.review_note&&p.category===e.category&&p.native_qualification===e.native_qualification,"inherited review scope unchanged");
   need(e.evidence_kind==="inherited_same_object_same_fixed_snapshot"&&e.prior_index===next.prior_index,"explicit inheritance provenance");
   need(prior.entries[e.prior_index_row-1]?.path===e.path,"exact prior index row");inherited++;
  }else{
   const r=newRows.get(e.path);need(!!r&&e.git_blob===r.git_blob&&e.bytes===r.bytes&&e.mode===r.mode&&e.review_note===r.review_note,"complete recorded semantic review");
   need(e.evidence_kind==="new_complete_semantic_review"&&r.native_qualification===false,"no fabricated native qualification");
   let actual;
   if(e.category==="saved_binary_data_or_predictions_exact_semantic_check"){
    need(/\.(npy|f64le)$/.test(e.path)&&Object.hasOwn(binaryPins,e.git_blob),"declared complete binary evidence");actual=binaryPins[e.git_blob];binaryAdded++;
   }else{need(typeof texts[e.git_blob]==="string","complete text present");actual=pinText(texts[e.git_blob]);}
   need(actual.git_blob===e.git_blob&&actual.bytes===e.bytes,"complete fixed bytes");
   added++;if(e.category==="recognized_executable_source")sourceAdded++;
  }
  const ch=changed.get(e.path);
  if(ch)need(ch.after.sha===e.git_blob&&ch.after.mode===e.mode&&ch.after.bytes===e.bytes,"every covered changed path has identical object");
 }
 need(inherited===3549&&added===35&&sourceAdded===2&&binaryAdded===8,"exact new source/text/binary split");
 need(next.denominator===prior.denominator&&next.denominator===15206&&next.inferred_remaining_paths===11622,"unchanged chain-derived denominator");
 const covered=changes.filter(r=>seen.has(r.path)),sources=changes.filter(r=>r.category==="recognized_executable_source");
 need(changes.length===782&&covered.length===220,"whole782 changed inventory");
 need(sources.length===156&&sources.filter(r=>seen.has(r.path)).length===131,"131 of156 recognized sources");
 need(changes.filter(r=>["python_source_template","declarative_HIA_Core"].includes(r.category)&&!seen.has(r.path)).length===0,"existing template/Core source coverage retained");
 need(next.new_native_qualification_by_this_agent===0&&next.all_repository_audit_complete===false,"honest execution boundary");
 return {schema:"hepta.R23.semantic-batch9.increment-check.v1",checks,prior_rows:3549,inherited_identical:inherited,new_semantic_rows:added,new_recognized_sources:sourceAdded,new_original_text_records:25,new_binary_semantic_reviews:binaryAdded,current_rows:3584,denominator:15206,remaining:11622,changed_total:782,changed_reviewed:220,changed_pending:562,recognized_sources_total:156,recognized_sources_reviewed:131,recognized_sources_pending:25,unchanged_subtree_remaining_from_prior_chain:11060,native_runs_by_this_agent:0,all_repository_audit_complete:false};
}

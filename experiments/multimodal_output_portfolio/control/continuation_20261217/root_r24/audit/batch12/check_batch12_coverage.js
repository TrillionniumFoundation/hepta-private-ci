function checkBatch12Coverage(prior,next,priorChanges,changes,rows,texts,pinText){
 let checks=0;const need=(ok,msg)=>{checks++;if(!ok)throw Error(msg);};
 const stable=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(stable).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
 const omit=(o,keys)=>Object.fromEntries(Object.entries(o).filter(([k])=>!keys.includes(k)));
 need(prior.source_commit===next.source_commit&&prior.source_tree===next.source_tree,"same fixed snapshot");
 need(next.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&next.source_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","exact fixed commit/tree");
 need(pinText(JSON.stringify(prior,null,2)+"\n").git_blob===next.prior_index&&next.prior_index==="abc357c89498bc31917e369fbec39ce7898a0953","complete prior index identity");
 need(prior.reviewed_count===3661&&next.reviewed_count===3712&&next.entries.length===3712,"complete cardinalities");
 need(rows.length===51&&new Set(rows.map(r=>r.path)).size===51,"51 distinct original records");
 need(pinText(JSON.stringify(rows,null,2)+"\n").git_blob===next.new_semantic_rows.git_blob,"complete new rows identity");
 const old=new Map(prior.entries.map(r=>[r.path,r])),newRows=new Map(rows.map(r=>[r.path,r])),changed=new Map(changes.map(r=>[r.path,r])),seen=new Set(),positions=new Map();
 let inherited=0,added=0;
 for(const[i,e]of next.entries.entries()){
  need(!seen.has(e.path),"unique covered path");seen.add(e.path);positions.set(e.path,i+1);
  const p=old.get(e.path);
  if(p){
   need(stable(omit(p,["evidence_kind","prior_index","prior_index_row"]))===stable(omit(e,["evidence_kind","prior_index","prior_index_row"])),"entire inherited identity and semantic scope preserved");
   need(e.evidence_kind==="inherited_same_object_same_fixed_snapshot"&&e.prior_index===next.prior_index,"exact inheritance");
   need(prior.entries[e.prior_index_row-1]?.path===e.path,"correct prior ordinal");inherited++;
  }else{
   const r=newRows.get(e.path);
   need(!!r&&stable(e)===stable({...r,evidence_kind:"new_complete_semantic_review"}),"entire new semantic row");
   need(r.native_qualification===false&&r.category==="research_record_training_or_functional_evidence","record-only no native scope");
   need(r.path.startsWith("research/wsp_scan_backprop_comparison_20261221_a467/")&&!r.path.endsWith(".py"),"new research record path");
   need(typeof texts[e.git_blob]==="string","complete new original text");
   const actual=pinText(texts[e.git_blob]);need(actual.git_blob===e.git_blob&&actual.bytes===e.bytes,"full fixed bytes");
   need(!!changed.get(e.path),"new record belongs to fixed changed inventory");added++;
  }
  const c=changed.get(e.path);
  if(c)need(c.after.sha===e.git_blob&&c.after.mode===e.mode&&c.after.bytes===e.bytes,"covered change exact target leaf");
 }
 need(inherited===3661&&added===51&&seen.size===3712,"exact increment");
 need(next.denominator===prior.denominator&&next.denominator===15206&&next.inferred_remaining_paths===11494,"preserve chain-derived denominator");
 const before=new Map(priorChanges.map(r=>[r.path,r]));
 need(priorChanges.length===782&&before.size===782&&changes.length===782&&changed.size===782,"complete same782 change paths");
 const nextSha=pinText(JSON.stringify(next,null,2)+"\n").git_blob;
 for(const c of changes){
  const b=before.get(c.path);need(!!b&&stable(omit(c,["semantic_review"]))===stable(omit(b,["semantic_review"])),"all prior change identity/classification retained");
  if(seen.has(c.path)){
   need(c.semantic_review?.coverage_index===nextSha&&c.semantic_review.coverage_row===positions.get(c.path),"current complete coverage link");
   need(c.semantic_review.note===next.entries[positions.get(c.path)-1].review_note,"current actual review note");
  }else need(c.semantic_review===null,"uncovered remains pending");
 }
 const reviewedChanges=changes.filter(r=>seen.has(r.path)),sources=changes.filter(r=>r.category==="recognized_executable_source");
 need(priorChanges.filter(r=>r.semantic_review!==null).length===297&&reviewedChanges.length===348,"changed semantic increment297to348");
 need(changes.length-reviewedChanges.length===434,"remaining changed records434");
 need(sources.length===156&&sources.every(r=>seen.has(r.path)),"all156 recognized changed sources retained");
 need(changes.filter(r=>["python_source_template","declarative_HIA_Core"].includes(r.category)&&!seen.has(r.path)).length===0,"previous templates/CoreJSON stay covered");
 need(next.changed_executable_coverage.recognized_changed_sources===156&&next.changed_executable_coverage.reviewed===156&&next.changed_executable_coverage.pending===0,"unchanged executable subdenominator");
 need(next.new_native_qualification_by_this_agent===0&&next.all_repository_audit_complete===false&&next.changed_executable_coverage.does_not_count_unchanged_unreviewed_sources===true,"no invented native/full-repository result");
 need(next.open_findings.some(r=>r.id==="CORE-MODULATOR-PRODUCER-01"&&r.new_coverage_credit===0)&&next.open_findings.some(r=>r.id==="STRONG-BASELINE-SCOPE"),"integration and strong comparison limits retained");
 return{schema:"hepta.R24.semantic-batch12.increment-check.v1",checks,prior_rows:3661,inherited_identical:inherited,new_semantic_rows:added,new_recognized_sources:0,new_original_research_records:51,current_rows:3712,denominator:15206,remaining:11494,changed_total:782,changed_reviewed:348,changed_pending:434,recognized_sources_total:156,recognized_sources_reviewed:156,recognized_sources_pending:0,unchanged_subtree_remaining_from_prior_chain:11060,native_runs_by_this_agent:0,all_repository_audit_complete:false};
}

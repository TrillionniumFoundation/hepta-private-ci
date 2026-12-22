function checkBatch13Coverage(prior,next,priorChanges,changes,rows,texts,pinText){
 let checks=0;const need=(ok,msg)=>{checks++;if(!ok)throw Error(msg);};
 const stable=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(stable).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";
 const omit=(o,keys)=>Object.fromEntries(Object.entries(o).filter(([k])=>!keys.includes(k)));
 need(prior.source_commit===next.source_commit&&prior.source_tree===next.source_tree,"same fixed snapshot");
 need(next.source_commit==="22e9f7df460818ba9aaeadd0e08961ca1e81abda"&&next.source_tree==="092e11e2f82905aa9703c3b098e97b69be7d5b0f","exact fixed commit/tree");
 need(pinText(JSON.stringify(prior,null,2)+"\n").git_blob===next.prior_index&&next.prior_index==="d33ba1da0e1a5e4f8d7e54bbed9a3e6a80c9ed36","complete prior index identity");
 need(prior.reviewed_count===3712&&next.reviewed_count===3718&&next.entries.length===3718,"complete cardinalities");
 need(rows.length===6&&new Set(rows.map(r=>r.path)).size===6,"6 distinct original records");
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
   need(r.native_qualification===false&&r.category==="research_mathematical_derivation_or_scope_record","record-only no native scope");
   need(["research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md","tools/hcsn/reflected_network_20261221/BOUNDARY_COST_SENSITIVITY.md","tools/hcsn/reflected_network_20261221/COMPARISON_SCOPE.md","tools/hcsn/reflected_network_20261221/GLOBAL_COST_RANGE.md","tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md","tools/hcsn/reflected_network_20261221/TRAINABILITY.md"].includes(r.path)&&r.path.endsWith(".md"),"exact six new mathematical or scope documents");
   need(typeof texts[e.git_blob]==="string","complete new original text");
   const actual=pinText(texts[e.git_blob]);need(actual.git_blob===e.git_blob&&actual.bytes===e.bytes,"full fixed bytes");
   need(!!changed.get(e.path),"new record belongs to fixed changed inventory");added++;
  }
  const c=changed.get(e.path);
  if(c)need(c.after.sha===e.git_blob&&c.after.mode===e.mode&&c.after.bytes===e.bytes,"covered change exact target leaf");
 }
 need(inherited===3712&&added===6&&seen.size===3718,"exact increment");
 need(next.denominator===prior.denominator&&next.denominator===15206&&next.inferred_remaining_paths===11488,"preserve chain-derived denominator");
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
 need(priorChanges.filter(r=>r.semantic_review!==null).length===348&&reviewedChanges.length===354,"changed semantic increment348to354");
 need(changes.length-reviewedChanges.length===428,"remaining changed records428");
 need(sources.length===156&&sources.every(r=>seen.has(r.path)),"all156 recognized changed sources retained");
 need(changes.filter(r=>["python_source_template","declarative_HIA_Core"].includes(r.category)&&!seen.has(r.path)).length===0,"previous templates/CoreJSON stay covered");
 need(next.changed_executable_coverage.recognized_changed_sources===156&&next.changed_executable_coverage.reviewed===156&&next.changed_executable_coverage.pending===0,"unchanged executable subdenominator");
 need(next.new_native_qualification_by_this_agent===0&&next.all_repository_audit_complete===false&&next.changed_executable_coverage.does_not_count_unchanged_unreviewed_sources===true,"no invented native/full-repository result");
 need(next.open_findings.some(r=>r.id==="CORE-MODULATOR-PRODUCER-01"&&r.new_coverage_credit===0)&&next.open_findings.some(r=>r.id==="STRONG-BASELINE-SCOPE"),"integration and strong comparison limits retained");
 need(stable(next.open_findings.slice(0,prior.open_findings.length))===stable(prior.open_findings),"all prior open findings preserved without status laundering");
 need(stable(next.additional_source_fix_proposals.slice(0,prior.additional_source_fix_proposals.length))===stable(prior.additional_source_fix_proposals),"all prior source repairs preserved");
 return{schema:"hepta.R24.semantic-batch13.increment-check.v1",checks,prior_rows:3712,inherited_identical:inherited,new_semantic_rows:added,new_recognized_sources:0,new_original_research_records:6,current_rows:3718,denominator:15206,remaining:11488,changed_total:782,changed_reviewed:354,changed_pending:428,recognized_sources_total:156,recognized_sources_reviewed:156,recognized_sources_pending:0,unchanged_subtree_remaining_from_prior_chain:11060,native_runs_by_this_agent:0,all_repository_audit_complete:false};
}

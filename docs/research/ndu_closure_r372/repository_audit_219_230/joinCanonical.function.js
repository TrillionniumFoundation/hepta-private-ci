function joinCanonical(oldRows,oldRemaining,newRows,newRemaining,declared,scope){
 const checks=[];function ck(name,pass,detail){checks.push({name,pass:!!pass,...(detail===undefined?{}:{detail})});}
 const keyed=a=>new Map(a.map(r=>[r.path,r])),O=keyed(oldRows),N=keyed(newRows),R=keyed(oldRemaining),S=keyed(newRemaining),D=keyed(declared),eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 ck("old_ledger_unique",O.size===oldRows.length);ck("new_ledger_unique",N.size===newRows.length);ck("old_remaining_unique",R.size===oldRemaining.length);ck("new_remaining_unique",S.size===newRemaining.length);ck("declared_unique",D.size===declared.length);
 for(const [p,v] of O)ck("old_row_exact:"+p,N.has(p)&&eq(v,N.get(p)));
 const adds=newRows.filter(r=>!O.has(r.path)),dels=oldRemaining.filter(r=>!S.has(r.path));
 ck("new_declared_count",adds.length===declared.length);ck("remaining_deleted_count",dels.length===declared.length);
 for(const r of adds){const d=D.get(r.path),prior=R.get(r.path);ck("declared_new_exact:"+r.path,!!d&&eq(d,r));ck("canonical_original_identity:"+r.path,!!prior&&prior.sha===r.git_blob&&prior.size===r.bytes);ck("removed_from_remaining:"+r.path,!S.has(r.path));ck("semantic_status:"+r.path,r.status==="FULL_TEXT_SOURCE_SEMANTIC_READ"&&typeof r.finding==="string"&&r.finding.length>0);}
 for(const [p,v] of S)ck("remaining_preserved:"+p,R.has(p)&&eq(v,R.get(p)));
 ck("new_rows_no_remaining_overlap",newRows.every(r=>!S.has(r.path)));
 ck("fixed_denominator",scope.original_canonical_candidates===3898);
 ck("fixed_main",scope.fixed_main==="85f378d4738b655294ff3b31647a2817ba87232c");
 ck("canonical_sum",scope.canonical_full_text_exact+newRemaining.length===3898);
 ck("scope_remaining",scope.canonical_remaining===newRemaining.length);
 ck("scope_support",scope.cumulative_credited_paths===newRows.length);
 ck("outside214",scope.noncanonical_credited_paths===214&&newRows.length-scope.canonical_full_text_exact===214);
 ck("selected917_separate",scope.selected_hepta_src_total===917&&scope.selected_hepta_src_full_text_exact===917);
 return {checks,failures:checks.filter(c=>!c.pass),newPaths:adds.map(r=>r.path),finalCounts:{canonical:scope.canonical_full_text_exact,remaining:newRemaining.length,support:newRows.length,outside:214,selected_hepta_src:917}};
}

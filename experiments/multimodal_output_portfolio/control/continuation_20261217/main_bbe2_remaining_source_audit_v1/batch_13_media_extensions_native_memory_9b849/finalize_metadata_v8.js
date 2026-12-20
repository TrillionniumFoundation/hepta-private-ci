// Pure metadata validation. Inputs are immutable bytes/JSON already fetched by the parent tool caller.
// No filesystem, project imports, AST, subprocess, tests, scientific work, H or Git ref operations.
return function validate(a,h) {
 const checks=[],records=[];
 function ck(name,ok,detail){checks.push({name,passed:!!ok,...(detail?{detail}:{})});if(!ok)throw Error(name);}
 const prior=JSON.parse(a.prior_content),priorPin=h.pin(a.prior_content);
 ck("prior_exact_blob_sha_size",priorPin.git_blob===a.prior_pin.git_blob&&priorPin.sha256===a.prior_pin.sha256&&priorPin.bytes===a.prior_pin.bytes,priorPin);
 ck("scope_commit_tree",a.coverage.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&a.coverage.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2");
 const reviewed=a.coverage.current_reviewed_files,seen=new Set(reviewed.map(x=>x.path));
 ck("644_unique_paths",seen.size===644&&reviewed.length===644);
 ck("594_inherited_same_tree_blobs",prior.current_reviewed_files.length===594&&prior.current_reviewed_files.every(s=>a.tree.some(t=>t.path===s.path&&t.sha===s.git_blob&&t.size===s.bytes)));
 const valid=a.segments.filter(x=>x.complete&&x.normal_results&&!x.truncated_display&&x.credit!==false);
 for(const s of a.identities){
  const data=a.sources.find(x=>x.path===s.path),pin=h.pin(data.content),t=a.tree.find(x=>x.path===s.path),n=a.notes.find(x=>x.path===s.path);
  ck("source_identity:"+s.path,pin.bytes===s.bytes&&pin.sha256===s.sha256&&pin.git_blob===s.git_blob&&data.content.split("\n").length-1===s.lines&&!!t&&t.sha===s.git_blob&&t.size===s.bytes);
  ck("note_novelty:"+s.path,!!n&&n.whole_read&&!!n.semantics&&n.git_blob===s.git_blob&&n.lines===s.lines&&!prior.current_reviewed_files.some(x=>x.path===s.path));
  const ranges=valid.flatMap(x=>x.files.filter(f=>f.path===s.path).map(f=>[f.start,f.end])).sort((x,y)=>x[0]-y[0]);
  let upto=0;
  for(const [start,end] of ranges){if(!Number.isInteger(start)||!Number.isInteger(end)||start<1||start>upto+1||end<start||end>s.lines)throw Error("range:"+s.path);upto=Math.max(upto,end);}
  ck("complete_read_ranges:"+s.path,upto===s.lines&&n.read_ids.every(r=>valid.some(v=>v.read_id===r&&v.files.some(f=>f.path===s.path))));
  ck("normal_fullfetch:"+s.path,data.fetch_metadata.normal_response===true);
  records.push({path:s.path,...pin,lines:s.lines,whole_read:true});
 }
 ck("50_sources_bytes_lines",records.length===50&&records.reduce((n,x)=>n+x.bytes,0)===510802&&records.reduce((n,x)=>n+x.lines,0)===13547);
 ck("42_implementation_8_test",a.identities.filter(s=>s.class==="implementation_candidate").length===42&&a.identities.filter(s=>s.class==="test_or_test_support_source").length===8);
 ck("8_hepta_implementation",a.identities.filter(s=>s.hepta&&s.class==="implementation_candidate").length===8&&a.identities.filter(s=>s.hepta&&s.class==="test_or_test_support_source").length===0);
 const failed=a.segments.filter(s=>["b13r007","b13r040"].includes(s.read_id));
 ck("failed_reads_have_zero_credit",failed.length===2&&failed.every(s=>!s.complete&&s.credit===false));
 ck("remaining_counts",a.coverage.remaining_repository_class_counts.implementation_candidate===3756&&a.coverage.remaining_repository_class_counts.test_or_test_support_source===2004&&a.coverage.remaining_hepta_class_counts.implementation_candidate===481&&a.coverage.remaining_hepta_class_counts.test_or_test_support_source===571);
 const ip=h.pin(a.inherited_context.content);
 ck("inherited_AppServer_no_double_credit",ip.git_blob===a.inherited_context.git_blob&&ip.bytes===33229&&prior.current_reviewed_files.some(s=>s.path===a.inherited_context.path&&s.git_blob===ip.git_blob));
 ck("49_next_paths_unique_and_unread",a.next.files.length===49&&new Set(a.next.files.map(x=>x.path)).size===49&&a.next.files.every(s=>!seen.has(s.path)&&a.tree.some(t=>t.path===s.path&&t.sha===s.git_blob&&t.size===s.bytes)));
 return {status:"PASS",checks,source_records:records,baseline_pin:priorPin,inherited_context_pin:ip};
};

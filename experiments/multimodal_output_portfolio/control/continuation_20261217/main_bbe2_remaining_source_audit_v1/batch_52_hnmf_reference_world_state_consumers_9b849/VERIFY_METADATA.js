"use strict";
/* B52 metadata only. Project and scientific sources remain opaque UTF-8 strings. */
function verifyBatch52(input, blobs, pinText) {
  let checks=0;
  const need=(v,m)=>{checks++;if(!v)throw Error("B52 metadata "+checks+": "+m);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const lines=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
  const key=p=>p.path+"\0"+p.git_blob+"\0"+p.bytes;
  const ident=p=>({path:p.path,git_blob:p.git_blob,bytes:p.bytes});
  const admitted=new Map();
  function admit(p) {
    need(p&&/^[0-9a-f]{40}$/.test(p.git_blob)&&/^[0-9a-f]{64}$/.test(p.sha256)&&Number.isSafeInteger(p.bytes),"pin");
    const s=blobs[p.git_blob];need(typeof s==="string","complete UTF-8 text");
    if(!admitted.has(p.git_blob))admitted.set(p.git_blob,pinText(s));
    const h=admitted.get(p.git_blob);
    need(h.git_blob===p.git_blob&&h.sha256===p.sha256&&h.bytes===p.bytes,"whole bytes "+p.git_blob);
    return s;
  }
  function idx(rows,field,label) {
    need(Array.isArray(rows),label+" rows");const m=new Map();
    for(const r of rows){need(r&&typeof r[field]==="string"&&!m.has(r[field]),label+" unique");m.set(r[field],r);}
    return m;
  }
  function ids(a,b,label) {
    const am=idx(a,"path",label+" A"),bm=idx(b,"path",label+" B");need(am.size===bm.size,label+" size");
    for(const [p,x]of am)need(bm.has(p)&&key(x)===key(bm.get(p)),label+" identity");
  }
  need(input.schema==="hepta-b52-metadata-input-v1","schema");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed identity");
  need(input.project_source_execution===false&&input.H_calls===0&&input.science_runs===0&&input.ref_mutations===0&&input.local_exact===false,"static boundary");
  admit(input.verifier);admit(input.ordinary_file_integrity_helper);
  const dm=idx(input.documents,"filename","documents"),dt=new Map();
  for(const [n,p]of dm)dt.set(n,admit(p));
  const doc=n=>{need(dt.has(n),"required "+n);return JSON.parse(dt.get(n));};
  const ext={};for(const [n,p]of Object.entries(input.external))ext[n]=JSON.parse(admit(p));
  const tm=idx(ext.fixed_tree.entries.filter(x=>x.type==="blob"),"path","fixed catalog");
  need(tm.size===12636,"full fixed catalog");
  const scope=doc("FIXED_SCOPE_INPUT.json"),manifest=doc("SOURCE_IDENTITY_MANIFEST.json"),notes=doc("SOURCE_READ_NOTES.json").notes;
  const fm=idx(manifest.files,"path","manifest"),nm=idx(notes,"path","notes"),im=idx(input.sources,"path","input sources");
  need(fm.size===50&&nm.size===50&&im.size===50&&scope.file_count===50&&scope.total_bytes===681650,"fixed50");
  ids(scope.files,manifest.files,"original menu");
  const sl={},classes={},roles={},known={};let sourceBytes=0,sourceLines=0;
  for(const [path,p]of fm) {
    const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"fixed source");
    need(im.has(path)&&key(im.get(path))===key(p),"input source same");
    const s=admit(p);need(admit(im.get(path))===s,"input full bytes");
    sl[path]=lines(s);need(sl[path].length===p.lines&&p.normal_fullfetch===true,"full line count");
    const n=nm.get(path);need(n&&key(n)===key(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note identity");
    need(n.semantic_read_complete===true&&n.read_credit===1&&n.normal_fullfetch===true,"whole file semantic claim");
    need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>20&&typeof n.product_chain_zh==="string"&&Array.isArray(n.limitations)&&n.limitations.length>0,"substantive note");
    need(n.class===p.class&&n.author_read_label===p.author_read_label&&n.hepta===false&&p.hepta===false,"class/role/no Hepta debit");
    const pending=/^(qualification|qa)\//.test(path);
    need(n.original_classification_pending===pending&&p.original_classification_pending===pending,"original classification boundary");
    if(pending)need(n.class==="original_classifier_pending"&&n.author_read_label==="qualification_source","no class invention");
    classes[n.class]=(classes[n.class]||0)+1;roles[n.author_read_label]=(roles[n.author_read_label]||0)+1;
    if(!pending)known[n.class]=(known[n.class]||0)+1;
    sourceBytes+=p.bytes;sourceLines+=p.lines;
  }
  need(sourceBytes===681650&&sourceLines===19255&&manifest.total_bytes===sourceBytes&&manifest.total_lines===sourceLines,"exact totals");
  need(classes.implementation_candidate===18&&classes.test_or_test_support_source===8&&classes.original_classifier_pending===24&&Object.keys(classes).length===3,"18/8/24");
  const ledger=doc("COMPLETE_READ_LEDGER.json"),reads=ledger.reads,plans=doc("RANGE_PLAN.final.json");
  const pm=idx([...plans.original,...plans.replacements],"planned_id","range plan"),rm=idx(reads,"id","read ids");
  need(plans.original.length===143&&plans.replacements.length===2&&pm.size===145&&reads.length===145,"finite menu145");
  const fields=["path","git_blob","start_line","end_line","range_bytes","range_sha256"];let complete=0,rejected=0;
  for(const r of reads) {
    const p=pm.get(r.planned_id),f=fm.get(r.path);
    need(p&&r.id===r.planned_id&&fields.every(k=>same(r[k],p[k])),"planned range");
    need(f&&r.git_blob===f.git_blob&&Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=f.lines,"bounds");
    const h=pinText(sl[r.path].slice(r.start_line-1,r.end_line).join(""));
    need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256,"exact range bytes");
    need(r.complete_display_pending===false,"no pending display");
    if(r.display_complete){complete++;need(r.read_credit===1&&!r.display_rejected,"complete credit");}
    else {
      rejected++;need(r.display_rejected===true&&r.read_credit===0&&typeof r.rejection_reason==="string","rejected zero");
      need(Array.isArray(r.replacement_ids)&&r.replacement_ids.length===1,"one exact replacement");
      const q=rm.get(r.replacement_ids[0]);need(q&&q.display_complete===true&&q.read_credit===1&&q.replaces===r.id,"replacement complete");
      need(fields.every(k=>same(r[k],q[k])),"same original interval");
    }
  }
  need(complete===143&&rejected===2&&ledger.complete_count===143&&ledger.rejected_count===2,"143full2zero");
  need(same(doc("REJECTED_READ_HISTORY.json").reads,reads.filter(r=>!r.display_complete)),"original rejects preserved");
  for(const [path,n]of nm) {
    const rs=reads.filter(r=>r.path===path&&r.display_complete).sort((a,b)=>a.start_line-b.start_line);
    need(same(n.read_ids,rs.map(r=>r.id))&&same(n.read_ranges,rs.map(r=>[r.start_line,r.end_line])),"note exact read set");
    let next=1;for(const r of rs){need(r.start_line===next,"no gap or overlapping credit");next=r.end_line+1;}need(next===n.lines+1,"reached EOF");
  }
  const fs=idx(doc("SOURCE_FETCH_LEDGER.actual.json").reads,"path","fetch ledger");need(fs.size===50,"50 original normal fetches");
  for(const [path,p]of fs)need(fm.has(path)&&key(p)===key(fm.get(path))&&p.normal_fullfetch===true&&p.status==="normal_complete_bytes"&&p.semantic_credit===0,"fetch alone not semantic credit");
  const cp=doc("CROSS_CONTEXT_PINMAP.json"),cm=idx(cp.sources,"path","context pins"),ci=idx(input.context_sources,"path","input context");
  need(cm.size===13&&ci.size===13&&cp.reads.length===20,"finite context13/20");
  const clines={};for(const [path,p]of cm){
    need(ci.has(path)&&key(ci.get(path))===key(p),"context same");
    const raw=admit(p);need(admit(ci.get(path))===raw&&p.additional_unique_credit===0,"context no extra credit");
    clines[path]=lines(raw);need(clines[path].length===p.lines,"context line identity");
    if(path.startsWith("codex-rs/")){const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"fixed previous source context");}
  }
  idx(cp.reads,"id","context reads");
  for(const r of cp.reads){
    const p=cm.get(r.path);need(p&&p.git_blob===r.git_blob&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=clines[r.path].length,"context bounds");
    const h=pinText(clines[r.path].slice(r.start_line-1,r.end_line).join(""));
    need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256&&r.complete_display_pending===false&&r.display_complete===true&&r.additional_unique_credit===0,"complete context range");
  }
  need(new Set(cp.reads.map(r=>r.path)).size===11,"11 actually cross-read context paths");
  const old=ext.previous_B51_coverage,oldcl=ext.previous_B51_classification,cov=doc("CURRENT_COVERAGE.json"),clas=doc("CLASSIFICATION_PENDING.json");
  const om=idx(old.current_reviewed_files,"path","old union"),un=idx(cov.current_reviewed_files,"path","new union");
  need(om.size===2543&&un.size===2593&&cov.same_blob_inherited_count===2543&&cov.current_reviewed_path_count===2593,"exact candidate count");
  need(cov.prior_coverage_git_blob===input.external.previous_B51_coverage.git_blob,"precise predecessor");
  for(const [path,p]of om)need(un.has(path)&&same(un.get(path),p),"inherited complete row unchanged");
  for(const [path,n]of nm)need(!om.has(path)&&un.has(path)&&same(un.get(path),n),"exact newly credited row");
  ids(cov.new_full_read_files,notes,"new notes");
  for(const [path,p]of un){const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"entire candidate fixed catalog");}
  need(cov.new_full_read_count===50&&cov.new_full_bytes===sourceBytes&&cov.new_full_lines===sourceLines,"coverage new totals");
  need(cov.formal_inherited_count===1793&&cov.root_formally_accepted_at_delivery===1793&&cov.inherited_pending_root_count===750&&cov.new_50_root_review_pending===true,"formal not advanced");
  need(cov.remaining_repository_unique_paths===10043&&10043===12636-un.size&&cov.whole_repository_audit_complete===false,"whole repo open");
  need(same(cov.new_class_counts,classes)&&same(cov.new_semantic_role_counts,roles),"classes distinct from roles");
  for(const [k,v]of Object.entries(old.remaining_repository_class_counts_partial))need(cov.remaining_repository_class_counts_partial[k]===v-(known[k]||0),"known class decrement only");
  need(cov.unallocated_class_decrements===49&&cov.exact_per_class_remaining===false&&clas.unresolved_classification_count===49&&clas.new_unresolved_classification_count===24,"49 original-class unknowns");
  need(same(clas.unresolved_paths.slice(0,25),oldcl.unresolved_paths)&&clas.unresolved_paths.length===49,"old unresolved records unchanged");
  const newPending=notes.filter(n=>n.original_classification_pending);
  ids(clas.unresolved_paths.slice(25),newPending,"new unresolved paths");
  need(clas.exact_remaining_unique_paths===10043&&clas.current_candidate_path_count===2593&&same(clas.new_known_class_counts,known),"classification path totals");
  need(cov.remaining_hepta_unique_paths===172&&same(cov.remaining_hepta_class_counts,old.remaining_hepta_class_counts)&&cov.unallocated_hepta_class_decrements===15,"no invented Hepta class debit");
  const formal=ext.formal_B36_FIXED_COVERAGE,receipt=ext.formal_B36_ROOT_REVIEW;
  need(formal.current_reviewed_files.length===1793&&receipt.normal===true&&receipt.cumulative_accepted_paths===1793&&receipt.accepted_fixed_coverage_git_blob===input.external.formal_B36_FIXED_COVERAGE.git_blob,"formal exact ROOT receipt");
  for(const p of formal.current_reviewed_files)need(un.has(p.path)&&key(un.get(p.path))===key(p),"formal fixed inherited");
  const proof=ext.dd25_tree_proof,dd=doc("DD25_TRANSFER.json"),fd=ext.formal_B36_DD25_COVERAGE;
  need(proof.old_commit===input.source_commit&&proof.old_tree===input.source_tree&&proof.new_commit===dd.source_commit&&proof.new_tree===dd.source_tree&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"DD25 tree proof");
  const changes=proof.levels.flatMap(x=>x.changed).filter(x=>x.old.type==="blob"),change=idx(changes,"path","DD25 changed");
  need(changes.length===4&&fd.current_reviewed_path_count===1795&&fd.root_review_pending===false,"four exact changes formal1795");
  const excluded=[],included=[],projected=[];
  for(const [path,p]of un){const c=change.get(path);if(c){need(p.git_blob===c.old.sha&&p.bytes===c.old.size,"old changed blob excluded");excluded.push(ident(p));}else projected.push(ident(p));}
  for(const c of changes){const p=fd.current_reviewed_files.find(x=>x.path===c.path);need(p&&p.git_blob===c.new.sha&&p.bytes===c.new.size,"accepted changed replacement");included.push(ident(p));projected.push(ident(p));}
  ids(excluded,dd.excluded_old_changed_blobs,"excluded prompt blobs");ids(included,dd.included_original_accepted_DD25_changed_blobs,"accepted replacements");
  const fmDD=idx(fd.current_reviewed_files,"path","formal DD25"),cand=idx(projected,"path","candidate DD25");
  need(cand.size===2593&&dd.author_candidate_count===2593&&dd.fixed_candidate_count===2593&&dd.formal_accepted===1795&&dd.ROOT_candidate_acceptance===false&&dd.current7e606_transfer===false,"candidate DD25 only");
  for(const [path,p]of fmDD)need(cand.has(path)&&key(cand.get(path))===key(p),"formal DD25 retained");
  ids(projected.filter(p=>!fmDD.has(p.path)),dd.same_blob_candidate_new_to_formal,"pending same blob set");
  need(dd.same_blob_candidate_new_to_formal.length===798,"798 pending DD25");ids(notes,dd.this_batch_same_blob,"this50 same");
  for(const n of notes)need(!change.has(n.path),"new50 no changed old prompt");
  const next=doc("NEXT_SCOPE_PLAN.json"),nextm=idx(next.files,"path","next50");
  need(nextm.size===50&&next.file_count===50&&next.whole_file_semantic_credit_awarded===0&&next.source_commit===input.source_commit&&next.source_tree===input.source_tree,"new menu no credit");
  let nextBytes=0;for(const [path,p]of nextm){const t=tm.get(path);need(!un.has(path)&&t&&t.sha===p.git_blob&&t.size===p.bytes,"next50 fixed unread");nextBytes+=p.bytes;}
  need(nextBytes===409815&&next.total_bytes===nextBytes,"next bytes");
  const finding=doc("FINDINGS.json"),bounds=doc("OBSERVATION_BOUNDARIES.json");
  need(finding.findings.length===2&&finding.execution===false&&finding.coverage_credited_from_context===0&&finding.unresolved_observations.length===1,"two reference-only findings one pending");
  for(const f of finding.findings)need(f.executed===false&&f.postimage_created===false&&f.production_integration_claimed===false,"findings no execution or activation");
  need(bounds.source_postimages_created===0&&bounds.tests_executed===0&&bounds.H_calls===0&&bounds.scientific_executions===0&&bounds.project_executions===0&&bounds.ref_writes===0&&bounds.local_exact===false,"static only");
  need(doc("FORMAL_PREDECESSOR.json").root_accepted_fixed===1793,"formal unchanged");
  for(const [sha,p]of admitted)need(same(pinText(blobs[sha]),p),"all admitted input postimages equal");
  return {schema:"hepta-b52-metadata-result-v1",normal:true,checks,source_files:50,source_bytes:sourceBytes,source_lines:sourceLines,complete_segments:complete,rejected_segments:rejected,rejected_credit:0,context_sources_fetched:13,context_paths_cross_read:11,context_segments:20,context_added_credit:0,candidate_fixed:2593,candidate_DD25:2593,formal_fixed:1793,formal_DD25_snapshot:1795,remaining_paths:10043,class_uncertainty:49,next_paths:50,next_bytes:nextBytes,unique_admitted_blobs:admitted.size,all_admitted_postimages_verified:true,ROOT_acceptance:false,project_code_execution:false,tests_execution:false,H_calls:0,science_runs:0,ref_writes:0,local_exact:false};
}

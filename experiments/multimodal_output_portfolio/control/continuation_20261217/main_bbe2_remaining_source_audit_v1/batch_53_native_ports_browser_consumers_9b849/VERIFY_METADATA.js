"use strict";
/* B53 finite metadata receiver. Project sources remain opaque UTF-8 strings. */
function verifyBatch53(input, blobs, pinText) {
  let checks = 0;
  const need = (value, message) => { checks++; if (!value) throw Error("B53 metadata " + checks + ": " + message); };
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const ls = s => s.match(/[^\n]*\n|[^\n]+$/g) || [];
  const ident = p => ({path:p.path,git_blob:p.git_blob,bytes:p.bytes});
  const key = p => p.path+"\0"+p.git_blob+"\0"+p.bytes;
  const admitted = new Map();
  function admit(p) {
    need(p && /^[0-9a-f]{40}$/.test(p.git_blob) && /^[0-9a-f]{64}$/.test(p.sha256) && Number.isSafeInteger(p.bytes), "exact pin");
    const raw = blobs[p.git_blob];
    need(typeof raw === "string", "full text exists");
    if (!admitted.has(p.git_blob)) admitted.set(p.git_blob, pinText(raw));
    const h = admitted.get(p.git_blob);
    need(h.git_blob === p.git_blob && h.sha256 === p.sha256 && h.bytes === p.bytes, "full byte identity");
    return raw;
  }
  function index(rows, field, label) {
    need(Array.isArray(rows), label+" list");
    const m = new Map();
    for (const row of rows) {
      need(row && typeof row[field] === "string" && !m.has(row[field]), label+" unique");
      m.set(row[field],row);
    }
    return m;
  }
  function identities(a,b,label) {
    const am=index(a,"path",label+" left"), bm=index(b,"path",label+" right");
    need(am.size===bm.size,label+" count");
    for (const [path,p] of am) need(bm.has(path)&&key(p)===key(bm.get(path)),label+" identity");
  }
  need(input.schema==="hepta-b53-metadata-input-v1","schema");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed source");
  need(input.project_source_execution===false&&input.H_calls===0&&input.science_runs===0&&input.ref_mutations===0&&input.local_exact===false,"static boundary");
  admit(input.verifier); admit(input.ordinary_file_integrity_helper);
  const dt=new Map();
  for(const [name,p]of index(input.documents,"filename","documents"))dt.set(name,admit(p));
  const doc=name=>{need(dt.has(name),"required document "+name);return JSON.parse(dt.get(name));};
  const ex={};for(const [name,p]of Object.entries(input.external))ex[name]=JSON.parse(admit(p));
  const tree=index(ex.fixed_tree.entries.filter(x=>x.type==="blob"),"path","fixed catalog");
  need(tree.size===12636,"whole fixed tree");
  const scope=doc("FIXED_SCOPE_INPUT.json"),manifest=doc("SOURCE_IDENTITY_MANIFEST.json"),notes=doc("SOURCE_READ_NOTES.json").notes;
  const sm=index(manifest.files,"path","source manifest"),nm=index(notes,"path","notes"),im=index(input.sources,"path","input source");
  need(sm.size===50&&nm.size===50&&im.size===50&&scope.file_count===50&&scope.total_bytes===409815,"exact fixed menu");
  identities(scope.files,manifest.files,"frozen menu");
  let bytes=0,lines=0;const sourceLines={},classes={},roles={},known={};
  for(const [path,p]of sm) {
    const t=tree.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"source in original tree");
    need(im.has(path)&&key(im.get(path))===key(p),"source input same");
    const raw=admit(p);need(admit(im.get(path))===raw,"source text exact");
    sourceLines[path]=ls(raw);need(sourceLines[path].length===p.lines&&p.normal_fullfetch===true,"source EOF/normal fetch");
    const n=nm.get(path);
    need(n&&key(n)===key(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note source identity");
    need(n.read_credit===1&&n.semantic_read_complete===true&&n.normal_fullfetch===true,"complete semantic claim");
    need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>20&&typeof n.product_chain_zh==="string"&&n.product_chain_zh.length>10&&Array.isArray(n.limitations)&&n.limitations.length>0,"substantive notes");
    need(n.class===p.class&&n.author_read_label===p.author_read_label&&n.hepta===false&&p.hepta===false,"class/role/no Hepta source");
    const pending=/^(qualification|qa)\//.test(path);
    need(n.original_classification_pending===pending&&p.original_classification_pending===pending,"classification boundary");
    if(pending)need(n.class==="original_classifier_pending"&&["qualification_source","test_or_test_support_source"].includes(n.author_read_label),"pending class not invented");
    classes[n.class]=(classes[n.class]||0)+1;roles[n.author_read_label]=(roles[n.author_read_label]||0)+1;
    if(!pending)known[n.class]=(known[n.class]||0)+1;
    bytes+=p.bytes;lines+=p.lines;
  }
  need(bytes===409815&&lines===12283&&manifest.total_bytes===bytes&&manifest.total_lines===lines,"50 source exact totals");
  need(classes.implementation_candidate===22&&classes.test_or_test_support_source===25&&classes.original_classifier_pending===3&&Object.keys(classes).length===3,"22/25/3 original labels");
  need(roles.implementation_candidate===22&&roles.test_or_test_support_source===27&&roles.qualification_source===1&&Object.keys(roles).length===3,"22/27/1 semantic roles");
  const ledger=doc("COMPLETE_READ_LEDGER.json"),reads=ledger.reads,plans=doc("RANGE_PLAN.final.json");
  const pm=index([...plans.original,...plans.replacements],"planned_id","plans"),rm=index(reads,"id","reads");
  need(plans.original.length===96&&plans.replacements.length===1&&pm.size===97&&reads.length===97,"fixed96 plus1 replacement");
  const fields=["path","git_blob","start_line","end_line","range_bytes","range_sha256"];
  let complete=0,rejected=0;
  for(const r of reads) {
    const p=pm.get(r.planned_id),s=sm.get(r.path);
    need(p&&r.id===r.planned_id&&fields.every(k=>same(r[k],p[k])),"planned display exact");
    need(s&&r.git_blob===s.git_blob&&Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=s.lines,"range bounds");
    const h=pinText(sourceLines[r.path].slice(r.start_line-1,r.end_line).join(""));
    need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256,"range exact bytes");
    need(r.complete_display_pending===false,"no pending display");
    if(r.display_complete) {complete++;need(r.read_credit===1&&!r.display_rejected,"complete credit");}
    else {
      rejected++;need(r.display_rejected===true&&r.read_credit===0&&typeof r.rejection_reason==="string","rejection zero");
      need(r.id==="b53r030"&&Array.isArray(r.replacement_ids)&&same(r.replacement_ids,["b53r097"]),"original truncation retained");
      const q=rm.get("b53r097");
      need(q&&q.display_complete===true&&q.read_credit===1&&q.replaces===r.id&&fields.every(k=>same(r[k],q[k])),"same complete replacement");
    }
  }
  need(complete===96&&rejected===1&&ledger.complete_count===96&&ledger.rejected_count===1&&ledger.rejected_credit===0,"finite ledger");
  need(same(doc("REJECTED_READ_HISTORY.json").reads,reads.filter(r=>!r.display_complete)),"reject body retained");
  for(const [path,n]of nm) {
    const rs=reads.filter(r=>r.path===path&&r.display_complete).sort((a,b)=>a.start_line-b.start_line);
    need(same(n.read_ids,rs.map(r=>r.id))&&same(n.read_ranges,rs.map(r=>[r.start_line,r.end_line])),"note exact ranges");
    let cursor=1;for(const r of rs){need(r.start_line===cursor,"no overlap/gap");cursor=r.end_line+1;}need(cursor===n.lines+1,"complete EOF");
  }
  const fm=index(doc("SOURCE_FETCH_LEDGER.actual.json").reads,"path","normal fetches");need(fm.size===50,"50 fetches");
  for(const[path,p]of fm)need(sm.has(path)&&key(p)===key(sm.get(path))&&p.normal_fullfetch===true&&p.status==="normal_complete_bytes"&&p.semantic_credit===0,"fetch not semantic credit");
  const cx=doc("CROSS_CONTEXT_PINMAP.json"),ctx=index(input.reused_context,"filename","reused context");
  need(cx.documents.length===6&&ctx.size===6&&cx.additional_unique_credit===0&&cx.new_source_range_credit===0&&cx.new_research_execution===0,"previous context no new credit");
  for(const p of cx.documents){const q=ctx.get(p.filename);need(q&&q.git_blob===p.git_blob&&q.bytes===p.bytes&&q.sha256===p.sha256&&p.normal_fullfetch===true,"context pin");need(admit(p)===admit(q),"context full bytes");}
  const old=ex.previous_B52_coverage,oldcl=ex.previous_B52_classification,cov=doc("CURRENT_COVERAGE.json"),cl=doc("CLASSIFICATION_PENDING.json");
  const om=index(old.current_reviewed_files,"path","prior union"),un=index(cov.current_reviewed_files,"path","new union");
  need(om.size===2593&&un.size===2643&&cov.same_blob_inherited_count===2593&&cov.current_reviewed_path_count===2643,"candidate union");
  need(cov.prior_coverage_git_blob===input.external.previous_B52_coverage.git_blob,"precise predecessor");
  for(const[path,p]of om)need(un.has(path)&&same(un.get(path),p),"inherited row unchanged");
  for(const[path,n]of nm)need(!om.has(path)&&un.has(path)&&same(un.get(path),n),"new row once");
  identities(cov.new_full_read_files,notes,"new notes");
  for(const[path,p]of un){const t=tree.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"entire exact fixed union");}
  need(cov.new_full_read_count===50&&cov.new_full_bytes===bytes&&cov.new_full_lines===lines,"coverage totals");
  need(cov.formal_inherited_count===1793&&cov.root_formally_accepted_at_delivery===1793&&cov.inherited_pending_root_count===800&&cov.new_50_root_review_pending===true,"formal unchanged");
  need(cov.remaining_repository_unique_paths===9993&&12636-un.size===9993&&cov.whole_repository_audit_complete===false,"whole repo open");
  need(same(cov.new_class_counts,classes)&&same(cov.new_semantic_role_counts,roles),"class roles distinct");
  for(const[k,v]of Object.entries(old.remaining_repository_class_counts_partial))need(cov.remaining_repository_class_counts_partial[k]===v-(known[k]||0),"known class only debit");
  need(cov.unallocated_class_decrements===52&&cov.exact_per_class_remaining===false&&cl.unresolved_classification_count===52&&cl.new_unresolved_classification_count===3,"52 class unknown");
  need(cl.unresolved_paths.length===52&&same(cl.unresolved_paths.slice(0,49),oldcl.unresolved_paths),"49 old class records preserved");
  identities(cl.unresolved_paths.slice(49),notes.filter(n=>n.original_classification_pending),"new pending class");
  need(cl.exact_remaining_unique_paths===9993&&cl.current_candidate_path_count===2643&&same(cl.new_known_class_counts,known),"class path totals");
  need(cov.remaining_hepta_unique_paths===172&&same(cov.remaining_hepta_class_counts,old.remaining_hepta_class_counts)&&cov.unallocated_hepta_class_decrements===15,"no Hepta class invention");
  const formal=ex.formal_B36_FIXED_COVERAGE,receipt=ex.formal_B36_ROOT_REVIEW;
  need(formal.current_reviewed_files.length===1793&&receipt.normal===true&&receipt.cumulative_accepted_paths===1793&&receipt.accepted_fixed_coverage_git_blob===input.external.formal_B36_FIXED_COVERAGE.git_blob,"formal exact ROOT receipt");
  for(const p of formal.current_reviewed_files)need(un.has(p.path)&&key(un.get(p.path))===key(p),"formal source same");
  const proof=ex.dd25_tree_proof,dd=doc("DD25_TRANSFER.json"),fd=ex.formal_B36_DD25_COVERAGE;
  need(proof.old_commit===input.source_commit&&proof.old_tree===input.source_tree&&proof.new_commit===dd.source_commit&&proof.new_tree===dd.source_tree&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"original DD25 tree proof");
  const changes=proof.levels.flatMap(x=>x.changed).filter(x=>x.old.type==="blob"),ch=index(changes,"path","changed DD25");
  need(ch.size===4&&fd.current_reviewed_path_count===1795&&fd.root_review_pending===false,"formal DD25");
  const excluded=[],included=[],projected=[];
  for(const[path,p]of un){const c=ch.get(path);if(c){need(p.git_blob===c.old.sha&&p.bytes===c.old.size,"old changed excluded");excluded.push(ident(p));}else projected.push(ident(p));}
  for(const c of changes){const p=fd.current_reviewed_files.find(x=>x.path===c.path);need(p&&p.git_blob===c.new.sha&&p.bytes===c.new.size,"accepted changed replacement");included.push(ident(p));projected.push(ident(p));}
  identities(excluded,dd.excluded_old_changed_blobs,"excluded old prompts");identities(included,dd.included_original_accepted_DD25_changed_blobs,"accepted replacements");
  const fdm=index(fd.current_reviewed_files,"path","formal DD25"),project=index(projected,"path","candidate DD25");
  need(project.size===2643&&dd.author_candidate_count===2643&&dd.fixed_candidate_count===2643&&dd.formal_accepted===1795&&dd.ROOT_candidate_acceptance===false&&dd.current7e606_transfer===false,"candidate DD25 only");
  for(const[path,p]of fdm)need(project.has(path)&&key(project.get(path))===key(p),"formal DD25 retained");
  identities(projected.filter(p=>!fdm.has(p.path)),dd.same_blob_candidate_new_to_formal,"pending DD25 set");
  need(dd.same_blob_candidate_new_to_formal.length===848,"848 DD25 pending");
  identities(notes,dd.this_batch_same_blob,"this50 same");for(const n of notes)need(!ch.has(n.path),"new50 no changed prompt");
  const next=doc("NEXT_SCOPE_PLAN.json"),nextm=index(next.files,"path","next50");let nb=0;
  need(nextm.size===50&&next.file_count===50&&next.whole_file_semantic_credit_awarded===0&&next.source_commit===input.source_commit&&next.source_tree===input.source_tree,"planned unread only");
  for(const[path,p]of nextm){const t=tree.get(path);need(!un.has(path)&&t&&t.sha===p.git_blob&&t.size===p.bytes,"next fixed unread");nb+=p.bytes;}
  need(nb===508520&&next.total_bytes===nb,"next bytes");
  const findings=doc("FINDINGS.json"),bounds=doc("OBSERVATION_BOUNDARIES.json");
  need(findings.findings.length===3&&findings.execution===false&&findings.coverage_credited_from_context===0&&findings.unresolved_observations.length===1,"three static findings/one open");
  for(const f of findings.findings)need(f.executed===false&&f.postimage_created===false&&f.tests_executed===false&&f.production_integration_claimed===false,"no false execution");
  need(bounds.source_postimages_created===0&&bounds.tests_executed===0&&bounds.H_calls===0&&bounds.scientific_executions===0&&bounds.project_executions===0&&bounds.ref_writes===0&&bounds.local_exact===false,"static only");
  need(doc("FORMAL_PREDECESSOR.json").root_accepted_fixed===1793,"formal not advanced");
  for(const[sha,h]of admitted)need(same(pinText(blobs[sha]),h),"all admitted postimages equal");
  return {schema:"hepta-b53-metadata-result-v1",normal:true,checks,source_files:50,source_bytes:bytes,source_lines:lines,complete_segments:complete,rejected_segments:rejected,rejected_credit:0,reused_context_documents:6,context_added_credit:0,candidate_fixed:2643,candidate_DD25:2643,formal_fixed:1793,formal_DD25_snapshot:1795,remaining_paths:9993,class_uncertainty:52,next_paths:50,next_bytes:nb,unique_admitted_blobs:admitted.size,all_admitted_postimages_verified:true,ROOT_acceptance:false,project_code_execution:false,tests_execution:false,H_calls:0,science_runs:0,ref_writes:0,local_exact:false};
}

"use strict";
/* B49 metadata only: raw project sources are opaque strings, never executed. */
function verifyBatch49(input, blobs, pinText) {
  let checks=0;
  const need=(ok,label)=>{checks++;if(!ok)throw Error("B49 metadata "+checks+": "+label);};
  const seen=new Map();
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const ident=x=>({path:x.path,git_blob:x.git_blob,bytes:x.bytes});
  const key=x=>x.path+"\0"+x.git_blob+"\0"+x.bytes;
  const split=t=>t.match(/[^\n]*\n|[^\n]+$/g)||[];
  function admit(p) {
    need(p&&/^[0-9a-f]{40}$/.test(p.git_blob),"normal Git identity");
    need(Number.isSafeInteger(p.bytes)&&p.bytes>=0&&/^[0-9a-f]{64}$/.test(p.sha256),"size/SHA identity");
    const text=blobs[p.git_blob];
    need(typeof text==="string","complete text "+p.git_blob);
    const got=seen.get(p.git_blob)||pinText(text);seen.set(p.git_blob,got);
    need(got.git_blob===p.git_blob&&got.sha256===p.sha256&&got.bytes===p.bytes,"exact full bytes "+p.git_blob);
    return text;
  }
  function index(xs,k,label) {
    need(Array.isArray(xs),label+" array");const m=new Map();
    for(const x of xs){need(x&&typeof x[k]==="string"&&!m.has(x[k]),label+" unique");m.set(x[k],x);}
    return m;
  }
  function sameRows(a,b,label) {
    const am=index(a,"path",label+" A"),bm=index(b,"path",label+" B");
    need(am.size===bm.size,label+" count");
    for(const [p,r]of am)need(bm.has(p)&&key(r)===key(bm.get(p)),label+" exact "+p);
  }
  need(input.schema==="hepta-b49-metadata-input-v1","input schema");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&
    input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed source");
  need(input.project_source_execution===false&&input.H_calls===0&&input.science_runs===0&&input.ref_mutations===0&&input.local_exact===false,"metadata-only Git-only scope");
  const docs={},ext={};
  for(const p of input.documents){need(!Object.hasOwn(docs,p.filename),"document name unique");need(p.normal_create===true&&p.normal_fullfetch===true&&p.local_exact===false,"normal immutable Git-only document");docs[p.filename]=admit(p);}
  for(const [k,p]of Object.entries(input.external))ext[k]=JSON.parse(admit(p));
  const get=n=>{need(Object.hasOwn(docs,n),"document "+n);return JSON.parse(docs[n]);};
  const tree=ext.fixed_tree;
  need(tree.complete===true&&tree.commit===input.source_commit&&tree.root_tree===input.source_tree,"complete fixed catalog");
  const treeRows=tree.entries.filter(x=>x.type==="blob"),tm=index(treeRows,"path","fixed blobs");
  need(tm.size===12636,"12636 fixed blobs");
  const manifest=get("SOURCE_IDENTITY_MANIFEST.json"),scope=get("FIXED_SCOPE_INPUT.json");
  const notes=get("SOURCE_READ_NOTES.json"),reads=get("COMPLETE_READ_LEDGER.json"),plan=get("RANGE_PLAN.final.json");
  const files=index(manifest.files,"path","source manifest"),menu=index(scope.files,"path","fixed menu");
  const nm=index(notes,"path","source notes"),rm=index(reads,"id","actual source reads");
  const pm=index(plan,"planned_id","source range plan"),fm=index(get("SOURCE_FETCH_LEDGER.actual.json"),"path","fetch ledger");
  const raw=index(input.sources,"path","raw source input");
  need([files,menu,nm,raw,fm].every(m=>m.size===50),"fifty unique sources");
  need(reads.length===141&&plan.length===141,"141 actual/source plan records");
  need(scope.source_commit===input.source_commit&&scope.source_tree===input.source_tree&&scope.total_bytes===848431,"scope fixed identity");
  const texts={},lines={},classCounts={};let bytes=0,lineCount=0;
  for(const [path,p]of files) {
    const t=tm.get(path),m=menu.get(path),n=nm.get(path),r=raw.get(path),f=fm.get(path);
    need(t&&t.sha===p.git_blob&&t.size===p.bytes,"source exact fixed tree");
    need(m&&r&&key(m)===key(p)&&key(r)===key(p),"scope/raw exact source");
    texts[path]=admit(p);need(admit(r)===texts[path],"raw source matches manifest");
    lines[path]=split(texts[path]);need(lines[path].length===p.lines,"whole source line count");
    bytes+=p.bytes;lineCount+=p.lines;
    need(f&&f.normal_fullfetch===true&&key(f)===key(p)&&f.sha256===p.sha256,"normal whole source fetch");
    need(n&&key(n)===key(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note source identity");
    need(n.semantic_read_complete===true&&n.read_credit===1&&n.normal_fullfetch===true,"whole-file semantic note scope");
    need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>0&&
      typeof n.product_chain_zh==="string"&&n.product_chain_zh.length>0,"semantic and actual consumer note");
    const original=n.author_read_label;
    need(["implementation_candidate","test_or_test_support_source","test_candidate","tests_candidate"].includes(original),"ordinary note class");
    need(n.class===(["test_candidate","tests_candidate"].includes(original)?"test_or_test_support_source":original),"explicit alias only");
    classCounts[n.class]=(classCounts[n.class]||0)+1;
    const accepted=reads.filter(x=>x.path===path&&x.read_credit===1).sort((a,b)=>a.start_line-b.start_line);
    let next=1,joined="";
    for(const x of accepted){need(x.start_line===next,"no missing or duplicate line credit");next=x.end_line+1;joined+=lines[path].slice(x.start_line-1,x.end_line).join("");}
    need(next===p.lines+1&&joined===texts[path],"complete exact whole-file range union");
    need(same(n.read_ids,accepted.map(x=>x.id))&&same(n.read_ranges,accepted.map(x=>[x.start_line,x.end_line])),"note exact actual ranges");
  }
  need(bytes===848431&&lineCount===22617&&manifest.total_bytes===bytes&&manifest.total_lines===lineCount,"source aggregate");
  need(classCounts.implementation_candidate===42&&classCounts.test_or_test_support_source===8&&Object.keys(classCounts).length===2,"42 ordinary implementations plus8 tests");
  let complete=0,rejected=0;
  for(const r of reads) {
    const p=pm.get(r.planned_id),f=files.get(r.path);
    need(p&&r.id===r.planned_id&&r.path===p.path&&r.git_blob===p.git_blob&&
      r.start_line===p.start_line&&r.end_line===p.end_line&&r.range_bytes===p.range_bytes&&r.range_sha256===p.range_sha256,"actual range planned identity");
    need(f&&r.git_blob===f.git_blob&&Number.isInteger(r.start_line)&&r.start_line>=1&&
      Number.isInteger(r.end_line)&&r.start_line<=r.end_line&&r.end_line<=f.lines,"range bounds");
    const text=lines[r.path].slice(r.start_line-1,r.end_line).join(""),h=pinText(text);
    need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256,"exact displayed raw range");
    need(r.complete_display_pending===false,"no pending display credit");
    if(r.read_credit===1){need(r.display_complete===true&&r.display_rejected!==true,"complete range");complete++;}
    else {
      need(r.read_credit===0&&r.display_complete===false&&r.display_rejected===true&&typeof r.rejection_reason==="string"&&r.rejection_reason.includes("truncated"),"original rejected zero credit");
      need(Array.isArray(r.replacement_ids)&&r.replacement_ids.length===1,"one explicit actual replacement");
      const q=rm.get(r.replacement_ids[0]);
      need(q&&q.read_credit===1&&q.path===r.path&&q.git_blob===r.git_blob&&q.start_line===r.start_line&&
        q.end_line===r.end_line&&q.range_bytes===r.range_bytes&&q.range_sha256===r.range_sha256,"replacement exact same range");
      rejected++;
    }
  }
  need(complete===137&&rejected===4,"137complete/4rejected");
  const rejection=get("REJECTED_READ_HISTORY.json");
  need(same(rejection,reads.filter(x=>x.read_credit===0)),"original rejected records preserved");
  const snapshot=get("READING_SNAPSHOT_06_ALL_50.json");
  need(same(snapshot.reads,reads)&&snapshot.complete_file_count===50,"complete snapshot actual reads");
  const sn=index(snapshot.notes,"path","snapshot raw notes");
  for(const n of notes) {
    const original=sn.get(n.path);need(original&&original.class===n.author_read_label,"raw class retained");
    const rebuilt={...original,author_read_label:original.class,class:["test_candidate","tests_candidate"].includes(original.class)?"test_or_test_support_source":original.class,
      classification_normalization:["test_candidate","tests_candidate"].includes(original.class)?"ordinary test alias only; original snapshot unchanged":null};
    need(same(rebuilt,n),"only explicit note class alias changed");
  }
  const cm=get("CONTEXT_SOURCE_MANIFEST.json"),contexts=get("CROSS_BATCH_CONTEXT_READS.json");
  const cms=index(cm.files,"path","external context sources"),cri=index(input.context_sources,"path","context raw inputs");
  need(cms.size===6&&cri.size===6&&contexts.length===26&&cm.additional_whole_file_credit===0,"six external sources/26 context attempts/zero path credit");
  for(const [path,p]of cms) {
    const r=cri.get(path),t=tm.get(path);
    need(t&&t.sha===p.git_blob&&t.size===p.bytes&&r&&key(r)===key(p),"context fixed identity");
    need(p.additional_whole_file_credit===0&&r.additional_whole_file_credit===0&&p.normal_full_fetch_equal===true&&p.source_read_credit===0,"context no whole-file semantic credit");
    texts[path]=admit(p);need(admit(r)===texts[path],"context full raw source pin");lines[path]=split(texts[path]);
    need(lines[path].length===p.lines,"context whole raw line count");
  }
  const crm=index(contexts,"id","actual context attempts");let contextComplete=0,contextRejected=0;
  for(const r of contexts) {
    const source=cms.get(r.path)||files.get(r.path);
    need(source&&r.source_git_blob===source.git_blob,"context fixed or already-read source");
    need(Number.isInteger(r.start_line)&&r.start_line>=1&&Number.isInteger(r.end_line)&&r.start_line<=r.end_line&&r.end_line<=lines[r.path].length,"context bounds");
    const text=lines[r.path].slice(r.start_line-1,r.end_line).join(""),h=pinText(text);
    need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256,"context exact raw displayed range");
    need(r.complete_display_pending===false&&r.additional_source_coverage_credit===0&&r.context_only===true,"context zero additional coverage");
    if(r.display_complete===true){need(r.display_rejected!==true,"context accepted only");contextComplete++;}
    else {
      need(r.display_complete===false&&r.display_rejected===true&&typeof r.rejection_reason==="string"&&r.rejection_reason.includes("truncated"),"context rejection preserved");
      need(Array.isArray(r.replacement_ids)&&r.replacement_ids.length===1,"context explicit replacement");
      const q=crm.get(r.replacement_ids[0]);
      need(q&&q.display_complete===true&&q.path===r.path&&q.source_git_blob===r.source_git_blob&&q.start_line===r.start_line&&q.end_line===r.end_line&&q.range_bytes===r.range_bytes&&q.range_sha256===r.range_sha256,"context exact same-range full replacement");
      contextRejected++;
    }
  }
  need(contextComplete===23&&contextRejected===3,"23 complete/3 rejected context ranges");
  need(same(get("CONTEXT_REJECTED_HISTORY.json"),contexts.filter(x=>x.display_rejected)),"context original zero-credit history exact");
  const cov=get("CURRENT_COVERAGE.json"),prior=ext.previous_B48_coverage;
  const all=index(cov.current_reviewed_files,"path","candidate coverage"),old=index(prior.current_reviewed_files,"path","previous coverage");
  const formal=index(ext.formal_B36_FIXED_COVERAGE.current_reviewed_files,"path","formal fixed base");
  need(all.size===2443&&old.size===2393&&formal.size===1793,"exact candidate/prior/formal sizes");
  for(const [p,r]of old)need(all.has(p)&&key(all.get(p))===key(r),"unchanged inherited full source");
  for(const [p,r]of formal)need(old.has(p)&&key(old.get(p))===key(r),"formal base retained");
  for(const [p,r]of files)need(!old.has(p)&&all.has(p)&&key(all.get(p))===key(r),"new exact unique source");
  for(const [p,r]of all){const t=tm.get(p);need(t&&t.sha===r.git_blob&&t.size===r.bytes,"entire candidate in fixed tree");}
  need(same(cov.new_full_read_files,notes)&&cov.current_reviewed_path_count===2443&&cov.same_blob_inherited_count===2393&&
    cov.inherited_pending_root_count===600&&cov.formal_inherited_count===1793&&cov.root_formally_accepted_at_delivery===1793&&cov.new_50_root_review_pending===true,"formal vs candidate");
  need(cov.new_full_read_count===50&&cov.new_full_bytes===bytes&&cov.new_full_lines===lineCount&&same(cov.new_class_counts,classCounts)&&same(cov.new_semantic_role_counts,classCounts),"coverage exact new source/class totals");
  need(cov.remaining_repository_unique_paths===10193&&cov.whole_repository_audit_complete===false&&
    cov.repository_code_executed===false&&cov.tests_executed===false&&cov.ref_updated===false,"uncompleted scope/execution");
  const cp=get("CLASSIFICATION_PENDING.json"),pc=ext.previous_B48_classification;
  need(cp.unresolved_classification_count===25&&cp.unresolved_paths.length===25&&same(cp.unresolved_paths,pc.unresolved_paths)&&
    cp.new_unresolved_classification_count===0&&cp.exact_per_class_remaining===false,"inherited25 unresolved classes");
  need(cp.prior_candidate_path_count===2393&&cp.current_candidate_path_count===2443&&cp.exact_remaining_unique_paths===10193&&same(cp.new_known_class_counts,classCounts),"classification candidate counts");
  for(const [k,v]of Object.entries(prior.remaining_repository_class_counts_partial))
    need(cov.remaining_repository_class_counts_partial[k]===v-(classCounts[k]||0),"known class decrements only");
  need(cov.unallocated_class_decrements===25&&same(cov.remaining_hepta_class_counts,prior.remaining_hepta_class_counts)&&
    cov.unallocated_hepta_class_decrements===15&&cov.remaining_hepta_unique_paths===172,"Hepta prefix/class boundary unchanged");
  const dd=get("DD25_TRANSFER.json"),proof=ext.dd25_tree_proof,pdd=ext.previous_B48_DD25_transfer;
  need(proof.old_commit===input.source_commit&&proof.old_tree===input.source_tree&&proof.new_commit===dd.source_commit&&
    proof.new_tree===dd.source_tree&&proof.changed_leaf_blobs===4,"accepted exact changed4 proof identity");
  need(dd.proof_git_blob===input.external.dd25_tree_proof.git_blob&&dd.formal_coverage_git_blob===input.external.formal_B36_DD25_COVERAGE.git_blob&&
    dd.formal_accepted===1795&&dd.ROOT_candidate_acceptance===false&&dd.current7e606_transfer===false,"DD25 formal/proof boundary");
  need(same(dd.excluded_old_changed_blobs,pdd.excluded_old_changed_blobs)&&same(dd.included_original_accepted_DD25_changed_blobs,pdd.included_original_accepted_DD25_changed_blobs),"exact old/new changed mapping inherited");
  const expectedDD=new Map([...all].map(([p,r])=>[p,ident(r)]));
  for(const r of dd.excluded_old_changed_blobs){need(expectedDD.has(r.path)&&key(expectedDD.get(r.path))===key(r),"exclude exact old changed");expectedDD.delete(r.path);}
  for(const r of dd.included_original_accepted_DD25_changed_blobs)expectedDD.set(r.path,ident(r));
  const actualDD=index(ext.formal_B36_DD25_COVERAGE.current_reviewed_files.map(ident),"path","formal DD25");
  need(actualDD.size===1795,"formal DD25 accepted size");
  for(const r of dd.same_blob_candidate_new_to_formal){need(!actualDD.has(r.path),"unique new same-blob DD25 candidate");actualDD.set(r.path,ident(r));}
  need(expectedDD.size===2443&&actualDD.size===2443&&dd.author_candidate_count===2443&&dd.fixed_candidate_count===2443&&
    dd.same_blob_candidate_new_to_formal.length===648,"DD25 exact candidate sizes");
  for(const [p,r]of expectedDD)need(actualDD.has(p)&&key(actualDD.get(p))===key(r),"DD25 exact path mapping");
  sameRows(dd.this_batch_same_blob,manifest.files.map(ident),"this batch unchanged DD25");
  const next=get("NEXT_SCOPE_PLAN.json"),nextMap=index(next.files,"path","next fixed menu");let nextBytes=0;
  need(nextMap.size===50&&next.file_count===50&&next.whole_file_semantic_credit_awarded===false,"next fifty unread");
  for(const [p,r]of nextMap){const t=tm.get(p);need(!all.has(p)&&t&&t.sha===r.git_blob&&t.size===r.bytes,"next fixed unread source");nextBytes+=r.bytes;}
  need(nextBytes===763771&&next.total_bytes===nextBytes,"next byte total");
  const b=get("OBSERVATION_BOUNDARIES.json");
  need(b.formal_fixed===1793&&b.formal_DD25===1795&&b.author_candidate_fixed===2443&&b.author_candidate_DD25_snapshot===2443&&
    b.project_execution===0&&b.test_execution===0&&b.H_calls===0&&b.scientific_execution===0&&b.Git_ref_mutations===0&&
    b.local_materialized===false&&b.whole_repo_complete===false&&b.current_main_transfer===false,"explicit final boundaries");
  const findings=get("FINDINGS.json");
  need(findings.length===2&&b.ordinary_functional_findings===2&&same(findings.map(x=>x.id),["F49-01","F49-02"]),"two ordinary source-confirmed functional findings");
  for(const f of findings){
    const p=files.get(f.primary_path);
    need(p&&p.git_blob===f.primary_git_blob&&f.status==="source_confirmed_gap_not_runtime_reproduced","finding primary fixed source/scope");
    need(f.tests_executed===false&&f.production_postimage_created===false&&f.permission_or_fence_changes===false,"no fabricated execution or patch");
    for(const e of [{path:f.primary_path,git_blob:f.primary_git_blob,ranges:f.primary_ranges},...f.evidence]){
      const z=files.get(e.path)||cms.get(e.path);
      need(z&&z.git_blob===e.git_blob,"finding cited source exact");
      for(const [a,c]of e.ranges)need(Number.isInteger(a)&&Number.isInteger(c)&&a>=1&&c>=a&&c<=z.lines,"finding cited range bounds");
    }
  }
  const resolutions=get("OBSERVATION_RESOLUTION.json");
  need(resolutions.source_questions.length===2&&resolutions.source_questions.every((x,i)=>x.finding_id===findings[i].id&&x.runtime_reproduction===false),"original pending observations resolved only to static findings");
  need(resolutions.prior_B48_collab_status.status==="closed_no_new_defect_confirmed"&&resolutions.context_only_source_credit===0&&resolutions.source_execution===false,"prior collab consumer boundary resolved without new defect/execution");
  const predecessor=get("FORMAL_PREDECESSOR.json");
  need(predecessor.formal_batch===36&&predecessor.formal_fixed_paths===1793&&predecessor.formal_DD25_snapshot_paths===1795&&predecessor.pending_previous_batch===48&&predecessor.pending_previous_paths===2393&&predecessor.pending_previous_coverage===input.external.previous_B48_coverage.git_blob&&predecessor.ROOT_REVIEW===input.external.formal_B36_ROOT_REVIEW.git_blob,"formal predecessor and candidate predecessor distinct");
  return {schema:"hepta-b49-author-metadata-result-v1",normal:true,checks,source_commit:input.source_commit,source_tree:input.source_tree,
    source_files:50,source_bytes:bytes,source_lines:lineCount,displayed_attempts:141,complete_segments:complete,rejected_segments:rejected,rejected_credit:0,pending_displays:0,
    context_sources:6,context_complete:contextComplete,context_rejected:contextRejected,context_new_path_credit:0,source_fetches:50,inherited_candidate:2393,new_unique:50,
    fixed_candidate:2443,DD25_candidate:2443,formal_fixed:1793,formal_DD25_snapshot:1795,next_unread_files:50,next_unread_bytes:nextBytes,
    classification_unresolved:25,full_repository_complete:false,project_or_science_or_native_execution:false,H_calls:0,ref_mutations:0,
    author_metadata_only:true,independent_ROOT_acceptance:false,distinct_full_text_pins_verified:seen.size,
    limitation:"Exact byte/range/set consistency does not independently prove semantic understanding or runtime correctness."};
}

"use strict";
/* B54 finite metadata only. Every repository source stays an opaque UTF-8 string. */
function verifyBatch54(input, blobs, pinText) {
  let checks=0;
  const need=(v,m)=>{checks++;if(!v)throw Error("B54 metadata "+checks+": "+m);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const lines=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
  const ident=p=>({path:p.path,git_blob:p.git_blob,bytes:p.bytes});
  const key=p=>p.path+"\0"+p.git_blob+"\0"+p.bytes;
  const admitted=new Map();
  function admit(p) {
    need(p&&/^[0-9a-f]{40}$/.test(p.git_blob)&&/^[0-9a-f]{64}$/.test(p.sha256)&&Number.isSafeInteger(p.bytes),"pin");
    const raw=blobs[p.git_blob];need(typeof raw==="string","complete string");
    if(!admitted.has(p.git_blob))admitted.set(p.git_blob,pinText(raw));
    const got=admitted.get(p.git_blob);
    need(got.git_blob===p.git_blob&&got.sha256===p.sha256&&got.bytes===p.bytes,"exact bytes");
    return raw;
  }
  function index(a,f,label) {
    need(Array.isArray(a),label+" array");const m=new Map();
    for(const p of a){need(p&&typeof p[f]==="string"&&!m.has(p[f]),label+" unique");m.set(p[f],p);}
    return m;
  }
  function identities(a,b,label) {
    const am=index(a,"path",label+" left"),bm=index(b,"path",label+" right");
    need(am.size===bm.size,label+" cardinality");
    for(const[path,p]of am)need(bm.has(path)&&key(p)===key(bm.get(path)),label+" identity");
  }
  need(input.schema==="hepta-b54-metadata-input-v1","input schema");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed tree");
  need(input.project_source_execution===false&&input.H_calls===0&&input.science_runs===0&&input.ref_mutations===0&&input.local_exact===false,"execution boundary");
  admit(input.verifier);admit(input.ordinary_file_integrity_helper);
  const dt=new Map();for(const[name,p]of index(input.documents,"filename","documents"))dt.set(name,admit(p));
  const doc=name=>{need(dt.has(name),"required doc "+name);return JSON.parse(dt.get(name));};
  const ex={};for(const[name,p]of Object.entries(input.external))ex[name]=JSON.parse(admit(p));
  const tree=index(ex.fixed_tree.entries.filter(x=>x.type==="blob"),"path","catalog");
  need(tree.size===12636&&ex.fixed_tree.commit===input.source_commit&&ex.fixed_tree.root_tree===input.source_tree,"fixed whole tree");
  const scope=doc("FIXED_SCOPE_INPUT.json"),manifest=doc("SOURCE_IDENTITY_MANIFEST.json"),notes=doc("SOURCE_READ_NOTES.json").notes;
  const sm=index(manifest.files,"path","manifest"),nm=index(notes,"path","notes"),im=index(input.sources,"path","inputs");
  need(sm.size===50&&nm.size===50&&im.size===50&&scope.file_count===50&&scope.total_bytes===508520,"fixed50");
  identities(scope.files,manifest.files,"menu");
  const sl={},classes={},roles={},known={},hepta={};let totalBytes=0,totalLines=0;
  for(const[path,p]of sm) {
    const t=tree.get(path),n=nm.get(path);
    need(t&&t.sha===p.git_blob&&t.size===p.bytes,"original source tree");
    need(im.has(path)&&key(im.get(path))===key(p),"input identity");
    const raw=admit(p);need(admit(im.get(path))===raw,"source bytes");
    sl[path]=lines(raw);need(sl[path].length===p.lines&&p.normal_fullfetch===true,"source EOF");
    need(n&&key(n)===key(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note identity");
    need(n.semantic_read_complete===true&&n.read_credit===1&&n.normal_fullfetch===true,"semantic assertion");
    need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>20&&typeof n.product_chain_zh==="string"&&n.product_chain_zh.length>10&&Array.isArray(n.limitations)&&n.limitations.length>0,"substantive note");
    const pending=/^(qualification|qa)\//.test(path),isHepta=/^codex-rs\/hepta-/.test(path);
    need(n.original_classification_pending===pending&&n.hepta===isHepta,"classification boundary");
    if(pending)need(n.class==="original_classifier_pending","pending class");
    else known[n.class]=(known[n.class]||0)+1;
    classes[n.class]=(classes[n.class]||0)+1;roles[n.author_read_label]=(roles[n.author_read_label]||0)+1;
    if(isHepta)hepta[n.class]=(hepta[n.class]||0)+1;
    totalBytes+=p.bytes;totalLines+=p.lines;
  }
  need(totalBytes===508520&&totalLines===12173&&manifest.total_bytes===totalBytes&&manifest.total_lines===totalLines,"complete totals");
  need(classes.implementation_candidate===5&&classes.test_or_test_support_source===15&&classes.original_classifier_pending===30&&Object.keys(classes).length===3,"class counts");
  need(roles.implementation_candidate===16&&roles.test_or_test_support_source===34&&Object.keys(roles).length===2,"semantic roles");
  need(hepta.implementation_candidate===4&&Object.keys(hepta).length===1,"four Hepta paths");
  const ledger=doc("COMPLETE_READ_LEDGER.json"),plans=doc("RANGE_PLAN.final.json"),reads=ledger.reads;
  const pm=index(plans.original,"planned_id","plans"),rm=index(reads,"id","reads");
  need(plans.original.length===122&&plans.replacements.length===0&&pm.size===122&&rm.size===122,"122 complete ranges");
  const fields=["path","git_blob","start_line","end_line","range_bytes","range_sha256"];
  for(const r of reads) {
    const p=pm.get(r.planned_id),s=sm.get(r.path);
    need(p&&r.id===r.planned_id&&fields.every(k=>same(r[k],p[k])),"exact plan");
    need(s&&s.git_blob===r.git_blob&&Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=s.lines,"range bounds");
    const h=pinText(sl[r.path].slice(r.start_line-1,r.end_line).join(""));
    need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256,"range bytes");
    need(r.display_complete===true&&r.complete_display_pending===false&&r.read_credit===1&&!r.display_rejected,"visible completed range");
  }
  need(ledger.complete_count===122&&ledger.rejected_count===0&&ledger.rejected_credit===0,"main ledger totals");
  need(doc("REJECTED_READ_HISTORY.json").reads.length===0&&doc("REJECTED_READ_HISTORY.json").credited===0,"no main rejection credit");
  for(const[path,n]of nm) {
    const rs=reads.filter(r=>r.path===path).sort((a,b)=>a.start_line-b.start_line);
    need(same(n.read_ids,rs.map(r=>r.id))&&same(n.read_ranges,rs.map(r=>[r.start_line,r.end_line])),"note exact read set");
    let cursor=1;for(const r of rs){need(r.start_line===cursor,"no gaps/overlap");cursor=r.end_line+1;}
    need(cursor===n.lines+1,"full file covered once");
  }
  const fetches=index(doc("SOURCE_FETCH_LEDGER.actual.json"),"path","source fetches");
  need(fetches.size===50,"50 fetch receipts");
  for(const[path,p]of fetches)need(sm.has(path)&&key(sm.get(path))===key(p)&&p.normal_fullfetch===true&&p.semantic_read_credit===0,"fetch not read credit");
  const cx=doc("CROSS_CONTEXT_PINMAP.json"),ctx=index(input.reused_documents,"git_blob","reused context");
  need(cx.additional_unique_credit===0&&cx.new_full_file_credit===0&&cx.new_research_execution===0&&cx.documents.length===4&&cx.separate_F52_build_maintenance.length===4,"context separate");
  for(const p of [...cx.documents,...cx.separate_F52_build_maintenance]){const q=ctx.get(p.git_blob);need(q&&q.bytes===p.bytes&&q.sha256===p.sha256,"reused context pin");need(admit(p)===admit(q),"context text");}
  const cp=cx.additional_source;need(cp.path==="qualification/memory-cell-v6/v6/learning.py"&&cp.new_unique_credit===0,"reused source");
  need(admit(cp)===admit(input.reused_source),"reused full bytes");
  const cc=doc("CROSS_CONTEXT_READ_LEDGER.json");
  need(cc.additional_unique_credit===0&&cc.new_full_file_credit===0&&cc.rejected_credit===0&&cc.reads.length===3,"reused context ledger");
  need(cc.reads[0].display_complete===false&&cc.reads[0].read_credit===0&&cc.reads[0].unique_credit===0,"old context rejected zero");
  need(cc.reads[1].start_line===1&&cc.reads[1].end_line===80&&cc.reads[2].start_line===81&&cc.reads[2].end_line===130,"context replacements");
  for(const r of cc.reads.slice(1))need(r.display_complete===true&&r.pending===false&&r.unique_credit===0,"new context no unique credit");
  const old=ex.previous_B53_coverage,oldcl=ex.previous_B53_classification,cov=doc("CURRENT_COVERAGE.json"),cl=doc("CLASSIFICATION_PENDING.json");
  const om=index(old.current_reviewed_files,"path","old coverage"),un=index(cov.current_reviewed_files,"path","new coverage");
  need(om.size===2643&&un.size===2693&&cov.same_blob_inherited_count===2643&&cov.current_reviewed_path_count===2693,"coverage union");
  need(cov.prior_coverage_git_blob===input.external.previous_B53_coverage.git_blob,"predecessor");
  for(const[path,p]of om)need(un.has(path)&&same(un.get(path),p),"inherited unchanged");
  for(const[path,n]of nm)need(!om.has(path)&&un.has(path)&&same(un.get(path),{...n,scope:"B54_full_semantic_source_read_fixed9b849_pending_ROOT"}),"new row once");
  identities(cov.new_full_read_files,notes,"new50 notes");
  for(const[path,p]of un){const t=tree.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"whole union fixed identity");}
  need(cov.new_full_read_count===50&&cov.new_full_bytes===totalBytes&&cov.new_full_lines===totalLines,"coverage new totals");
  need(cov.formal_inherited_count===1793&&cov.root_formally_accepted_at_delivery===1793&&cov.inherited_pending_root_count===850&&cov.new_50_root_review_pending===true,"formal unchanged");
  need(cov.remaining_repository_unique_paths===9943&&12636-un.size===9943&&cov.whole_repository_audit_complete===false,"remaining paths");
  need(same(cov.new_class_counts,classes)&&same(cov.new_semantic_role_counts,roles)&&same(cov.new_hepta_class_counts,hepta),"classes/roles separated");
  for(const[k,v]of Object.entries(old.remaining_repository_class_counts_partial))need(cov.remaining_repository_class_counts_partial[k]===v-(known[k]||0),"known debit");
  for(const[k,v]of Object.entries(old.remaining_hepta_class_counts))need(cov.remaining_hepta_class_counts[k]===v-(hepta[k]||0),"known Hepta debit");
  need(cov.remaining_hepta_unique_paths===168&&cov.unallocated_hepta_class_decrements===15,"Hepta remaining");
  need(cov.unallocated_class_decrements===82&&cov.exact_per_class_remaining===false&&cl.unresolved_classification_count===82&&cl.new_unresolved_classification_count===30,"82 class pending");
  need(cl.unresolved_paths.length===82&&same(cl.unresolved_paths.slice(0,52),oldcl.unresolved_paths),"old class pending retained");
  identities(cl.unresolved_paths.slice(52),notes.filter(n=>n.original_classification_pending),"new pending");
  need(cl.exact_remaining_unique_paths===9943&&cl.current_candidate_path_count===2693&&same(cl.new_known_class_counts,known),"class totals");
  const formal=ex.formal_B36_FIXED_COVERAGE,receipt=ex.formal_B36_ROOT_REVIEW;
  need(formal.current_reviewed_files.length===1793&&receipt.normal===true&&receipt.cumulative_accepted_paths===1793&&receipt.accepted_fixed_coverage_git_blob===input.external.formal_B36_FIXED_COVERAGE.git_blob,"formal receipt");
  for(const p of formal.current_reviewed_files)need(un.has(p.path)&&key(un.get(p.path))===key(p),"formal fixed retained");
  const proof=ex.dd25_tree_proof,dd=doc("DD25_TRANSFER.json"),fd=ex.formal_B36_DD25_COVERAGE,oldDd=ex.previous_B53_DD25_transfer;
  need(proof.old_commit===input.source_commit&&proof.old_tree===input.source_tree&&proof.new_commit===dd.source_commit&&proof.new_tree===dd.source_tree&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"DD25 proof");
  const changes=proof.levels.flatMap(x=>x.changed).filter(x=>x.old.type==="blob"),ch=index(changes,"path","changed leaves");
  need(ch.size===4&&fd.current_reviewed_path_count===1795&&fd.root_review_pending===false,"formal DD25");
  const excluded=[],included=[],projected=[];
  for(const[path,p]of un){const c=ch.get(path);if(c){need(p.git_blob===c.old.sha&&p.bytes===c.old.size,"changed old excluded");excluded.push(ident(p));}else projected.push(ident(p));}
  for(const c of changes){const p=fd.current_reviewed_files.find(x=>x.path===c.path);need(p&&p.git_blob===c.new.sha&&p.bytes===c.new.size,"accepted new replacement");included.push(ident(p));projected.push(ident(p));}
  identities(excluded,dd.excluded_old_changed_blobs,"excluded prompts");identities(included,dd.included_original_accepted_DD25_changed_blobs,"included prompts");
  const fdm=index(fd.current_reviewed_files,"path","formal DD25 rows"),proj=index(projected,"path","candidate DD25");
  need(proj.size===2693&&dd.author_candidate_count===2693&&dd.fixed_candidate_count===2693&&dd.formal_accepted===1795&&dd.ROOT_candidate_acceptance===false&&dd.current7e606_transfer===false,"candidate DD25 boundary");
  for(const[path,p]of fdm)need(proj.has(path)&&key(proj.get(path))===key(p),"formal DD25 unchanged");
  identities(projected.filter(p=>!fdm.has(p.path)),dd.same_blob_candidate_new_to_formal,"pending DD25 exact");
  need(dd.same_blob_candidate_new_to_formal.length===898,"898 pending DD25");
  identities([...oldDd.same_blob_candidate_new_to_formal,...notes.map(ident)],dd.same_blob_candidate_new_to_formal,"pending DD25 predecessor union");
  identities(notes,dd.this_batch_same_blob,"new same blob");for(const n of notes)need(!ch.has(n.path),"no new changed prompt");
  const next=doc("NEXT_SCOPE_PLAN.json"),nx=index(next.files,"path","next50");let nb=0;
  need(nx.size===50&&next.file_count===50&&next.whole_file_semantic_credit_awarded===0&&next.source_commit===input.source_commit&&next.source_tree===input.source_tree,"next unread");
  for(const[path,p]of nx){const t=tree.get(path);need(!un.has(path)&&t&&t.sha===p.git_blob&&t.size===p.bytes,"next original identity");nb+=p.bytes;}
  need(nb===510585&&next.total_bytes===nb,"next bytes");
  const fs=doc("FINDINGS.json"),ob=doc("OBSERVATION_RESOLUTION.json"),bounds=doc("OBSERVATION_BOUNDARIES.json");
  need(fs.findings.length===2&&fs.runtime_failure_claimed===false&&fs.project_or_reproducer_execution===false&&fs.new_source_postimages_created===false,"two static findings");
  for(const f of fs.findings)need(f.executed===false&&sm.has(f.path),"finding source/no execution");
  need(ob.observations.length===4&&ob.observations.some(x=>x.id==="P54-01-resolution"&&x.status==="resolved_intended_producer_contract_no_fix"),"resolved contract retained");
  need(bounds.source_postimages_created===0&&bounds.tests_executed===0&&bounds.H_calls===0&&bounds.scientific_executions===0&&bounds.project_executions===0&&bounds.ref_writes===0&&bounds.local_exact===false,"zero execution");
  need(doc("FORMAL_PREDECESSOR.json").root_accepted_fixed===1793,"formal not advanced");
  for(const[sha,h]of admitted)need(same(pinText(blobs[sha]),h),"admitted postimages unchanged");
  return {schema:"hepta-b54-metadata-result-v1",normal:true,checks,source_files:50,source_bytes:totalBytes,source_lines:totalLines,complete_segments:122,rejected_segments:0,rejected_credit:0,reused_context_rejected:1,reused_context_completed:2,context_unique_credit:0,candidate_fixed:2693,candidate_DD25:2693,formal_fixed:1793,formal_DD25_snapshot:1795,remaining_paths:9943,class_uncertainty:82,next_paths:50,next_bytes:nb,unique_admitted_blobs:admitted.size,all_admitted_postimages_verified:true,ROOT_acceptance:false,project_code_execution:false,tests_execution:false,H_calls:0,science_runs:0,ref_writes:0,local_exact:false};
}

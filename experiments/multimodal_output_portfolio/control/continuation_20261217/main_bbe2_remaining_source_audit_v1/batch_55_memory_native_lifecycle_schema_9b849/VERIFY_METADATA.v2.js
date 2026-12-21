"use strict";
/* Finite B55 metadata only. Repository sources remain opaque UTF-8 strings. */
function verifyBatch55(input, blobs, pinText) {
  let checks=0;
  const need=(v,m)=>{checks++;if(!v)throw Error("B55 metadata "+checks+": "+m);};
  const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const identity=x=>({path:x.path,git_blob:x.git_blob,bytes:x.bytes});
  const identityKey=x=>x.path+"\0"+x.git_blob+"\0"+x.bytes;
  const split=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
  const hashes=new Map();
  function admit(p) {
    need(p&&/^[0-9a-f]{40}$/.test(p.git_blob)&&/^[0-9a-f]{64}$/.test(p.sha256)&&Number.isSafeInteger(p.bytes),"pin shape");
    const raw=blobs[p.git_blob];need(typeof raw==="string","full string present");
    if(!hashes.has(p.git_blob))hashes.set(p.git_blob,pinText(raw));
    const q=hashes.get(p.git_blob);
    need(q.git_blob===p.git_blob&&q.sha256===p.sha256&&q.bytes===p.bytes,"full identity");
    return raw;
  }
  function unique(a,key,label) {
    need(Array.isArray(a),label+" array");const out=new Map();
    for(const x of a){const k=key(x);need(!out.has(k),label+" unique");out.set(k,x);}return out;
  }
  const docs=unique(input.documents,x=>x.filename,"document");
  for(const p of input.documents){need(p.normal_create&&p.normal_fullfetch&&!p.local_exact,"normal immutable document");admit(p);}
  function json(name){const p=docs.get(name);need(!!p,"document "+name);return JSON.parse(admit(p));}
  const ext={};for(const [name,p]of Object.entries(input.external))ext[name]=JSON.parse(admit(p));
  need(input.project_source_execution===false&&input.tests_executed===false&&input.H_calls===0&&input.ref_mutations===0,"execution boundary");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed version");
  const cat=ext.catalog;
  need(cat.complete&&cat.commit===input.source_commit&&cat.root_tree===input.source_tree,"complete catalog");
  const cb=cat.entries.filter(x=>x.type==="blob"),catalog=unique(cb,x=>x.path,"catalog");
  need(cb.length===12636,"catalog count");
  const receipt=ext.root_receipt,parent=ext.root_coverage;
  need(receipt.normal&&receipt.fixed_commit===input.source_commit&&receipt.fixed_tree===input.source_tree,"ROOT receipt");
  need(receipt.cumulative_accepted_paths===2693&&receipt.new_accepted_paths===900&&receipt.rejected_read_credit===0,"accepted parent");
  need(receipt.accepted_coverage_git_blob===input.external.root_coverage.git_blob,"receipt parent identity");
  need(parent.current_reviewed_path_count===2693&&parent.root_formally_accepted_at_delivery===2693,"parent formal count");
  const old=unique(parent.current_reviewed_files,x=>x.path,"parent");
  need(old.size===2693&&parent.new_full_read_files.length===900,"parent shapes");
  const scope=json("FIXED_SCOPE_INPUT.json"),manifest=json("SOURCE_IDENTITY_MANIFEST.json");
  const sf=unique(scope.files,x=>x.path,"scope"),sources=unique(input.sources,x=>x.path,"source");
  need(sf.size===50&&sources.size===50&&manifest.file_count===50,"new file count");
  const mf=unique(manifest.files,x=>x.path,"manifest");
  const lineArrays=new Map();let bytes=0,lines=0;
  for(const [path,p]of sources){
    need(sf.has(path)&&mf.has(path)&&!old.has(path),"new source membership");
    need(identityKey(p)===identityKey(sf.get(path))&&identityKey(p)===identityKey(mf.get(path)),"scope/source identity");
    const c=catalog.get(path);need(!!c&&c.sha===p.git_blob&&c.size===p.bytes,"fixed catalog source");
    const raw=admit(p),ls=split(raw);need(ls.length===p.lines&&ls.join("")===raw,"complete line split");
    need(mf.get(path).normal_fullfetch===true&&mf.get(path).sha256===p.sha256&&mf.get(path).lines===p.lines,"manifest normal exact");
    lineArrays.set(path,ls);bytes+=p.bytes;lines+=p.lines;
  }
  need(bytes===510585&&lines===13141&&scope.total_bytes===bytes&&manifest.total_bytes===bytes&&manifest.total_lines===lines,"new totals");
  const ledger=json("COMPLETE_READ_LEDGER.json"),plan=json("RANGE_PLAN.final.json"),history=json("REJECTED_READ_HISTORY.json");
  const pm=unique(plan.plan,x=>x.planned_id,"plan"),rm=unique(ledger.reads,x=>x.id,"read");
  need(pm.size===133&&rm.size===133&&plan.original_count===120&&plan.total_count===133,"range menu");
  const complete=[],rejected=[];
  for(const r of ledger.reads){
    const p=pm.get(r.id),s=sources.get(r.path);need(!!p&&!!s,"range identity exists");
    for(const key of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(r[key]===p[key],"range planned field "+key);
    need(Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=s.lines,"range endpoints");
    need(r.git_blob===s.git_blob&&!r.complete_display_pending,"range source and no pending");
    const part=lineArrays.get(r.path).slice(r.start_line-1,r.end_line).join(""),q=pinText(part);
    need(q.bytes===r.range_bytes&&q.sha256===r.range_sha256,"range exact bytes");
    if(r.display_complete){need(r.read_credit===1&&!r.rejection_reason,"complete credit");complete.push(r);}
    else {need(r.read_credit===0&&typeof r.rejection_reason==="string"&&r.replacement_ids.length>0,"rejected zero credit");rejected.push(r);}
  }
  need(complete.length===127&&rejected.length===6&&ledger.complete_count===127&&ledger.rejected_count===6&&ledger.rejected_credit===0,"read totals");
  need(same(history.rejected,rejected)&&history.rejected_credit===0&&history.no_raw_receipt_reconstruction===true,"rejection history");
  let replacements=0;
  for(const r of rejected){
    let cursor=r.start_line,joined="";
    for(const id of r.replacement_ids){const q=rm.get(id);need(q&&q.display_complete&&q.read_credit===1&&q.replaces_rejected===r.id,"replacement credit");
      need(q.path===r.path&&q.git_blob===r.git_blob&&q.start_line===cursor,"replacement adjacency");cursor=q.end_line+1;
      joined+=lineArrays.get(q.path).slice(q.start_line-1,q.end_line).join("");replacements++;}
    need(cursor===r.end_line+1&&joined===lineArrays.get(r.path).slice(r.start_line-1,r.end_line).join(""),"replacement exact span");
  }
  need(replacements===13&&history.replacement_count===13,"replacement count");
  const notes=json("SOURCE_READ_NOTES.json").notes,nm=unique(notes,x=>x.path,"note");
  need(nm.size===50,"note count");let creditedLines=0;
  for(const [path,p]of sources){
    const n=nm.get(path);need(n&&n.semantic_read_complete&&n.read_credit===1,"complete semantic note");
    need(identityKey(n)===identityKey(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note source");
    const rs=complete.filter(x=>x.path===path).sort((a,b)=>a.start_line-b.start_line);let cursor=1;
    for(const r of rs){need(r.start_line===cursor,"complete contiguous coverage");cursor=r.end_line+1;creditedLines+=r.end_line-r.start_line+1;}
    need(cursor===p.lines+1,"complete EOF");
    need(same(n.read_ids,rs.map(x=>x.id))&&same(n.read_ranges,rs.map(x=>[x.start_line,x.end_line])),"note/range binding");
    need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>0&&typeof n.product_chain_zh==="string"&&(typeof n.limitations==="string"&&n.limitations.length>0||Array.isArray(n.limitations)&&n.limitations.length>0&&n.limitations.every(x=>typeof x==="string"&&x.length>0)),"semantic fields exist");
  }
  need(creditedLines===13141,"single credit per line");
  const snapshot=json("RECOVERY_SNAPSHOT_05_COMPLETE.json");
  need(same(snapshot.notes,notes)&&same(snapshot.reads,ledger.reads),"final snapshot exact");
  const coverage=json("CURRENT_COVERAGE.accepted_predecessor_v2.json"),all=unique(coverage.current_reviewed_files,x=>x.path,"union");
  need(all.size===2743&&coverage.current_reviewed_path_count===2743&&coverage.formal_inherited_count===2693&&coverage.root_formally_accepted_at_delivery===2693,"current counts");
  need(coverage.prior_coverage_git_blob===input.external.root_coverage.git_blob&&coverage.prior_root_review_git_blob===input.external.root_receipt.git_blob,"actual parent pins");
  need(coverage.new_50_root_review_pending&&!coverage.whole_repository_audit_complete&&!coverage.repository_code_executed&&!coverage.tests_executed&&!coverage.ref_updated,"coverage boundary");
  for(const [path,p]of old)need(all.has(path)&&identityKey(all.get(path))===identityKey(p),"inherited source identity");
  for(const [path,p]of sources)need(all.has(path)&&identityKey(all.get(path))===identityKey(p),"new union source");
  for(const [path,p]of all){const c=catalog.get(path);need(c&&c.sha===p.git_blob&&c.size===p.bytes,"all fixed tree membership");}
  need(same(coverage.new_full_read_files,notes)&&coverage.remaining_repository_unique_paths===9893,"union/new notes");
  const classification=json("CLASSIFICATION_PENDING.json");
  const pending=notes.filter(x=>x.original_classification_pending),priorPending=ext.prior_classification.unresolved_paths;
  need(pending.length===38&&priorPending.length===86&&classification.unresolved_classification_count===124,"class pending counts");
  const un=unique(classification.unresolved_paths,x=>x.path,"unresolved");
  need(un.size===124&&classification.exact_per_class_remaining===false&&coverage.exact_per_class_remaining===false,"pending no false precision");
  for(const p of [...priorPending,...pending])need(un.has(p.path)&&un.get(p.path).git_blob===p.git_blob,"pending union");
  const newClasses=notes.reduce((a,n)=>(a[n.class]=(a[n.class]||0)+1,a),{});
  need(newClasses.implementation_candidate===8&&newClasses.test_or_test_support_source===4&&newClasses.original_classifier_pending===38,"known classes");
  need(coverage.unallocated_class_decrements===124&&coverage.unallocated_hepta_class_decrements===50,"class debts");
  need(cb.filter(x=>x.path.startsWith("codex-rs/hepta-")&&!all.has(x.path)).length===137&&coverage.remaining_hepta_unique_paths===137,"hepta exact path count");
  const dd=json("DD25_TRANSFER.json");
  need(dd.author_candidate_count===2743&&dd.fixed_candidate_count===2743&&dd.formal_accepted===1795&&!dd.ROOT_candidate_acceptance&&!dd.current_main_transfer,"DD25 boundary");
  const changed=unique(dd.excluded_old_changed_blobs,x=>x.path,"DD25 old changed"),replacement=unique(dd.included_original_accepted_DD25_changed_blobs,x=>x.path,"DD25 replacement");
  need(changed.size===4&&replacement.size===4,"DD25 changed set");
  const parentNew=new Set(parent.new_full_read_files.map(x=>x.path));
  const ddFormal=new Map([...old].filter(([path])=>!parentNew.has(path)&&!changed.has(path)).map(([path,x])=>[path,identity(x)]));
  for(const [path,x]of replacement)ddFormal.set(path,identity(x));
  need(ddFormal.size===1795,"derive original DD25 formal set");
  const newDD=unique(dd.same_blob_candidate_new_to_formal,x=>x.path,"DD25 new");
  need(newDD.size===948,"DD25 candidate increment");
  for(const [path,p]of newDD){need(!ddFormal.has(path)&&!changed.has(path)&&all.has(path)&&identityKey(all.get(path))===identityKey(p),"DD25 exact new source");ddFormal.set(path,identity(p));}
  need(ddFormal.size===2743,"DD25 union");
  for(const [path,p]of all){const want=replacement.get(path)||p;need(ddFormal.has(path)&&identityKey(ddFormal.get(path))===identityKey(want),"DD25 complete mapping");}
  need(same([...unique(dd.this_batch_same_blob,x=>x.path,"DD25 this batch").values()].map(identity),notes.map(identity).sort((a,b)=>a.path<b.path?-1:1)),"DD25 batch mapping");
  const next=json("NEXT_SCOPE_PLAN.final.json"),nextM=unique(next.files,x=>x.path,"next scope");
  need(nextM.size===50&&next.whole_file_semantic_credit_awarded===0&&next.previous_paths_formally_root_accepted===2693&&next.previous_paths_after_batch55_candidate===2743,"next boundary");
  let nb=0;for(const [path,p]of nextM){const c=catalog.get(path);need(!all.has(path)&&c&&c.sha===p.git_blob&&c.size===p.bytes,"next unread exact");nb+=p.bytes;}
  need(nb===275873&&next.total_bytes===nb,"next total");
  const findings=json("FINDINGS.json");need(findings.findings.length===2&&!findings.execution&&!findings.postimages_created,"findings boundary");
  return {schema:"hepta-b55-metadata-result-v1",status:"NORMAL",checks,source_commit:input.source_commit,source_tree:input.source_tree,new_sources:50,new_bytes:bytes,new_lines:lines,complete_ranges:127,rejected_ranges:6,rejected_credit:0,replacement_ranges:replacements,formal_fixed_predecessor:2693,candidate_fixed:2743,DD25_formal_snapshot:1795,DD25_candidate:2743,classification_pending:124,remaining_unique_paths:9893,next_scope_paths:50,next_scope_bytes:nb,prior900_source_ranges_reexecuted:false,source_strings_executed:false,repository_tests:0,H_calls:0,ref_mutations:0,local_exact:false};
}

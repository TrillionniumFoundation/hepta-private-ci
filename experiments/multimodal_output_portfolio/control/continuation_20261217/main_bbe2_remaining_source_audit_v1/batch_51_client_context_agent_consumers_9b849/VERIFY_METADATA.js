"use strict";
/* B51 metadata verifier. All project source is opaque UTF-8 text. No project evaluation, imports, AST, tests, H, or refs. */
function verifyBatch51(input, blobs, pinText) {
  let checks = 0;
  const need = (ok, why) => { checks++; if (!ok) throw Error("B51 metadata " + checks + ": " + why); };
  const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);
  const linesOf = text => text.match(/[^\n]*\n|[^\n]+$/g) || [];
  const ident = x => ({path:x.path,git_blob:x.git_blob,bytes:x.bytes});
  const identKey = x => x.path+"\0"+x.git_blob+"\0"+x.bytes;
  const admitted = new Map();
  function admit(pin) {
    need(pin && /^[0-9a-f]{40}$/.test(pin.git_blob) && /^[0-9a-f]{64}$/.test(pin.sha256) && Number.isSafeInteger(pin.bytes),"pin shape");
    const text = blobs[pin.git_blob]; need(typeof text === "string","complete raw blob");
    let actual = admitted.get(pin.git_blob);
    if (!actual) { actual=pinText(text); admitted.set(pin.git_blob,actual); }
    need(actual.git_blob===pin.git_blob && actual.sha256===pin.sha256 && actual.bytes===pin.bytes,"full byte identity "+pin.git_blob);
    return text;
  }
  function index(rows, field, name) {
    need(Array.isArray(rows),name+" rows"); const result=new Map();
    for (const row of rows) { need(row && typeof row[field]==="string" && !result.has(row[field]),name+" unique"); result.set(row[field],row); }
    return result;
  }
  function equalIdentities(left,right,name) {
    const a=index(left,"path",name+" left"),b=index(right,"path",name+" right");need(a.size===b.size,name+" size");
    for(const [path,row]of a)need(b.has(path)&&identKey(row)===identKey(b.get(path)),name+" exact "+path);
  }
  need(input.schema==="hepta-b51-metadata-input-v1","input schema");
  need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed source");
  need(input.project_source_execution===false&&input.H_calls===0&&input.science_runs===0&&input.ref_mutations===0&&input.local_exact===false,"static scope");
  admit(input.verifier); admit(input.ordinary_file_integrity_helper);
  const docs=index(input.documents,"filename","documents"),docText=new Map();
  for(const [name,pin]of docs)docText.set(name,admit(pin));
  const get=name=>{need(docText.has(name),"required document "+name);return JSON.parse(docText.get(name));};
  const ext={};for(const [name,pin]of Object.entries(input.external))ext[name]=JSON.parse(admit(pin));
  const tree=ext.fixed_tree.entries.filter(x=>x.type==="blob"),tm=index(tree,"path","fixed tree");
  need(tm.size===12636,"complete fixed blob catalog");
  const manifest=get("SOURCE_IDENTITY_MANIFEST.json"),scope=get("FIXED_SCOPE_INPUT.json"),notes=get("SOURCE_READ_NOTES.json").notes;
  const fm=index(manifest.files,"path","source manifest"),nm=index(notes,"path","notes"),sm=index(input.sources,"path","input sources");
  need(fm.size===50&&nm.size===50&&sm.size===50&&scope.file_count===50&&scope.total_bytes===623554,"fixed50");
  equalIdentities(scope.files,manifest.files,"scope sources");
  const sourceLines={},classes={};let bytes=0,lineCount=0;
  for(const [path,p]of fm) {
    const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"source fixed blob");
    need(sm.has(path)&&identKey(sm.get(path))===identKey(p),"input source same");
    const text=admit(p);need(admit(sm.get(path))===text,"source input full bytes");
    const ls=linesOf(text);sourceLines[path]=ls;need(ls.length===p.lines&&p.normal_fullfetch===true,"source complete lines");
    const n=nm.get(path);need(n&&identKey(n)===identKey(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note source identity");
    need(n.semantic_read_complete===true&&n.read_credit===1&&n.normal_fullfetch===true,"full note credit");
    need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>20&&typeof n.product_chain_zh==="string"&&Array.isArray(n.limitations)&&n.limitations.length>0,"semantic note exists");
    need(n.class===p.class&&n.hepta===false,"class and no Hepta prefix");
    classes[n.class]=(classes[n.class]||0)+1;bytes+=p.bytes;lineCount+=p.lines;
  }
  need(bytes===623554&&lineCount===17535&&manifest.total_bytes===bytes&&manifest.total_lines===lineCount,"complete source totals");
  need(classes.implementation_candidate===33&&classes.test_or_test_support_source===17&&Object.keys(classes).length===2,"33 implementation17 test");
  const ledger=get("COMPLETE_READ_LEDGER.json"),reads=ledger.reads,plans=get("RANGE_PLAN.final.json");
  const pm=index([...plans.original,...plans.replacements],"planned_id","range plan"),rm=index(reads,"id","reads");
  need(plans.original.length===127&&plans.replacements.length===2&&reads.length===129&&pm.size===129,"finite range menu");
  let complete=0,rejected=0;
  const fields=["path","git_blob","start_line","end_line","range_bytes","range_sha256"];
  for(const r of reads) {
    const p=pm.get(r.planned_id),f=fm.get(r.path);need(p&&r.id===r.planned_id&&fields.every(k=>same(r[k],p[k])),"range planned identity");
    need(f&&r.git_blob===f.git_blob&&Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.start_line<=r.end_line&&r.end_line<=f.lines,"range bounds");
    const pin=pinText(sourceLines[r.path].slice(r.start_line-1,r.end_line).join(""));need(pin.bytes===r.range_bytes&&pin.sha256===r.range_sha256,"exact segment");
    need(r.complete_display_pending===false,"no pending display");
    if(r.display_complete) {complete++;need(r.read_credit===1&&!r.display_rejected,"complete credit");}
    else {
      rejected++;need(r.display_rejected===true&&r.read_credit===0&&typeof r.rejection_reason==="string","zero rejected credit");
      need(Array.isArray(r.replacement_ids)&&r.replacement_ids.length===1,"one replacement");
      const replacement=rm.get(r.replacement_ids[0]);need(replacement&&replacement.display_complete===true&&replacement.read_credit===1&&replacement.replaces_rejected_id===r.id,"replacement completed");
      need(fields.every(k=>same(replacement[k],r[k])),"replacement exact original interval");
    }
  }
  need(complete===127&&rejected===2&&ledger.complete_count===127&&ledger.rejected_count===2,"127complete2zero");
  need(same(get("REJECTED_READ_HISTORY.json").reads,reads.filter(x=>!x.display_complete)),"exact rejection history");
  for(const [path,n]of nm) {
    const actual=reads.filter(x=>x.path===path&&x.display_complete).sort((a,b)=>a.start_line-b.start_line);
    need(same(n.read_ids,actual.map(x=>x.id))&&same(n.read_ranges,actual.map(x=>[x.start_line,x.end_line])),"note full segments");
    let next=1;for(const r of actual){need(r.start_line===next,"no gap or duplicate");next=r.end_line+1;}need(next===n.lines+1,"EOF reached");
  }
  const fetches=get("SOURCE_FETCH_LEDGER.actual.json").reads,fetchMap=index(fetches,"path","fetches");need(fetchMap.size===50,"50 original normal fetches");
  for(const [path,f]of fetchMap)need(identKey(f)===identKey(fm.get(path))&&f.normal_fullfetch===true&&f.status==="normal_complete_bytes"&&f.semantic_credit===0,"fetch not semantic credit");
  const cm=get("CONTEXT_SOURCE_MANIFEST.json"),cr=get("CROSS_BATCH_CONTEXT_READS.json"),cx=index(cm.files,"path","context"),ci=index(input.context_sources,"path","input context");
  need(cx.size===10&&ci.size===10&&cr.reads.length===16&&cr.semantic_unique_credit===0,"finite context only");
  const contextLines={};for(const [path,p]of cx){const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"context fixed");need(ci.has(path)&&identKey(p)===identKey(ci.get(path)),"context identity");contextLines[path]=linesOf(admit(p));need(admit(ci.get(path))===blobs[p.git_blob]&&p.whole_file_unique_credit===0,"context no added credit");}
  index(cr.reads,"id","context ranges");for(const r of cr.reads){const p=cx.get(r.path);need(p&&r.git_blob===p.git_blob&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=contextLines[r.path].length,"context range bounds");const h=pinText(contextLines[r.path].slice(r.start_line-1,r.end_line).join(""));need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256&&r.display_complete===true&&r.complete_display_pending===false&&r.unique_coverage_credit===0,"context visible exact");}
  const old=ext.previous_B50_coverage,cov=get("CURRENT_COVERAGE.json"),cl=get("CLASSIFICATION_PENDING.json"),oldcl=ext.previous_B50_classification;
  const oldMap=index(old.current_reviewed_files,"path","prior coverage"),union=index(cov.current_reviewed_files,"path","candidate coverage");
  need(oldMap.size===2493&&union.size===2543&&cov.same_blob_inherited_count===2493&&cov.current_reviewed_path_count===2543,"exact union cardinality");
  need(cov.prior_coverage_git_blob===input.external.previous_B50_coverage.git_blob,"prior exact pin");
  for(const [path,n]of oldMap)need(union.has(path)&&same(union.get(path),n),"inherited row unchanged");
  for(const [path,n]of nm){need(!oldMap.has(path),"new unique path");need(same(union.get(path),{...n,author_read_label:n.class,classification_normalization:null}),"new exact semantic row");}
  equalIdentities(cov.new_full_read_files,notes,"new coverage notes");
  for(const [path,p]of union){const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"entire candidate fixed identity");}
  need(cov.new_full_read_count===50&&cov.new_full_bytes===bytes&&cov.new_full_lines===lineCount,"new totals");
  need(cov.formal_inherited_count===1793&&cov.root_formally_accepted_at_delivery===1793&&cov.inherited_pending_root_count===700&&cov.new_50_root_review_pending===true,"formal versus author");
  need(cov.remaining_repository_unique_paths===12636-union.size&&cov.remaining_repository_unique_paths===10093&&cov.whole_repository_audit_complete===false,"whole repository remains open");
  need(same(cov.new_class_counts,classes)&&same(cov.new_semantic_role_counts,classes),"new class roles");
  for(const [k,v]of Object.entries(old.remaining_repository_class_counts_partial))need(cov.remaining_repository_class_counts_partial[k]===v-(classes[k]||0),"partial class debit");
  need(cov.unallocated_class_decrements===25&&cov.exact_per_class_remaining===false&&cl.unresolved_classification_count===25&&same(cl.unresolved_paths,oldcl.unresolved_paths),"25 old class uncertainties preserved");
  need(cl.exact_remaining_unique_paths===10093&&cl.current_candidate_path_count===2543&&cl.new_unresolved_classification_count===0,"class exact path count");
  need(cov.remaining_hepta_unique_paths===172&&same(cov.remaining_hepta_class_counts,old.remaining_hepta_class_counts)&&cov.unallocated_hepta_class_decrements===15,"Hepta no false debit");
  const formal=ext.formal_B36_FIXED_COVERAGE,rr=ext.formal_B36_ROOT_REVIEW;
  need(formal.current_reviewed_files.length===1793&&rr.normal===true&&rr.cumulative_accepted_paths===1793&&rr.accepted_fixed_coverage_git_blob===input.external.formal_B36_FIXED_COVERAGE.git_blob,"actual formal receipt");
  for(const p of formal.current_reviewed_files)need(union.has(p.path)&&identKey(union.get(p.path))===identKey(p),"formal same blob retained");
  const proof=ext.dd25_tree_proof,dd=get("DD25_TRANSFER.json"),formalDD=ext.formal_B36_DD25_COVERAGE;
  need(proof.old_commit===input.source_commit&&proof.old_tree===input.source_tree&&proof.new_commit===dd.source_commit&&proof.new_tree===dd.source_tree&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"DD25 fixed proof");
  const changed=proof.levels.flatMap(x=>x.changed).filter(x=>x.old.type==="blob"),changeMap=index(changed,"path","changed leaf");
  need(changed.length===4&&formalDD.current_reviewed_path_count===1795&&formalDD.root_review_pending===false,"four changes and actual formal DD25");
  const excluded=[],included=[],projected=[];
  for(const [path,p]of union){const c=changeMap.get(path);if(c){need(p.git_blob===c.old.sha&&p.bytes===c.old.size,"old changed source excluded");excluded.push(ident(p));}else projected.push(ident(p));}
  for(const c of changed){const p=formalDD.current_reviewed_files.find(x=>x.path===c.path);need(p&&p.git_blob===c.new.sha&&p.bytes===c.new.size,"already accepted DD25 replacement");included.push(ident(p));projected.push(ident(p));}
  equalIdentities(excluded,dd.excluded_old_changed_blobs,"DD25 excludes");equalIdentities(included,dd.included_original_accepted_DD25_changed_blobs,"DD25 includes");
  const formalDDMap=index(formalDD.current_reviewed_files,"path","formal DD25"),projectedMap=index(projected,"path","candidate DD25");
  need(projectedMap.size===2543&&dd.author_candidate_count===2543&&dd.fixed_candidate_count===2543&&dd.formal_accepted===1795&&dd.ROOT_candidate_acceptance===false&&dd.current7e606_transfer===false,"DD25 exact candidate only");
  for(const [path,p]of formalDDMap)need(projectedMap.has(path)&&identKey(projectedMap.get(path))===identKey(p),"formal DD25 retained");
  equalIdentities(projected.filter(x=>!formalDDMap.has(x.path)),dd.same_blob_candidate_new_to_formal,"DD25 new same blob");
  need(dd.same_blob_candidate_new_to_formal.length===748,"DD25 748 pending");equalIdentities(notes,dd.this_batch_same_blob,"this50 unchanged DD25");
  for(const n of notes)need(!changeMap.has(n.path),"this50 no changed prompt blob");
  const next=get("NEXT_SCOPE_PLAN.json"),nextMap=index(next.files,"path","next menu");need(nextMap.size===50&&next.file_count===50&&next.whole_file_semantic_credit_awarded===0&&next.source_commit===input.source_commit&&next.source_tree===input.source_tree,"finite next50 no credit");
  let nextBytes=0;for(const [path,p]of nextMap){const t=tm.get(path);need(!union.has(path)&&t&&t.sha===p.git_blob&&t.size===p.bytes,"next fixed unread");nextBytes+=p.bytes;}need(nextBytes===681650&&next.total_bytes===nextBytes,"next50 bytes");
  const findings=get("FINDINGS.json"),bounds=get("OBSERVATION_BOUNDARIES.json");need(findings.findings.length===3&&findings.execution===false&&findings.coverage_credited_from_context===0,"static findings");
  need(bounds.source_postimages_created===0&&bounds.tests_executed===0&&bounds.H_calls===0&&bounds.scientific_executions===0&&bounds.project_executions===0&&bounds.ref_writes===0&&bounds.local_exact===false,"no scientific execution or local claim");
  need(get("FORMAL_PREDECESSOR.json").root_accepted_fixed===1793,"formal document not advanced");
  for(const [sha,p]of admitted){const post=pinText(blobs[sha]);need(same(post,p),"all admitted byte postimages unchanged");}
  return {schema:"hepta-b51-metadata-result-v1",normal:true,checks,source_files:50,source_bytes:bytes,source_lines:lineCount,complete_segments:complete,rejected_segments:rejected,rejected_credit:0,context_sources:10,context_segments:16,context_added_credit:0,candidate_fixed:2543,candidate_DD25:2543,formal_fixed:1793,formal_DD25_snapshot:1795,remaining_paths:10093,class_uncertainty:25,next_paths:50,next_bytes:nextBytes,all_admitted_postimages_verified:true,unique_admitted_blobs:admitted.size,ROOT_acceptance:false,project_code_execution:false,tests_execution:false,H_calls:0,science_runs:0,ref_writes:0,local_exact:false};
}

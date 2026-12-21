function verifyB56(input, pinText) {
  let checks = 0;
  function need(ok, reason) { checks++; if (!ok) throw Error(reason); }
  function eq(a,b,reason) { need(a === b, reason); }
  function validateText(x, label) {
    need(x && typeof x.content === "string", label+" full content");
    const p = pinText(x.content);
    eq(p.bytes,x.bytes,label+" bytes");
    eq(p.sha256,x.sha256,label+" sha256");
    eq(p.git_blob,x.git_blob,label+" Git blob");
    need(x.normal_fullfetch === true,label+" normal full fetch");
    return x.content;
  }
  const docs = input.documents;
  for (const [name,x] of Object.entries(docs)) {
    validateText(x,"document "+name);
    need(x.normal_create === true,"normal create "+name);
  }
  const parse = name => JSON.parse(docs[name].content);
  const manifest=parse("SOURCE_IDENTITY_MANIFEST.json");
  const notes=parse("SOURCE_READ_NOTES.json").files;
  const ledger=parse("COMPLETE_READ_LEDGER.json");
  const plan=parse("RANGE_PLAN.final.json").ranges;
  const delta=parse("COVERAGE_DELTA.json");
  const next=parse("NEXT_SCOPE_PLAN.json");
  const classes=parse("CLASSIFICATION_PENDING.json");
  const context=parse("CONTEXT_ONLY_READSET.json");
  const predecessor=parse("ROOT_FORMAL_PREDECESSOR.final.json");
  const scope=parse("FIXED_SCOPE_INPUT.json");
  const commit="9b849ab60cb26677831b3fcac409317093e9585e";
  const tree="87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
  for (const x of [manifest,ledger,delta,next,scope]) {
    eq(x.source_commit,commit,"fixed commit"); eq(x.source_tree,tree,"fixed tree");
  }
  eq(manifest.source_count,50,"manifest count");
  eq(manifest.total_bytes,275873,"manifest bytes");
  eq(manifest.total_lines,7157,"manifest lines");
  eq(notes.length,50,"notes count");
  eq(scope.files.length,50,"scope count");
  eq(Object.keys(input.sources).length,50,"source text count");
  const catalog=JSON.parse(validateText(input.external.catalog,"fixed catalog"));
  eq(catalog.commit,commit,"catalog commit"); eq(catalog.root_tree,tree,"catalog tree");
  need(catalog.complete===true,"catalog complete");
  const cats=new Map(catalog.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));
  eq(cats.size,12636,"fixed file total");
  const scopeMap=new Map(scope.files.map(x=>[x.path,x]));
  const manifestMap=new Map(manifest.files.map(x=>[x.path,x]));
  const notesMap=new Map(notes.map(x=>[x.path,x]));
  eq(scopeMap.size,50,"unique scope"); eq(manifestMap.size,50,"unique manifest");
  eq(notesMap.size,50,"unique notes");
  const planMap=new Map(plan.map(x=>[x.planned_id,x]));
  eq(planMap.size,87,"unique plan ranges");
  const records=ledger.read_records;
  const readMap=new Map(records.map(x=>[x.id,x]));
  eq(readMap.size,87,"unique actual read ids");
  const complete=records.filter(x=>x.display_complete===true && x.read_credit===1);
  const rejected=records.filter(x=>x.display_rejected===true);
  eq(complete.length,86,"86 complete ranges");
  eq(rejected.length,1,"one rejected display");
  eq(records.filter(x=>x.complete_display_pending).length,0,"no pending display");
  let bytes=0,lines=0;
  for(const m of manifest.files) {
    const s=input.sources[m.path],n=notesMap.get(m.path),sc=scopeMap.get(m.path),cat=cats.get(m.path);
    need(s && n && sc && cat,"source belongs all sets "+m.path);
    const raw=validateText(s,"source "+m.path);
    const split=raw.match(/[^\n]*\n|[^\n]+$/g)||[];
    eq(s.git_blob,m.git_blob,"manifest source blob"); eq(s.bytes,m.bytes,"manifest source bytes");
    eq(s.sha256,m.sha256,"manifest source hash"); eq(split.length,m.lines,"source line count");
    eq(sc.git_blob,m.git_blob,"fixed scope blob"); eq(sc.bytes,m.bytes,"fixed scope bytes");
    eq(cat.sha,m.git_blob,"catalog blob"); eq(cat.size,m.bytes,"catalog bytes");
    eq(n.git_blob,m.git_blob,"note source blob"); eq(n.bytes,m.bytes,"note source bytes");
    eq(n.sha256,m.sha256,"note source hash"); eq(n.lines,m.lines,"note source lines");
    need(n.semantic_read_complete===true && n.read_credit===1,"complete semantic note");
    for(const field of ["semantic_summary_zh","product_chain_zh"]) need(typeof n[field]==="string" && n[field].length>0,"semantic field "+field);
    need(Array.isArray(n.ordinary_gaps_zh),"gap array");
    need(Array.isArray(n.limitations) && n.limitations.length>0 && n.limitations.every(x=>typeof x==="string"&&x.length>0),"limitations array");
    const rs=complete.filter(x=>x.path===m.path).sort((a,b)=>a.start_line-b.start_line);
    let cursor=1;
    for(const r of rs) { eq(r.start_line,cursor,"range continuity "+m.path); cursor=r.end_line+1; }
    eq(cursor,m.lines+1,"full EOF "+m.path);
    eq(JSON.stringify(rs.map(x=>x.id)),JSON.stringify(n.read_ids),"note actual ids "+m.path);
    eq(JSON.stringify(rs.map(x=>[x.start_line,x.end_line])),JSON.stringify(n.read_ranges),"note actual ranges "+m.path);
    for(const [a,b] of n.key_ranges) need(Number.isInteger(a)&&Number.isInteger(b)&&a>=1&&a<=b&&b<=m.lines,"key range "+m.path);
    bytes+=m.bytes; lines+=m.lines;
  }
  eq(bytes,275873,"total source bytes"); eq(lines,7157,"total source lines");
  for(const r of records) {
    const p=planMap.get(r.id),s=input.sources[r.path];
    need(p && s,"actual range planned source");
    for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"]) eq(r[k],p[k],"actual/plan "+k);
    const ls=s.content.match(/[^\n]*\n|[^\n]+$/g)||[];
    const raw=ls.slice(r.start_line-1,r.end_line).join("");
    const h=pinText(raw);
    eq(h.bytes,r.range_bytes,"actual range bytes"); eq(h.sha256,r.range_sha256,"actual range sha");
    if(r.display_rejected) {
      eq(r.read_credit,0,"rejected zero credit"); eq(r.display_complete,false,"rejected incomplete");
      eq(r.complete_display_pending,false,"rejection finalized");
    } else { eq(r.read_credit,1,"nonrejected credit"); eq(r.display_complete,true,"nonrejected full"); }
  }
  const rejected0=rejected[0];
  eq(rejected0.id,"b56r039","actual rejected id");
  need(rejected0.reason.includes("truncated"),"actual truncation reason");
  eq(JSON.stringify(rejected0.replacement_ids),JSON.stringify(["b56r086","b56r087"]),"replacement ids");
  let replacementText="",cursor=rejected0.start_line;
  for(const id of rejected0.replacement_ids) {
    const r=readMap.get(id); need(r&&r.display_complete&&r.read_credit===1,"replacement accepted");
    eq(r.path,rejected0.path,"replacement path"); eq(r.start_line,cursor,"replacement contiguous");
    eq(r.replaces,rejected0.id,"replacement link");
    cursor=r.end_line+1;
    const ls=input.sources[r.path].content.match(/[^\n]*\n|[^\n]+$/g)||[];
    replacementText+=ls.slice(r.start_line-1,r.end_line).join("");
  }
  eq(cursor,rejected0.end_line+1,"replacement full extent");
  eq(pinText(replacementText).sha256,rejected0.range_sha256,"replacement bytes original");
  const base=JSON.parse(validateText(input.external.ROOT2693,"ROOT2693 complete"));
  const b55=JSON.parse(validateText(input.external.ROOTB55delta,"ROOTB55 delta"));
  const rootReceipt=JSON.parse(validateText(input.external.ROOTB55receipt,"ROOTB55 receipt"));
  const b55Author=JSON.parse(validateText(input.external.B55author,"B55 author full parent"));
  validateText(input.external.ROOTB55ranges,"ROOTB55 actual ranges");
  eq(base.current_reviewed_path_count,2693,"formal base count");
  eq(b55.prior_accepted_coverage_git_blob,input.external.ROOT2693.git_blob,"B55 base binding");
  eq(b55.delta_count,50,"B55 accepted delta count");
  eq(b55.current_reviewed_path_count,2743,"B55 formal count");
  need(rootReceipt.normal===true&&b55.normal===true,"ROOT acceptance normal");
  eq(rootReceipt.cumulative_accepted_paths,2743,"actual ROOT receipt count");
  eq(rootReceipt.accepted_source_delta,input.external.ROOTB55delta.git_blob,"actual B55 delta binding");
  const parent=new Map(base.current_reviewed_files.map(x=>[x.path,x]));
  eq(parent.size,2693,"unique formal base");
  for(const x of b55.accepted_delta) { need(!parent.has(x.path),"B55 disjoint accepted path"); parent.set(x.path,x); }
  eq(parent.size,2743,"formal reconstructed parent");
  eq(b55Author.current_reviewed_files.length,2743,"author parent length");
  for(const x of b55Author.current_reviewed_files) {
    const p=parent.get(x.path); need(p,"author parent member");
    eq(p.git_blob,x.git_blob,"author/formal same parent blob");
    eq(p.bytes,x.bytes,"author/formal same parent bytes");
  }
  eq(delta.formal_predecessor_count,2743,"delta formal count");
  eq(predecessor.ROOT_formal_paths,2743,"final predecessor");
  eq(delta.formal_predecessor_receipt,input.external.ROOTB55receipt.git_blob,"delta formal receipt");
  eq(delta.new_source_manifest,docs["SOURCE_IDENTITY_MANIFEST.json"].git_blob,"delta manifest");
  eq(delta.new_notes,docs["SOURCE_READ_NOTES.json"].git_blob,"delta notes");
  eq(delta.new_read_ledger,docs["COMPLETE_READ_LEDGER.json"].git_blob,"delta ledger");
  eq(delta.new_files.length,50,"delta count");
  for(const x of delta.new_files) {
    need(!parent.has(x.path),"new path disjoint from formal parent");
    const m=manifestMap.get(x.path); need(m,"delta actual source");
    for(const k of ["git_blob","bytes","sha256","lines"]) eq(x[k],m[k],"delta source "+k);
    parent.set(x.path,x);
  }
  eq(parent.size,2793,"exact candidate union");
  eq(delta.candidate_total,parent.size,"candidate count");
  eq(delta.remaining_after_candidate,cats.size-parent.size,"remaining count");
  eq(delta.ROOT_formally_accepted_at_delivery,2743,"no premature new acceptance");
  eq(delta.new_fifty_ROOT_acceptance,false,"fifty still ROOT pending");
  eq(delta.current_main_coverage_transfer,false,"no main transfer");
  eq(delta.DD25_coverage_transfer,false,"no DD25 transfer");
  eq(notes.filter(x=>x.original_classification_pending).length,42,"new classification pending");
  eq(classes.ROOT_formal_pending_before,b55.classification_pending,"formal pending124");
  eq(classes.candidate_pending_after,b55.classification_pending+42,"candidate pending166");
  eq(notes.filter(x=>x.hepta).length,20,"new Hepta paths");
  const roleCounts=notes.reduce((a,x)=>(a[x.author_read_label]=(a[x.author_read_label]||0)+1,a),{});
  for(const [k,v] of Object.entries(classes.author_role_counts)) eq(roleCounts[k],v,"author semantic role "+k);
  eq(context.files.length,1,"one context-only callee");
  const cx=context.files[0],cpp=input.external.cpp;
  validateText(cpp,"context-only C++");
  eq(cx.git_blob,cpp.git_blob,"context blob");
  eq(cx.extra_coverage_credit,0,"context zero additional coverage");
  need(cx.semantic_read_complete===true,"context full visible note");
  need(!manifestMap.has(cx.path),"context excluded from fixed fifty");
  eq(cats.get(cx.path).sha,cx.git_blob,"context fixed catalog");
  eq(cats.get(cx.path).size,cpp.bytes,"context fixed size");
  eq(next.files.length,50,"next exact fifty");
  let nextBytes=0; const nextPaths=new Set();
  for(const x of next.files) {
    need(!parent.has(x.path)&&!nextPaths.has(x.path),"next disjoint unique");
    need(x.path!==cx.path,"context not silently added next");
    nextPaths.add(x.path);const c=cats.get(x.path);need(c,"next catalog path");
    eq(c.sha,x.git_blob,"next same fixed blob");eq(c.size,x.bytes,"next same size");nextBytes+=x.bytes;
  }
  eq(nextBytes,359877,"next bytes");eq(next.total_bytes,nextBytes,"next declared bytes");
  eq(next.whole_file_semantic_credit_awarded,0,"next zero read credit");
  eq(delta.project_tests_executed,0,"no tests");
  eq(delta.scientific_experiments,0,"no science");
  eq(delta.ref_updated,false,"no refs");
  return {schema:"b56-author-metadata-result-v1",status:"NORMAL",checks,source_count:50,source_bytes:bytes,source_lines:lines,complete_ranges:86,rejected_ranges:1,rejected_credit:0,formal_predecessor:2743,candidate_union:2793,remaining_fixed_paths:9843,new_classification_pending:42,candidate_classification_pending:166,context_only_files:1,context_additional_coverage:0,next_paths:50,next_bytes:nextBytes,repository_code_executed:0,tests:0,science:0,H:0,refs:0,ROOT_new_fifty_acceptance:false,scope:"Author pure metadata/source identity/range/set validation only; does not rerun project code or old 900-file semantic work."};
}

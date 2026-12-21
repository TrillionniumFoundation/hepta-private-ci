function verifyB57(input, pinText) {
  let checks=0;
  function need(v,m){checks++;if(!v)throw Error(m);}
  function eq(a,b,m){need(a===b,m);}
  function textPin(x,label){
    need(x&&typeof x.content==="string",label+" full text");
    const p=pinText(x.content);
    for(const k of ["bytes","sha256","git_blob"])eq(p[k],x[k],label+" "+k);
    need(x.normal_fullfetch===true,label+" normal fullfetch");
    return x.content;
  }
  const docs=input.documents;
  for(const [n,d]of Object.entries(docs)){textPin(d,n);need(d.normal_create===true,n+" normal create");}
  const parse=n=>JSON.parse(docs[n].content);
  const scope=parse("FIXED_SCOPE_INPUT.json"),manifest=parse("SOURCE_IDENTITY_MANIFEST.json");
  const notes=parse("SOURCE_READ_NOTES.json").files,ledger=parse("COMPLETE_READ_LEDGER.json");
  const plan=parse("RANGE_PLAN.final.json"),delta=parse("COVERAGE_DELTA.json");
  const classes=parse("CLASSIFICATION_PENDING.json"),next=parse("NEXT_SCOPE_PLAN.json");
  const pred=parse("ROOT_FORMAL_PREDECESSOR.final.json");
  const commit="9b849ab60cb26677831b3fcac409317093e9585e",tree="87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
  for(const x of [scope,manifest,ledger,delta,next,pred]){eq(x.source_commit,commit,"source commit");eq(x.source_tree,tree,"source tree");}
  const E=input.external;
  for(const[k,v]of Object.entries(E))textPin(v,"external "+k);
  const catalog=JSON.parse(E.catalog.content);
  eq(catalog.commit,commit,"catalog commit");eq(catalog.root_tree,tree,"catalog tree");
  need(catalog.complete===true,"complete catalog");
  const cats=new Map(catalog.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));
  eq(cats.size,12636,"fixed file total");
  const ms=new Map(manifest.files.map(x=>[x.path,x])),ns=new Map(notes.map(x=>[x.path,x]));
  const ss=new Map(scope.files.map(x=>[x.path,x]));
  for(const[a,b]of [[ms.size,50],[ns.size,50],[ss.size,50],[Object.keys(input.sources).length,50]])eq(a,b,"exact fifty");
  eq(manifest.source_count,50,"manifest count");eq(manifest.total_bytes,359877,"manifest bytes");eq(manifest.total_lines,10475,"manifest lines");
  const rows=ledger.read_records,rm=new Map(rows.map(x=>[x.id,x])),pm=new Map(plan.ranges.map(x=>[x.planned_id,x]));
  eq(rows.length,116,"actual records");eq(rm.size,116,"unique read ids");eq(pm.size,116,"unique planned ids");
  eq(plan.original_count,113,"original planned ranges");eq(plan.actual_replacements,3,"three replacement ranges");
  const full=rows.filter(x=>x.display_complete===true&&x.read_credit===1),bad=rows.filter(x=>x.display_rejected===true);
  eq(full.length,114,"complete ranges");eq(bad.length,2,"actual rejected ranges");eq(ledger.complete_ranges,114,"declared complete");eq(ledger.rejected_ranges,2,"declared rejected");
  eq(ledger.pending_ranges,0,"no pending");eq(ledger.rejected_credit,0,"zero rejected credit");
  const split=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
  let bytes=0,lines=0;
  for(const m of manifest.files){
    const s=input.sources[m.path],n=ns.get(m.path),sc=ss.get(m.path),c=cats.get(m.path);
    need(s&&n&&sc&&c,"source all sets "+m.path);
    const raw=textPin(s,"source "+m.path),ls=split(raw);
    for(const k of ["bytes","sha256","git_blob"]){eq(m[k],s[k],"manifest/source "+k);eq(n[k],s[k],"note/source "+k);}
    eq(c.sha,m.git_blob,"fixed catalog blob");eq(c.size,m.bytes,"fixed catalog size");
    eq(sc.git_blob,m.git_blob,"scope blob");eq(sc.bytes,m.bytes,"scope size");
    eq(ls.length,m.lines,"actual lines");eq(n.lines,m.lines,"note lines");
    need(n.semantic_read_complete===true&&n.read_credit===1,"semantic note complete");
    for(const k of ["semantic_summary_zh","product_chain_zh"])need(typeof n[k]==="string"&&n[k].length>0,"semantic prose "+k);
    need(Array.isArray(n.ordinary_gaps_zh),"gap array");need(Array.isArray(n.limitations)&&n.limitations.length>0,"limits");
    const rs=full.filter(x=>x.path===m.path).sort((a,b)=>a.start_line-b.start_line);
    let cursor=1;
    for(const r of rs){eq(r.start_line,cursor,"contiguous EOF read "+m.path);need(r.end_line>=r.start_line,"nonempty range");cursor=r.end_line+1;}
    eq(cursor,m.lines+1,"full EOF "+m.path);
    eq(JSON.stringify(rs.map(x=>x.id)),JSON.stringify(n.read_ids),"note actual ids");
    eq(JSON.stringify(rs.map(x=>[x.start_line,x.end_line])),JSON.stringify(n.read_ranges),"note actual ranges");
    for(const[a,b]of n.key_ranges)need(Number.isInteger(a)&&Number.isInteger(b)&&a>=1&&a<=b&&b<=m.lines,"key ranges bounded");
    bytes+=m.bytes;lines+=m.lines;
  }
  eq(bytes,359877,"source total bytes");eq(lines,10475,"source total lines");
  for(const r of rows){
    const p=pm.get(r.id),s=input.sources[r.path];need(p&&s,"read belongs plan/source");
    for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])eq(r[k],p[k],"actual/plan "+k);
    eq(r.git_blob,s.git_blob,"actual source blob");
    const raw=split(s.content).slice(r.start_line-1,r.end_line).join(""),h=pinText(raw);
    eq(h.bytes,r.range_bytes,"range bytes");eq(h.sha256,r.range_sha256,"range hash");
    eq(r.complete_display_pending,false,"actual display finalized");
    if(r.display_rejected){eq(r.read_credit,0,"rejected zero");eq(r.display_complete,false,"rejected incomplete");need(r.reason.includes("truncated"),"actual reason");}
    else{eq(r.read_credit,1,"complete credit");eq(r.display_complete,true,"complete display");}
  }
  eq(JSON.stringify(bad.map(x=>x.id).sort()),JSON.stringify(["b57r068","b57r069"]),"actual rejected identities");
  const expected={"b57r068":["b57r114","b57r115"],"b57r069":["b57r116"]};
  for(const b of bad){
    eq(JSON.stringify(b.replacement_ids),JSON.stringify(expected[b.id]),"actual replacement identities");
    let cursor=b.start_line,raw="";
    for(const id of b.replacement_ids){
      const r=rm.get(id);need(r&&r.display_complete&&r.read_credit===1,"replacement complete");
      eq(r.path,b.path,"replacement source");eq(r.start_line,cursor,"replacement contiguous");eq(r.replaces,b.id,"replacement link");cursor=r.end_line+1;
      raw+=split(input.sources[r.path].content).slice(r.start_line-1,r.end_line).join("");
    }
    eq(cursor,b.end_line+1,"replacement extent");eq(pinText(raw).sha256,b.range_sha256,"replacement exact original bytes");eq(pinText(raw).bytes,b.range_bytes,"replacement size");
  }
  const base=JSON.parse(E.ROOT2693.content),b55=JSON.parse(E.ROOTB55delta.content),receipt=JSON.parse(E.ROOTB55receipt.content),author=JSON.parse(E.B55author.content);
  eq(base.current_reviewed_path_count,2693,"formal base");need(b55.normal===true&&receipt.normal===true,"actual formal normal");
  eq(b55.prior_accepted_coverage_git_blob,E.ROOT2693.git_blob,"base binding");eq(b55.delta_count,50,"accepted fifty");
  eq(receipt.cumulative_accepted_paths,2743,"ROOT accepted2743");eq(receipt.accepted_source_delta,E.ROOTB55delta.git_blob,"formal delta binding");
  const union=new Map(base.current_reviewed_files.map(x=>[x.path,x]));eq(union.size,2693,"base unique");
  for(const x of b55.accepted_delta){need(!union.has(x.path),"B55 disjoint");union.set(x.path,x);}
  eq(union.size,2743,"formal union");eq(author.current_reviewed_files.length,2743,"author old full count");
  const oldAuthorSet=new Set();
  for(const x of author.current_reviewed_files){need(!oldAuthorSet.has(x.path),"author old unique");oldAuthorSet.add(x.path);const p=union.get(x.path);need(p,"author old member");eq(p.git_blob,x.git_blob,"formal/author blob");eq(p.bytes,x.bytes,"formal/author bytes");}
  for(const x of union.values()){const c=cats.get(x.path);need(c,"formal fixed tree member");eq(c.sha,x.git_blob,"formal fixed blob");eq(c.size,x.bytes,"formal fixed bytes");}
  const b56=JSON.parse(E.B56delta.content),b56del=JSON.parse(E.B56delivery.content),b56result=JSON.parse(E.B56metadata_result.content);
  eq(b56.formal_predecessor_receipt,E.ROOTB55receipt.git_blob,"B56 same formal parent");eq(b56.new_files.length,50,"prior candidate fifty");eq(b56.candidate_total,2793,"prior candidate count");
  eq(b56result.status,"NORMAL","prior author metadata normal");eq(b56result.ROOT_new_fifty_acceptance,false,"prior no ROOT acceptance");
  need(JSON.stringify(b56del).includes(E.B56delta.git_blob),"prior DEL includes delta");
  for(const x of b56.new_files){need(!union.has(x.path),"B56 disjoint");const c=cats.get(x.path);need(c,"B56 fixed path");eq(c.sha,x.git_blob,"B56 fixed blob");eq(c.size,x.bytes,"B56 fixed bytes");union.set(x.path,x);}
  eq(union.size,2793,"candidate prior union");
  eq(delta.formal_predecessor_count,2743,"formal parent count");eq(delta.prior_candidate_count,2793,"prior candidate field");
  eq(delta.formal_predecessor_receipt,E.ROOTB55receipt.git_blob,"current formal parent");eq(delta.prior_candidate_delta,E.B56delta.git_blob,"prior delta pin");eq(delta.prior_candidate_delivery,E.B56delivery.git_blob,"prior delivery pin");
  eq(delta.new_source_manifest,docs["SOURCE_IDENTITY_MANIFEST.json"].git_blob,"manifest binding");eq(delta.new_notes,docs["SOURCE_READ_NOTES.json"].git_blob,"notes binding");eq(delta.new_read_ledger,docs["COMPLETE_READ_LEDGER.json"].git_blob,"ledger binding");
  eq(delta.new_files.length,50,"new delta fifty");
  for(const x of delta.new_files){need(!union.has(x.path),"B57 disjoint");const m=ms.get(x.path);need(m,"B57 manifest member");for(const k of ["git_blob","bytes","sha256","lines"])eq(x[k],m[k],"B57 delta "+k);union.set(x.path,x);}
  eq(union.size,2843,"exact candidate2843");eq(delta.candidate_total,2843,"declared candidate");eq(delta.remaining_after_candidate,cats.size-union.size,"remaining9793");
  eq(delta.ROOT_formally_accepted_at_delivery,2743,"not premature formal");eq(delta.B56_ROOT_acceptance_received,false,"prior candidate pending");eq(delta.new_fifty_ROOT_acceptance,false,"new pending");
  eq(pred.ROOT_formal_paths,2743,"predecessor formal");eq(pred.candidate_paths_before_B57,2793,"predecessor candidate");eq(pred.B56_new_fifty_ROOT_acceptance_received,false,"predecessor pending");
  const pending=notes.filter(x=>x.original_classification_pending);
  eq(pending.length,26,"new pending classification26");eq(classes.new_original_classifier_pending,26,"declared pending26");
  eq(classes.ROOT_formal_pending_before,124,"formal pending124");eq(classes.B56_candidate_pending_before,166,"prior candidate166");eq(classes.candidate_pending_after,192,"candidate pending192");
  eq(classes.new_pending_files.length,26,"pending file list");
  for(const x of classes.new_pending_files){const n=ns.get(x.path);need(n&&n.original_classification_pending,"pending list actual");eq(n.git_blob,x.git_blob,"pending source pin");}
  eq(notes.filter(x=>x.hepta).length,0,"no new Hepta paths");
  const roles=notes.reduce((a,x)=>(a[x.author_read_label]=(a[x.author_read_label]||0)+1,a),{});
  for(const[k,v]of Object.entries(classes.author_role_counts))eq(roles[k],v,"roles "+k);
  eq(next.files.length,50,"next fifty");let nextBytes=0;const nextSet=new Set();
  for(const x of next.files){need(!union.has(x.path)&&!nextSet.has(x.path),"next unique unread");nextSet.add(x.path);const c=cats.get(x.path);need(c,"next fixed path");eq(c.sha,x.git_blob,"next fixed blob");eq(c.size,x.bytes,"next size");nextBytes+=x.bytes;}
  eq(nextBytes,428072,"next428072B");eq(next.total_bytes,nextBytes,"next declared bytes");eq(next.whole_file_semantic_credit_awarded,0,"next no credit");
  for(const k of ["DD25_coverage_transfer","current_main_coverage_transfer","whole_repository_audit_complete","ref_updated"])eq(delta[k],false,k);
  for(const k of ["project_tests_executed","scientific_experiments","H_calls"])eq(delta[k],0,k);
  return {schema:"b57-author-metadata-result-v1",status:"NORMAL",checks,source_count:50,source_bytes:bytes,source_lines:lines,complete_ranges:114,rejected_ranges:2,rejected_credit:0,formal_predecessor:2743,prior_candidate:2793,candidate_union:2843,remaining_fixed_paths:9793,new_classification_pending:26,candidate_classification_pending:192,next_paths:50,next_bytes:nextBytes,repository_code_executed:0,tests:0,science:0,H:0,refs:0,ROOT_B56_acceptance:false,ROOT_new_fifty_acceptance:false,scope:"Author metadata only: raw text pins, source tree, full visible ranges and exact set unions. No project code is evaluated; no old semantic reading is recreated."};
}

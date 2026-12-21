function verifyB58(input,pinText){
 let checks=0;
 function need(v,m){checks++;if(!v)throw Error(m);}
 function eq(a,b,m){need(a===b,m);}
 function textPin(x,label){
  need(x&&typeof x.content==="string",label+" full text");
  const p=pinText(x.content);
  for(const k of ["bytes","sha256","git_blob"])eq(p[k],x[k],label+" "+k);
  eq(x.normal_fullfetch,true,label+" normal fullfetch");return x.content;
 }
 const D=input.documents,E=input.external,parse=n=>JSON.parse(D[n].content);
 for(const [n,x]of Object.entries(D)){textPin(x,n);eq(x.normal_create,true,n+" normal create");}
 for(const[n,x]of Object.entries(E))textPin(x,"external "+n);
 const commit="9b849ab60cb26677831b3fcac409317093e9585e",tree="87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
 const scope=parse("FIXED_SCOPE_INPUT.json"),sources=parse("SOURCE_IDENTITIES.json"),notes=parse("SEMANTIC_NOTES.json"),rows=parse("READ_LEDGER.actual.json"),plan=parse("RANGE_PLAN.final.json"),original=parse("RANGE_PLAN.json"),receipt=parse("READ_RECEIPT.json"),delta=parse("COVERAGE_DELTA.json"),pred=parse("ROOT_FORMAL_PREDECESSOR.final.json"),classes=parse("CLASSIFICATION_PENDING.json"),next=parse("NEXT_SCOPE_PLAN.json");
 for(const x of [scope,original,receipt,delta,pred,classes,next]){eq(x.source_commit,commit,"fixed commit");eq(x.source_tree,tree,"fixed tree");}
 const cat=JSON.parse(E.catalog.content);eq(cat.commit,commit,"catalog commit");eq(cat.root_tree,tree,"catalog tree");eq(cat.complete,true,"catalog complete");
 const cats=new Map(cat.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));eq(cats.size,12636,"fixed total");
 const sm=new Map(sources.map(x=>[x.path,x])),nm=new Map(notes.map(x=>[x.path,x])),sc=new Map(scope.files.map(x=>[x.path,x]));
 for(const n of [sources.length,notes.length,sm.size,nm.size,sc.size,Object.keys(input.sources).length])eq(n,50,"exact fifty");
 eq(receipt.source_count,50,"receipt source count");eq(scope.total_bytes,428072,"fixed scope bytes");
 eq(original.ranges.length,131,"original plan count");eq(plan.length,137,"final plan count");eq(rows.length,137,"actual display count");
 const rm=new Map(rows.map(x=>[x.id,x])),pm=new Map(plan.map(x=>[x.planned_id,x]));eq(rm.size,137,"unique actual IDs");eq(pm.size,137,"unique plan IDs");
 for(const p of original.ranges){const q=pm.get(p.planned_id);need(q,"original planned ID retained");for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])eq(p[k],q[k],"original plan unchanged "+k);}
 const full=rows.filter(x=>x.display_complete===true&&x.read_credit===1),bad=rows.filter(x=>x.display_rejected===true);
 eq(full.length,134,"full ranges134");eq(bad.length,3,"rejected3");eq(receipt.complete_ranges,134,"receipt full");eq(receipt.rejected_ranges,3,"receipt rejects");eq(receipt.pending_ranges,0,"pending0");eq(receipt.rejected_credit,0,"rejected credit0");eq(receipt.replacements,6,"six replacements");
 const split=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 let bytes=0,lines=0;
 for(const m of sources){
  const s=input.sources[m.path],n=nm.get(m.path),p=sc.get(m.path),c=cats.get(m.path);need(s&&n&&p&&c,"all source sets "+m.path);
  const raw=textPin(s,"source "+m.path),ls=split(raw);
  for(const k of ["bytes","sha256","git_blob"]){eq(m[k],s[k],"source identity "+k);eq(n[k],s[k],"note identity "+k);}
  eq(c.sha,m.git_blob,"fixed catalog blob");eq(c.size,m.bytes,"fixed catalog bytes");eq(p.git_blob,m.git_blob,"scope blob");eq(p.bytes,m.bytes,"scope bytes");
  eq(ls.length,m.lines,"source full line count");eq(n.lines,m.lines,"note line count");eq(n.semantic_read_complete,true,"semantic complete");eq(n.read_credit,1,"semantic one credit");
  need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>0,"semantic prose");need(typeof n.product_chain_zh==="string"&&n.product_chain_zh.length>0,"product prose");
  need(Array.isArray(n.ordinary_gaps_zh),"gap array");need(Array.isArray(n.limitations)&&n.limitations.length>0,"limitations");
  const rs=full.filter(x=>x.path===m.path).sort((a,b)=>a.start_line-b.start_line);let cursor=1;
  for(const r of rs){eq(r.start_line,cursor,"contiguous full source");need(r.end_line>=r.start_line,"nonempty");cursor=r.end_line+1;}
  eq(cursor,m.lines+1,"covered EOF");
  eq(JSON.stringify(rs.map(x=>x.id)),JSON.stringify(n.read_ids),"note read IDs");eq(JSON.stringify(rs.map(x=>[x.start_line,x.end_line])),JSON.stringify(n.read_ranges),"note read ranges");
  for(const range of n.key_ranges){const [a,b]=Array.isArray(range)?range:range.lines;need(Number.isInteger(a)&&Number.isInteger(b)&&a>=1&&a<=b&&b<=m.lines,"key range bounded");}
  bytes+=m.bytes;lines+=m.lines;
 }
 eq(bytes,428072,"total bytes");eq(lines,12399,"total lines");eq(receipt.total_bytes,bytes,"receipt bytes");eq(receipt.total_lines,lines,"receipt lines");
 for(const r of rows){
  const p=pm.get(r.id),s=input.sources[r.path];need(p&&s,"actual range source/plan");
  for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])eq(r[k],p[k],"actual plan identity "+k);
  eq(r.git_blob,s.git_blob,"actual source identity");eq(r.complete_display_pending,false,"actual finalized");
  const raw=split(s.content).slice(r.start_line-1,r.end_line).join(""),h=pinText(raw);eq(h.bytes,r.range_bytes,"actual range bytes");eq(h.sha256,r.range_sha256,"actual range SHA");
  if(r.display_rejected){eq(r.read_credit,0,"rejected no credit");eq(r.display_complete,false,"rejected incomplete");need(typeof r.rejection_reason==="string"&&r.rejection_reason.includes("truncated"),"real rejection reason");}
  else{eq(r.read_credit,1,"full credit");eq(r.display_complete,true,"full visible");}
 }
 const replacement={"b58r045":["b58r132","b58r133"],"b58r046":["b58r134","b58r135"],"b58r047":["b58r136","b58r137"]};
 eq(JSON.stringify(bad.map(x=>x.id).sort()),JSON.stringify(Object.keys(replacement)),"actual rejected identities");
 for(const b of bad){
  eq(JSON.stringify(b.replacement_ids),JSON.stringify(replacement[b.id]),"replacement actual IDs");let cursor=b.start_line,raw="";
  for(const id of b.replacement_ids){const r=rm.get(id);need(r&&r.display_complete&&r.read_credit===1,"replacement complete");eq(r.path,b.path,"same replacement path");eq(r.start_line,cursor,"replacement contiguous");eq(r.replaces_rejected_id,b.id,"replacement origin");cursor=r.end_line+1;raw+=split(input.sources[r.path].content).slice(r.start_line-1,r.end_line).join("");}
  eq(cursor,b.end_line+1,"replacement exact extent");const h=pinText(raw);eq(h.bytes,b.range_bytes,"replacement byte union");eq(h.sha256,b.range_sha256,"replacement SHA union");
 }
 for(const[key,name]of [["source_identities","SOURCE_IDENTITIES.json"],["notes","SEMANTIC_NOTES.json"],["actual_ledger","READ_LEDGER.actual.json"],["actual_final_plan","RANGE_PLAN.final.json"]])for(const k of ["git_blob","bytes","sha256"])eq(receipt[key][k],D[name][k],"receipt pin "+key+" "+k);
 const base=JSON.parse(E.ROOT2693.content),b55=JSON.parse(E.ROOTB55delta.content),r55=JSON.parse(E.ROOTB55receipt.content),b56=JSON.parse(E.ROOTB56delta.content),r56=JSON.parse(E.ROOTB56receipt.content);
 eq(base.current_reviewed_path_count,2693,"base accepted");eq(b55.normal,true,"B55 normal");eq(r55.normal,true,"B55 receipt normal");eq(r55.cumulative_accepted_paths,2743,"B55 accepted2743");
 eq(b55.prior_accepted_coverage_git_blob,E.ROOT2693.git_blob,"B55 predecessor");eq(r55.accepted_source_delta,E.ROOTB55delta.git_blob,"B55 delta receipt");eq(r55.source_range_receipt,E.ROOTB55ranges.git_blob,"B55 ranges");
 eq(b56.prior_accepted_coverage_git_blob,E.ROOTB55delta.git_blob,"B56 predecessor");eq(r56.current_formal_count,2793,"B56 accepted2793");eq(r56.root_accepted_delta,E.ROOTB56delta.git_blob,"B56 delta receipt");eq(r56.root_range_receipt,E.ROOTB56ranges.git_blob,"B56 ranges");eq(r56.fixed_tree_paths_verified,50,"B56 fixed50");eq(r56.sets_disjoint,true,"B56 disjoint");
 const union=new Map(base.current_reviewed_files.map(x=>[x.path,x]));eq(union.size,2693,"base unique");
 function append(xs,label){eq(xs.length,50,label+" fifty");for(const x of xs){need(!union.has(x.path),label+" disjoint");const c=cats.get(x.path);need(c,label+" catalog member");eq(c.sha,x.git_blob,label+" fixed blob");eq(c.size,x.bytes,label+" fixed size");union.set(x.path,x);}}
 append(b55.accepted_delta,"B55");eq(union.size,2743,"B55 union");append(b56.accepted_delta,"B56");eq(union.size,2793,"formal union");
 for(const x of union.values()){const c=cats.get(x.path);need(c,"formal catalog member");eq(c.sha,x.git_blob,"formal same blob");eq(c.size,x.bytes,"formal same bytes");}
 const b57=JSON.parse(E.B57delta.content),r57=JSON.parse(E.B57metadata_result.content),d57=JSON.parse(E.B57delivery.content);
 eq(r57.status,"NORMAL","B57 metadata normal");eq(r57.ROOT_new_fifty_acceptance,false,"B57 no premature ROOT");eq(b57.candidate_total,2843,"B57 frozen candidate");
 need(JSON.stringify(d57).includes(E.B57delta.git_blob),"B57 DEL pins delta");need(JSON.stringify(d57).includes(E.B57metadata_result.git_blob),"B57 DEL pins result");
 append(b57.new_files,"B57");eq(union.size,2843,"candidate prior");
 eq(delta.formal_predecessor_count,2793,"current formal2793");eq(delta.formal_predecessor_receipt,E.ROOTB56receipt.git_blob,"current formal receipt");eq(delta.formal_predecessor_delta,E.ROOTB56delta.git_blob,"current formal delta");eq(delta.prior_candidate_delta,E.B57delta.git_blob,"candidate delta pin");eq(delta.prior_candidate_delivery,E.B57delivery.git_blob,"candidate DEL pin");
 eq(pred.ROOT_formal_paths,2793,"predecessor formal");eq(pred.candidate_paths_before_B58,2843,"predecessor candidate");eq(pred.B57_ROOT_acceptance_received,false,"predecessor pending");eq(scope.previous_paths_formally_root_accepted,2743,"old scope observation preserved");
 for(const [key,name]of [["new_source_manifest","SOURCE_IDENTITIES.json"],["new_notes","SEMANTIC_NOTES.json"],["new_read_ledger","READ_LEDGER.actual.json"],["new_read_receipt","READ_RECEIPT.json"]])eq(delta[key],D[name].git_blob,"delta content link "+key);
 for(const x of delta.new_files){const m=sm.get(x.path);need(m,"delta current member");for(const k of ["git_blob","bytes","sha256","lines"])eq(x[k],m[k],"current delta source "+k);}
 append(delta.new_files,"B58");eq(union.size,2893,"candidate exact2893");eq(delta.candidate_total,2893,"candidate field");eq(delta.remaining_after_candidate,12636-union.size,"remaining9743");
 eq(delta.ROOT_formally_accepted_at_delivery,2793,"formal not promoted");eq(delta.B57_ROOT_acceptance_received,false,"B57 remains pending");eq(delta.new_fifty_ROOT_acceptance,false,"B58 pending");
 eq(b56.classification_pending,166,"formal pending166");eq(classes.ROOT_formal_pending,166,"classification formal166");eq(classes.B57_candidate_pending,192,"classification prior192");
 const pending=notes.filter(x=>x.original_classification_pending);eq(pending.length,25,"new pending25");eq(classes.new_original_classifier_pending,25,"declared new pending");eq(classes.candidate_pending_after,217,"candidate pending217");eq(classes.new_pending_files.length,25,"pending list");
 for(const x of classes.new_pending_files){const n=nm.get(x.path);need(n&&n.original_classification_pending,"actual pending");eq(n.git_blob,x.git_blob,"pending blob");}
 const roles=notes.reduce((a,x)=>(a[x.author_read_label]=(a[x.author_read_label]||0)+1,a),{});for(const[k,v]of Object.entries(classes.author_role_counts))eq(roles[k],v,"role count "+k);
 eq(notes.filter(x=>x.hepta).length,0,"no new hepta named paths");eq(delta.remaining_hepta_paths_after_candidate,[...cats.values()].filter(x=>x.path.startsWith("codex-rs/hepta-")&&!union.has(x.path)).length,"remaining hepta fixed paths");
 eq(next.files.length,50,"next fifty");const ns=new Set();let nextBytes=0;for(const x of next.files){need(!union.has(x.path)&&!ns.has(x.path),"next unread unique");ns.add(x.path);const c=cats.get(x.path);need(c,"next catalog member");eq(c.sha,x.git_blob,"next fixed blob");eq(c.size,x.bytes,"next fixed bytes");nextBytes+=x.bytes;}
 eq(nextBytes,566184,"next bytes");eq(next.total_bytes,nextBytes,"next declared bytes");eq(next.whole_file_semantic_credit_awarded,0,"next no credit");
 const f=parse("FUNCTIONAL_FOLLOWUPS.json");eq(f.findings.length,1,"one new ordinary finding");eq(f.findings[0].id,"F58-01","finding ID");eq(f.findings[0].execution,false,"finding unexecuted");eq(f.candidate_source_changes,0,"no project changes");
 for(const k of ["DD25_coverage_transfer","current_main_coverage_transfer","whole_repository_audit_complete","ref_updated"])eq(delta[k],false,k);
 for(const k of ["project_tests_executed","scientific_experiments","H_calls"])eq(delta[k],0,k);
 return {schema:"b58-author-metadata-result-v1",status:"NORMAL",checks,source_count:50,source_bytes:bytes,source_lines:lines,complete_ranges:134,rejected_ranges:3,rejected_credit:0,formal_predecessor:2793,prior_candidate:2843,candidate_union:2893,remaining_fixed_paths:9743,new_classification_pending:25,candidate_classification_pending:217,next_paths:50,next_bytes:nextBytes,project_code_executed:0,tests:0,science:0,H:0,refs:0,ROOT_B57_acceptance:false,ROOT_new_fifty_acceptance:false,scope:"Author text/metadata only. Exact raw-file identity, fixed-tree membership, actual visible ranges/replacement unions and delta set reconstruction; no project/scientific source is evaluated."};
}

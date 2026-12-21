function verifyB60(input,pinText){
 let checks=0;
 function need(v,m){checks++;if(!v)throw Error(m);}
 function eq(a,b,m){need(a===b,m);}
 function identity(x,label){need(x&&typeof x.content==="string",label+" complete text");const p=pinText(x.content);for(const k of ["bytes","sha256","git_blob"])eq(p[k],x[k],label+" "+k);eq(x.normal_fullfetch,true,label+" normal fullfetch");return x.content;}
 const D=input.documents,E=input.external,parse=n=>JSON.parse(D[n].content);
 const lines=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 const commit="9b849ab60cb26677831b3fcac409317093e9585e",tree="87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
 for(const[n,x]of Object.entries(D)){identity(x,n);eq(x.normal_create,true,n+" normal create");}
 for(const[n,x]of Object.entries(E))identity(x,"external "+n);
 const m=parse("METADATA_INPUT.json");
 for(const[n,p]of Object.entries(m.documents))for(const k of ["bytes","sha256","git_blob"])eq(D[n][k],p[k],"input document pin");
 for(const[n,p]of Object.entries(m.external))for(const k of ["bytes","sha256","git_blob"])eq(E[n][k],p[k],"input external pin");
 const scope=parse("FIXED_SCOPE.json"), ids=parse("SOURCE_IDENTITIES.json"),initial=parse("RANGE_PLAN.initial.json"),planned=parse("RANGE_PLAN.final.json"),ledger=parse("READ_LEDGER.actual.json"),noted=parse("SEMANTIC_NOTES.json"),receipt=parse("READ_RECEIPT.json"),delta=parse("COVERAGE_DELTA.json"),pred=parse("ROOT_FORMAL_PREDECESSOR.json"),classes=parse("CLASSIFICATION_PENDING.json"),next=parse("NEXT_SCOPE_PLAN.json"),fetch=parse("SOURCE_FETCH_LEDGER.json");
 const plan=planned.ranges,rows=ledger.records,notes=noted.files;
 for(const x of [scope,ids,planned,ledger,noted,receipt,delta,pred,classes,next]){eq(x.source_commit,commit,"fixed commit");eq(x.source_tree,tree,"fixed tree");}
 eq(D["FIXED_SCOPE.json"].content,E.original_scope.content,"frozen historical scope unchanged");
 eq(scope.previous_paths_formally_root_accepted,2893,"historical scope2893 retained");eq(scope.previous_paths_after_batch59_candidate,2943,"historical scope B59 candidate");
 eq(scope.total_bytes,578791,"fifty frozen bytes");
 const cat=JSON.parse(E.catalog.content);eq(cat.commit,commit,"catalog commit");eq(cat.root_tree,tree,"catalog tree");eq(cat.complete,true,"catalog complete");
 const cats=new Map(cat.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));eq(cats.size,12636,"catalog exact blob paths");
 const sm=new Map(ids.files.map(x=>[x.path,x])),nm=new Map(notes.map(x=>[x.path,x])),sc=new Map(scope.files.map(x=>[x.path,x])),fm=new Map(fetch.map(x=>[x.path,x]));
 for(const v of [ids.files.length,notes.length,scope.files.length,sm.size,nm.size,sc.size,fm.size,fetch.length,Object.keys(input.sources).length])eq(v,50,"unique fifty");
 eq(initial.length,166,"initial166");eq(plan.length,170,"final170");eq(rows.length,170,"actual170");
 const pm=new Map(plan.map(x=>[x.id,x])),rm=new Map(rows.map(x=>[x.id,x]));
 eq(pm.size,170,"unique plans");eq(rm.size,170,"unique actual events");
 for(const p of initial){const q=pm.get(p.id);need(q,"old plan kept");for(const k of ["path","source_git_blob","start_line","end_line","bytes","sha256","git_blob"])eq(q[k],p[k],"old exact plan");}
 const full=rows.filter(x=>x.display_complete===true&&x.read_credit===1),bad=rows.filter(x=>x.display_complete===false&&x.read_credit===0);
 eq(full.length,168,"complete168");eq(bad.length,2,"rejected2");
 eq(rows.filter(x=>x.complete_display_pending!==false).length,0,"no pending displays");
 let totalBytes=0,totalLines=0;
 const roles={implementation:0,test:0};
 for(const i of ids.files){
  const s=input.sources[i.path],n=nm.get(i.path),p=sc.get(i.path),c=cats.get(i.path),f=fm.get(i.path);need(s&&n&&p&&c&&f,"source sets");
  const raw=identity(s,"source "+i.path),ls=lines(raw);
  for(const k of ["bytes","sha256","git_blob"]){eq(i[k],s[k],"source pin");eq(n[k],s[k],"semantic note pin");eq(f[k],s[k],"original fullfetch pin");}
  eq(c.sha,s.git_blob,"fixed catalog blob");eq(c.size,s.bytes,"fixed catalog bytes");eq(p.git_blob,s.git_blob,"scope blob");eq(p.bytes,s.bytes,"scope bytes");
  eq(ls.length,i.lines,"source EOF line count");eq(n.lines,i.lines,"note line count");eq(f.normal_complete_fetch,true,"normal original fetch");
  eq(f.semantic_credit,0,"fetch alone zero credit");eq(n.full_semantic_read,true,"full semantic read");
  need(["implementation","test"].includes(n.role),"ordinary role");roles[n.role]++;
  for(const k of ["summary","actual_consumer","limitations"])need(typeof n[k]==="string"&&n[k].length>0,"substantive bounded note "+k);
  eq(n.execution,0,"no project evaluation in notes");
  const rs=full.filter(x=>x.path===i.path).sort((a,b)=>a.start_line-b.start_line);let cursor=1;
  for(const r of rs){eq(r.start_line,cursor,"contiguous no duplicate full reads");need(r.end_line>=r.start_line,"positive range");cursor=r.end_line+1;}
  eq(cursor,i.lines+1,"complete source EOF");
  eq(JSON.stringify(rs.map(x=>x.id)),JSON.stringify(n.read_ids),"notes actual source-order ranges");
  totalBytes+=s.bytes;totalLines+=i.lines;
 }
 eq(totalBytes,578791,"all source bytes");eq(totalLines,16453,"all source lines");eq(roles.implementation,44,"44 implementation candidate");eq(roles.test,6,"6 test");
 for(const r of rows){
  const p=pm.get(r.id),s=input.sources[r.path];need(p&&s,"actual plan/source exist");
  for(const k of ["path","source_git_blob","start_line","end_line","bytes","sha256","git_blob"])eq(r[k],p[k],"actual plan pin "+k);
  eq(r.source_git_blob,s.git_blob,"display source identity");eq(r.complete_display_pending,false,"display final state");
  need(Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.start_line<=r.end_line&&r.end_line<=s.lines,"range bounded");
  const h=pinText(lines(s.content).slice(r.start_line-1,r.end_line).join(""));
  for(const k of ["bytes","sha256","git_blob"])eq(r[k],h[k],"complete exact range identity");
  if(r.display_complete){eq(r.read_credit,1,"full credit");}else{eq(r.read_credit,0,"rejection zero");need(typeof r.reason==="string"&&r.reason.includes("truncated"),"actual truncation reason");}
 }
 const replacements={b60r050:["b60r167","b60r168"],b60r051:["b60r169","b60r170"]};
 eq(JSON.stringify(bad.map(x=>x.id).sort()),JSON.stringify(Object.keys(replacements)),"only actual two rejections");
 for(const b of bad){
  eq(JSON.stringify(b.replacement_ids),JSON.stringify(replacements[b.id]),"replacement IDs");let cursor=b.start_line,raw="";
  for(const id of b.replacement_ids){const r=rm.get(id);need(r&&r.display_complete===true&&r.read_credit===1,"replacement complete");eq(r.path,b.path,"replacement same source");eq(r.source_git_blob,b.source_git_blob,"replacement same blob");eq(r.start_line,cursor,"replacement contiguous");eq(pm.get(id).replacement_for,b.id,"replacement origin");cursor=r.end_line+1;raw+=lines(input.sources[r.path].content).slice(r.start_line-1,r.end_line).join("");}
  eq(cursor,b.end_line+1,"replacement exact interval");const h=pinText(raw);for(const k of ["bytes","sha256","git_blob"])eq(h[k],b[k],"replacement exact bytes");
 }
 for(const[k,v]of Object.entries({source_count:50,total_bytes:578791,total_lines:16453,original_ranges:166,actual_records:170,complete_ranges:168,rejected_ranges:2,rejected_credit:0,pending_ranges:0,replacements:4,extra_context_path_credit:0}))eq(receipt[k],v,"receipt "+k);
 for(const[key,name]of [["source_identities","SOURCE_IDENTITIES.json"],["notes","SEMANTIC_NOTES.json"],["actual_ledger","READ_LEDGER.actual.json"],["actual_final_plan","RANGE_PLAN.final.json"]])for(const k of ["git_blob","bytes","sha256"])eq(receipt[key][k],D[name][k],"receipt exact linked artifact");
 eq(ledger.complete_range_count,168,"ledger summary");eq(ledger.rejected_range_count,2,"ledger zero-credit count");eq(noted.formal_predecessor,2943,"notes formal predecessor");eq(noted.ROOT_new_fifty_acceptance,false,"notes author only");
 const accept=JSON.parse(E.previous_acceptance.content),prev=JSON.parse(E.previous_delta.content);
 eq(accept.accepted,true,"ROOT previous accepted");eq(accept.total_formal,2943,"ROOT previous formal2943");eq(accept.accepted_delta,E.previous_delta.git_blob,"ROOT delta pin");eq(accept.range_receipt,E.previous_ranges.git_blob,"ROOT range pin");
 eq(accept.source_commit,commit,"ROOT previous commit");eq(accept.source_tree,tree,"ROOT previous tree");eq(accept.role_classification_pending,217,"ROOT original classification");
 eq(prev.current_reviewed_path_count,2943,"previous delta count");eq(prev.accepted_delta.length,50,"previous last50");eq(prev.prior_count,2893,"previous prior count");
 eq(pred.accepted_paths,2943,"additive actual predecessor");eq(delta.formal_predecessor_count,2943,"delta formal2943");
 eq(delta.formal_predecessor_receipt,E.previous_acceptance.git_blob,"new delta previous receipt");eq(delta.formal_predecessor_delta,E.previous_delta.git_blob,"new delta previous source delta");eq(delta.formal_predecessor_range_receipt,E.previous_ranges.git_blob,"new delta previous range");
 const prior=input.prior_accepted;
 eq(prior.length,2943,"inherited accepted2943");
 const priorCanonical=prior.map(({path,git_blob,bytes})=>({path,git_blob,bytes})).sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
 const proj=pinText(JSON.stringify(priorCanonical,null,2)+"\n");
 for(const k of ["bytes","sha256","git_blob"])eq(proj[k],delta.reconstruct_prior.canonical_identity_projection[k],"compact inherited identity projection");
 eq(delta.reconstruct_prior.canonical_identity_projection.artifact_uploaded,false,"old full set not duplicated");
 eq(delta.reconstruct_prior.base_full_2693,"cd5ff621f0bd4cb14797d58089db2f7e9b7da199","accepted base identity");
 eq(JSON.stringify(delta.reconstruct_prior.ordered_accepted_delta_blobs),JSON.stringify(["5e9d78e39abda1c92b026682691fd6f9051a4acd","5196c2bee89957f94be1433f52efc0c7135c702e","9d7ce15274e4e278f38ce8497005ec111f82e98f","9b8650a86cea649cdafa2b16b8f496278b765530",E.previous_delta.git_blob]),"accepted chain order");
 const union=new Map();
 for(const p of priorCanonical){need(!union.has(p.path),"inherited unique");const c=cats.get(p.path);need(c,"inherited catalog");eq(p.git_blob,c.sha,"inherited same blob");eq(p.bytes,c.size,"inherited same bytes");union.set(p.path,p);}
 eq(union.size,2943,"unique inherited2943");
 for(const p of prev.accepted_delta){const q=union.get(p.path);need(q,"last accepted fifty in inherited set");eq(q.git_blob,p.git_blob,"last accepted blob");eq(q.bytes,p.bytes,"last accepted size");}
 eq(delta.new_files.length,50,"new delta fifty");
 for(const x of delta.new_files){const i=sm.get(x.path),n=nm.get(x.path);need(i&&n&&!union.has(x.path),"new disjoint path");
  for(const k of ["git_blob","bytes","sha256","lines"])eq(x[k],i[k],"delta new source identity");
  eq(x.semantic_read_complete,true,"delta semantic read");eq(x.read_credit,1,"delta one credit");
  eq(x.class,n.role==="test"?"test_or_test_support_source":"implementation_candidate","limited role mapping");
  eq(x.original_classification_pending,false,"no new pending classifier");
  eq(JSON.stringify(x.read_ids),JSON.stringify(n.read_ids),"delta ranges");union.set(x.path,x);
 }
 eq(union.size,2993,"candidate exact2993");eq(delta.candidate_total,2993,"candidate count");eq(delta.remaining_after_candidate,9643,"remaining9643");eq(delta.ROOT_formally_accepted_at_delivery,2943,"formal unchanged");eq(delta.new_fifty_ROOT_acceptance,false,"ROOT new50 still pending");
 for(const[key,name]of [["new_source_manifest","SOURCE_IDENTITIES.json"],["new_notes","SEMANTIC_NOTES.json"],["new_read_ledger","READ_LEDGER.actual.json"],["new_read_receipt","READ_RECEIPT.json"]])eq(delta[key],D[name].git_blob,"delta linked source evidence");
 eq(classes.ROOT_formal_pending,217,"inherited pending217");eq(classes.new_original_classifier_pending,0,"new pending0");eq(classes.candidate_pending_after,217,"candidate pending217");eq(classes.author_role_counts.implementation_candidate,44,"role44");eq(classes.author_role_counts.test_or_test_support_source,6,"role6");
 eq(classes.remaining_hepta_paths_after_candidate,[...cats.values()].filter(x=>x.path.startsWith("codex-rs/hepta-")&&!union.has(x.path)).length,"remaining hepta catalog paths");
 const nextSet=new Set();let nextBytes=0;eq(next.files.length,50,"next50");for(const p of next.files){need(!union.has(p.path)&&!nextSet.has(p.path),"next unread unique");nextSet.add(p.path);const c=cats.get(p.path);need(c,"next catalog");eq(p.git_blob,c.sha,"next fixed blob");eq(p.bytes,c.size,"next fixed size");nextBytes+=p.bytes;}
 eq(nextBytes,859642,"next byte menu");eq(next.total_bytes,nextBytes,"next size");eq(next.whole_file_semantic_credit_awarded,0,"next credit0");
 const follow=parse("FUNCTIONAL_FOLLOWUPS.json");eq(follow.findings.length,1,"one confirmed ordinary issue");eq(follow.findings[0].id,"F60-01","finding identity");eq(follow.findings[0].execution,false,"no issue reproduction");eq(follow.candidate_source_changes,0,"no production delta");
 for(const k of ["DD25_coverage_transfer","current_main_coverage_transfer","whole_repository_audit_complete","ref_updated"])eq(delta[k],false,"bounded scope "+k);
 for(const k of ["project_tests_executed","scientific_experiments","H_calls"])eq(delta[k],0,"no execution "+k);
 return{schema:"b60-author-text-metadata-result-v1",status:"NORMAL",checks,source_count:50,source_bytes:totalBytes,source_lines:totalLines,complete_ranges:168,rejected_ranges:2,rejected_credit:0,pending:0,formal_predecessor:2943,candidate_union:2993,remaining_fixed_paths:9643,classification_pending:217,new_pending:0,next_paths:50,next_bytes:nextBytes,tests:0,science:0,H:0,project_code_evaluated:0,refs:0,ROOT_new_fifty_acceptance:false,scope:"Only immutable text identities, complete visible range/replacement records, fixed catalog and inherited accepted-identity union. Old accepted semantic evidence is referenced rather than re-evaluated. No project source is executed."};
}

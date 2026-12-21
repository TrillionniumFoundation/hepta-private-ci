function verifyB62(I,pinText){
 let checks=0;
 function need(v,m){checks++;if(!v)throw Error(m);}
 function eq(a,b,m){need(a===b,m);}
 function same(a,b,m){eq(JSON.stringify(a),JSON.stringify(b),m);}
 const K=["bytes","sha256","git_blob"],D=I.documents,E=I.external;
 function pin(x,label,normal=true){need(x&&typeof x.content==="string",label+" full text");const p=pinText(x.content);for(const k of K)eq(x[k],p[k],label+" "+k);if(normal)eq(x.normal_fullfetch,true,label+" normal fullfetch");return x.content;}
 const parse=n=>JSON.parse(D[n].content),lines=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 const commit="9b849ab60cb26677831b3fcac409317093e9585e",tree="87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
 for(const[n,x]of Object.entries(D)){pin(x,n);eq(x.normal_create,true,n+" normal create");}
 for(const[n,x]of Object.entries(E))pin(x,"external "+n);
 const menu=parse("METADATA_INPUT.json");
 for(const[n,p]of Object.entries(menu.documents)){need(D[n],"input document");for(const k of K)eq(D[n][k],p[k],"bound document "+n);}
 for(const[n,p]of Object.entries(menu.external)){need(E[n],"input external");for(const k of K)eq(E[n][k],p[k],"bound external "+n);}
 for(const k of K){eq(menu.verifier[k],D["verify_metadata.js"][k],"verifier pin");eq(menu.integrity_helper[k],E.integrity_helper[k],"integrity pin");}
 const scope=parse("FIXED_SCOPE.json"),basis=parse("SCOPE_ADMISSION.initial.json"),ids=parse("SOURCE_IDENTITIES.json"),initial=parse("RANGE_PLAN.initial.json"),planned=parse("RANGE_PLAN.final.json"),ledger=parse("READ_LEDGER.actual.json"),sem=parse("SEMANTIC_NOTES.json"),receipt=parse("READ_RECEIPT.json"),delta=parse("COVERAGE_DELTA.json"),pred=parse("ROOT_FORMAL_PREDECESSOR.json"),classes=parse("CLASSIFICATION_PENDING.json"),next=parse("NEXT_SCOPE_PLAN.json"),fetch=parse("SOURCE_FETCH_LEDGER.json"),snap=parse("READING_ALL50_SNAPSHOT.json");
 for(const x of[scope,basis,ids,planned,ledger,sem,receipt,delta,pred,classes,next]){eq(x.source_commit,commit,"fixed commit");eq(x.source_tree,tree,"fixed tree");}
 eq(D["FIXED_SCOPE.json"].content,E.original_scope.content,"original menu unchanged");
 eq(scope.previous_paths_formally_root_accepted,2993,"historical scope formal");eq(scope.previous_paths_after_batch61_candidate,3043,"historical pending B61");
 eq(basis.formal_prior_count,2993,"admission history");eq(basis.candidate_prior_b61_count,50,"admission pending50");
 const catDoc=JSON.parse(E.catalog.content);eq(catDoc.commit,commit,"catalog commit");eq(catDoc.root_tree,tree,"catalog root");eq(catDoc.complete,true,"catalog complete");
 const cat=new Map(catDoc.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));eq(cat.size,12636,"catalog12636");
 const root=JSON.parse(E.b61_acceptance.content),rdelta=JSON.parse(E.b61_delta.content),rrange=JSON.parse(E.b61_ranges.content);
 eq(E.b61_acceptance.git_blob,"e790eb4cca6a32a56cc4ef7930ad8f6c086e78fb","ROOT receipt exact");eq(root.prior,2993,"ROOT prior");eq(root.added,50,"ROOT add");eq(root.candidate,3043,"ROOT total");eq(root.total,12636,"ROOT catalog");eq(root.delta,E.b61_delta.git_blob,"ROOT delta binding");eq(root.range_receipt,E.b61_ranges.git_blob,"ROOT ranges binding");eq(root.root_raw_byte_range_tree_set_verified,true,"ROOT verified");eq(root.main_or_DD25_coverage_transfer,false,"no transfer");
 eq(rdelta.files.length,50,"ROOT B61 files");eq(rrange.valid_ranges,214,"ROOT B61 ranges");eq(rrange.rejected_ranges_zero_credit,3,"ROOT B61 rejects");eq(rrange.checks,3497,"ROOT B61 metadata checks");
 eq(pred.formal_predecessor.paths,3043,"final formal");eq(pred.formal_predecessor.acceptance,E.b61_acceptance.git_blob,"formal source");eq(pred.initial_scope_admission.formal,2993,"old formal retained");
 const prior=I.prior.map(({path,git_blob,bytes})=>({path,git_blob,bytes})).sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
 const pp=pinText(JSON.stringify(prior,null,2)+"\n"),ppExpected=delta.reconstruct_prior.canonical_identity_projection;
 for(const k of K){eq(pp[k],ppExpected[k],"prior projection pin");eq(pp[k],menu.prior_identity_projection[k],"prior input pin");}
 eq(prior.length,3043,"prior3043");const pm0=new Map(prior.map(x=>[x.path,x]));eq(pm0.size,3043,"prior unique");
 for(const p of prior){const c=cat.get(p.path);need(c,"prior path in catalog");eq(c.sha,p.git_blob,"prior fixed blob");eq(c.size,p.bytes,"prior fixed size");}
 for(const p of rdelta.files){const c=pm0.get(p.path);need(c,"ROOT B61 in prior");eq(c.git_blob,p.git_blob,"ROOT B61 exact blob");eq(c.bytes,p.bytes,"ROOT B61 exact bytes");}
 const notes=sem.files,plan=planned.ranges,rows=ledger.records,sm=new Map(ids.files.map(x=>[x.path,x])),nm=new Map(notes.map(x=>[x.path,x])),fm=new Map(fetch.map(x=>[x.path,x])),sc=new Map(scope.files.map(x=>[x.path,x]));
 for(const n of[ids.files.length,notes.length,fetch.length,scope.files.length,sm.size,nm.size,fm.size,sc.size,Object.keys(I.sources).length])eq(n,50,"fifty unique source sets");
 eq(initial.length,177,"initial177");eq(plan.length,180,"final180");eq(rows.length,180,"events180");
 const pm=new Map(plan.map(x=>[x.id,x])),rm=new Map(rows.map(x=>[x.id,x]));eq(pm.size,180,"unique plan IDs");eq(rm.size,180,"unique event IDs");
 const RK=["path","source_git_blob","start_line","end_line","bytes","sha256","git_blob"];
 for(const p of initial){const q=pm.get(p.id);need(q,"old range remains");for(const k of RK)eq(q[k],p[k],"initial range exact");}
 const full=rows.filter(x=>x.display_complete===true&&x.read_credit===1),bad=rows.filter(x=>x.display_complete===false&&x.read_credit===0);
 eq(full.length,177,"complete177");eq(bad.length,3,"reject3");eq(full.length+bad.length,rows.length,"no unclassified event");
 let bytes=0,lineCount=0,rangeBytes=0;const roles={implementation:0,test:0};
 for(const i of ids.files){
  const s=I.sources[i.path],n=nm.get(i.path),f=fm.get(i.path),p=sc.get(i.path),c=cat.get(i.path);need(s&&n&&f&&p&&c,"source evidence exists");
  const raw=pin(s,"source "+i.path,false),ls=lines(raw);for(const k of K){eq(i[k],s[k],"source manifest pin");eq(n[k],s[k],"note source pin");eq(f[k],s[k],"fetch source pin");}
  eq(p.git_blob,s.git_blob,"scope blob");eq(p.bytes,s.bytes,"scope bytes");eq(c.sha,s.git_blob,"catalog source blob");eq(c.size,s.bytes,"catalog source bytes");eq(f.status,"normal_fullfetch_exact","normal source fetch");eq(f.read_credit,0,"fetch is not reading");
  eq(i.lines,ls.length,"source lines");eq(n.lines,ls.length,"note lines");eq(n.full_semantic_read,true,"full semantic note");eq(n.execution,0,"no source execution");need(!pm0.has(i.path),"disjoint formal prior");
  need(typeof n.summary==="string"&&n.summary.length>20,"substantive summary");need(typeof n.actual_consumer==="string"&&n.actual_consumer.length>20,"actual consumer");need(typeof n.limitations==="string"&&n.limitations.length>20,"limits");
  need(["implementation","test"].includes(n.role),"role");roles[n.role]++;
  const nr=full.filter(x=>x.path===i.path);same(n.read_ids,nr.map(x=>x.id),"note exact complete IDs");const cover=new Uint8Array(ls.length+1);
  for(const r of rows.filter(x=>x.path===i.path)){const q=pm.get(r.id);need(q,"range in plan");for(const k of RK)eq(r[k],q[k],"event matches plan");eq(r.source_git_blob,s.git_blob,"range source");eq(r.complete_display_pending,false,"not pending");need(Number.isInteger(r.start_line)&&Number.isInteger(r.end_line)&&r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=ls.length,"range bounds");
   const rp=pinText(ls.slice(r.start_line-1,r.end_line).join(""));for(const k of K)eq(r[k],rp[k],"range exact bytes");
   if(r.display_complete){eq(r.read_credit,1,"complete credit");rangeBytes+=r.bytes;for(let j=r.start_line;j<=r.end_line;j++)cover[j]++;}else{eq(r.read_credit,0,"reject zero");need(typeof r.reason==="string"&&r.reason.includes("truncated"),"rejection preserved");}
  }
  for(let j=1;j<=ls.length;j++)eq(cover[j],1,"line covered exactly once");
  for(const a of n.key_ranges){need(Array.isArray(a)&&a.length===2&&a[0]>=1&&a[1]>=a[0]&&a[1]<=ls.length,"semantic key range");}
  bytes+=s.bytes;lineCount+=ls.length;
 }
 eq(bytes,708110,"bytes");eq(lineCount,19224,"lines");eq(rangeBytes,708110,"accepted range bytes");eq(roles.implementation,23,"impl23");eq(roles.test,27,"tests27");
 same(bad.map(x=>x.id),["b62r078","b62r079","b62r080"],"rejected history");
 for(const[a,b]of[["b62r078","b62r178"],["b62r079","b62r179"],["b62r080","b62r180"]]){const x=rm.get(a),y=rm.get(b),p=pm.get(b);eq(x.read_credit,0,"old zero");eq(y.read_credit,1,"new complete");same(p.replaces,[a],"explicit replacement");for(const k of RK)eq(x[k],y[k],"exact interval replacement");}
 same(snap.notes,notes,"final snapshot notes");same(snap.reads,rows,"final snapshot actual ledger");same(snap.plan,plan,"final snapshot plan");eq(snap.local_exact,false,"snapshot no local write");
 for(const[n,key]of[["SOURCE_IDENTITIES.json","source_identities"],["SEMANTIC_NOTES.json","notes"],["READ_LEDGER.actual.json","actual_ledger"],["RANGE_PLAN.final.json","actual_final_plan"]])for(const k of K)eq(receipt[key][k],D[n][k],"receipt pin");
 for(const[k,v]of Object.entries({source_count:50,total_bytes:708110,total_lines:19224,original_ranges:177,actual_records:180,complete_ranges:177,rejected_ranges:3,rejected_credit:0,pending_ranges:0,replacements:3,formal_predecessor:3043,candidate_union:3093}))eq(receipt[k],v,"receipt count "+k);
 for(const[n,key]of[["SOURCE_IDENTITIES.json","new_source_manifest"],["SEMANTIC_NOTES.json","new_notes"],["READ_LEDGER.actual.json","new_read_ledger"],["READ_RECEIPT.json","new_read_receipt"]])for(const k of K)eq(delta[key][k],D[n][k],"delta pin");
 eq(delta.formal_predecessor_count,3043,"delta formal");eq(delta.candidate_total,3093,"candidate");eq(delta.remaining_after_candidate,9543,"remaining");eq(delta.new_fifty_ROOT_acceptance,false,"not ROOT accepted");eq(delta.whole_repository_audit_complete,false,"not all repo");eq(delta.DD25_coverage_transfer,false,"no DD25 transfer");eq(delta.current_main_coverage_transfer,false,"no main transfer");
 eq(classes.ROOT_formal_pending,217,"classification217");eq(classes.new_original_classifier_pending,0,"no new pending");eq(classes.author_role_is_original_global_classifier,false,"author roles not original classifier");
 const union=new Set([...prior.map(x=>x.path),...ids.files.map(x=>x.path)]);eq(union.size,3093,"unique3093");
 eq(next.files.length,50,"next50");eq(new Set(next.files.map(x=>x.path)).size,50,"next unique");let nb=0;
 for(const p of next.files){const c=cat.get(p.path);need(c,"next catalog");eq(c.sha,p.git_blob,"next blob");eq(c.size,p.bytes,"next bytes");need(!union.has(p.path),"next unread");nb+=p.bytes;}eq(nb,720249,"next bytes");eq(next.whole_file_semantic_credit_awarded,0,"next zero credit");
 const follow=parse("FOLLOWUPS.json");eq(follow.new_confirmed_production_defects,0,"no invented production defect");eq(follow.no_fault_reproduction,true,"no reproduction");eq(follow.tests_executed,0,"no tests");
 for(const k of["project","tests","H","science","refs"])eq(receipt[k],0,"no execution "+k);
 return{schema:"b62-author-text-metadata-result-v1",status:"normal",checks,source_commit:commit,source_tree:tree,source_count:50,source_bytes:bytes,source_lines:lineCount,accepted_ranges:177,rejected_zero_credit:3,pending_ranges:0,formal_predecessor:3043,candidate_union:3093,classification_pending:217,next_files:50,next_bytes:nb,project_tests:0,scientific_experiments:0,H_calls:0,refs_written:0,local_files_written:0,ROOT_new_fifty_acceptance:false,limitations:["Text identities/ranges/sets are verified; semantic judgment is the separately recorded complete reading.","No project/test/model/science code is run by this verifier.","Prior exact identity projection must be reconstructed from the specified accepted objects; no complete prior coverage is duplicated."]};
}

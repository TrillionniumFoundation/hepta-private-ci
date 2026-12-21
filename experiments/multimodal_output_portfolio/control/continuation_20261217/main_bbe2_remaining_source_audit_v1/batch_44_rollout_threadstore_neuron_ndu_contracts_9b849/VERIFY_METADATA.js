async function verify_b44(I, getText, pinText) {
 let checks=0; function ok(v,m){checks++;if(!v)throw Error(m);}
 const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b), lines=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 const P=new Map(I.payloads.map(x=>[x.filename,x])),cache=new Map;
 async function text(p){ok(p&&p.git_blob,"pin");let s=cache.get(p.git_blob);if(s===undefined){s=await getText(p.git_blob);ok(typeof s==="string","missing text");cache.set(p.git_blob,s);}const q=pinText(s);ok(q.git_blob===p.git_blob,"Git");ok(q.sha256===p.sha256,"SHA");ok(q.bytes===p.bytes,"bytes");return s;}
 async function doc(n){ok(P.has(n),"payload "+n);return JSON.parse(await text(P.get(n)));}
 async function ext(n){return JSON.parse(await text(I.external[n]));}
 ok(I.schema==="hepta-b44-author-metadata-input-v1","input");ok(!I.project_execution&&I.H_calls===0&&I.ref_writes===0,"execution");
 ok(P.size===I.payloads.length,"unique payloads");
 for(const p of I.payloads){ok(p.normal_create&&p.normal_fullfetch&&!p.local_exact,"normal immutable");await text(p);}
 const T=await ext("fixed_tree"),prior=await ext("prior_B43_coverage"),formal=await ext("formal_B36_fixed"),formalDD=await ext("formal_B36_DD25"),proof=await ext("DD25_tree_proof"),oldClass=await ext("prior_B43_classification");
 ok(T.complete&&T.commit===I.fixed_commit&&T.root_tree===I.fixed_tree,"fixed tree");
 const E=new Map(T.entries.map(e=>[e.path,e])),blobs=T.entries.filter(e=>e.type==="blob");
 ok(E.size===T.entries.length&&blobs.length===12636,"tree completeness");
 for(const e of T.entries){ok(typeof e.path==="string","path");ok(typeof e.sha==="string"&&e.sha.length===40,"tree pin");}
 const scope=await doc("FIXED_SCOPE_INPUT.json"),manifest=await doc("SOURCE_IDENTITY_MANIFEST.json"),notes=await doc("SOURCE_READ_NOTES.json"),reads=await doc("COMPLETE_READ_LEDGER.json"),reject=await doc("REJECTED_READ_HISTORY.json"),plan=await doc("RANGE_PLAN.final.json"),C=await doc("CURRENT_COVERAGE.json"),classes=await doc("CLASSIFICATION_PENDING.json"),D=await doc("DD25_TRANSFER.json"),next=await doc("NEXT_SCOPE_PLAN.final.json");
 ok(scope.source_commit===I.fixed_commit&&scope.source_tree===I.fixed_tree,"scope");
 ok(scope.files.length===50&&manifest.files.length===50&&notes.length===50,"50 files");
 const raw=new Map,SM=new Map(manifest.files.map(f=>[f.path,f]));let totalBytes=0,totalLines=0;
 ok(SM.size===50&&manifest.normal_fullfetch_count===50&&manifest.identity_does_not_grant_semantic_credit,"manifest");
 for(const f of manifest.files){const e=E.get(f.path),s=scope.files.find(x=>x.path===f.path);ok(e&&e.type==="blob"&&e.sha===f.git_blob&&e.size===f.bytes,"fixed raw");ok(s&&s.git_blob===f.git_blob&&s.bytes===f.bytes,"scope raw");const v=await text(f);raw.set(f.path,v);ok(lines(v).length===f.lines,"line count");totalBytes+=f.bytes;totalLines+=f.lines;}
 ok(totalBytes===906192&&totalLines===18275,"raw totals");
 const RM=new Map(reads.map(r=>[r.id,r])),PM=new Map(plan.map(p=>[p.planned_id,p])),full=reads.filter(r=>r.display_complete&&r.read_credit===1);
 ok(RM.size===171&&PM.size===171&&reads.length===171&&plan.length===171,"171 unique attempts");
 ok(full.length===168&&reject.rejected.length===3&&reads.filter(r=>!r.display_complete&&r.read_credit===0).length===3,"168/3 displays");
 for(const r of reads){const p=PM.get(r.id),f=SM.get(r.path);ok(!r.complete_display_pending&&p&&f&&r.git_blob===f.git_blob,"read pin/state");for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])ok(r[k]===p[k],"range plan "+k);const a=lines(raw.get(r.path));ok(r.start_line>=1&&r.end_line>=r.start_line&&r.end_line<=a.length,"range bounds");const q=pinText(a.slice(r.start_line-1,r.end_line).join(""));ok(q.bytes===r.range_bytes&&q.sha256===r.range_sha256,"range bytes");}
 for(const r of reject.rejected){ok(eq(r,RM.get(r.id))&&!r.display_complete&&r.read_credit===0,"reject preserved");ok(r.reason==="Output exceeded the available model context and was truncated"&&r.replacement_ids.length===1,"actual rejection");const n=RM.get(r.replacement_ids[0]);ok(n&&n.replaces===r.id&&n.display_complete&&n.read_credit===1,"replacement");for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])ok(n[k]===r[k],"replacement exact "+k);}
 const NC={},NP=new Set;
 for(const n of notes){ok(!NP.has(n.path),"unique note");NP.add(n.path);const f=SM.get(n.path);ok(f&&n.git_blob===f.git_blob&&n.bytes===f.bytes&&n.sha256===f.sha256&&n.lines===f.lines,"note pin");ok(n.semantic_read_complete&&n.read_credit===1,"semantic declaration");const rr=full.filter(x=>x.path===n.path).sort((a,b)=>a.start_line-b.start_line);let pos=1;for(const r of rr){ok(r.start_line===pos,"partition");pos=r.end_line+1;}ok(pos===n.lines+1,"EOF");ok(eq(n.read_ids,rr.map(x=>x.id))&&eq(n.read_ranges,rr.map(x=>[x.start_line,x.end_line])),"note refs");ok(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>20&&Array.isArray(n.ordinary_gaps_zh)&&typeof n.product_chain_zh==="string","semantic note fields");NC[n.class]=(NC[n.class]||0)+1;}
 ok(NC.documentation_or_license===32&&NC.implementation_candidate===14&&NC.test_or_test_support_source===4,"classes");
 const OLD=new Map(prior.current_reviewed_files.map(x=>[x.path,x])),CUR=new Map(C.current_reviewed_files.map(x=>[x.path,x]));
 ok(OLD.size===2143&&prior.current_reviewed_path_count===2143,"prior 2143");ok(CUR.size===2193&&C.current_reviewed_files.length===2193&&C.current_reviewed_path_count===2193,"candidate2193");
 for(const[p,r]of OLD)ok(eq(r,CUR.get(p)),"inherited exact");
 for(const n of notes){ok(!OLD.has(n.path),"new unique");ok(eq({...n,scope:"new_full_semantic_coverage_batch44_same_blob_9b849"},CUR.get(n.path)),"new row exact");}
 for(const[p,r]of CUR){const e=E.get(p);ok(e&&e.type==="blob"&&e.sha===r.git_blob&&e.size===r.bytes,"coverage pin");}
 ok(formal.current_reviewed_path_count===1793&&formal.current_reviewed_files.length===1793,"formal1793");
 for(const r of formal.current_reviewed_files){const n=CUR.get(r.path);ok(n&&n.git_blob===r.git_blob&&n.bytes===r.bytes,"formal identity retained");}
 ok(C.formal_inherited_count===1793&&C.root_formally_accepted_at_delivery===1793&&C.inherited_pending_root_count===350,"formal boundary");
 ok(C.remaining_repository_unique_paths===10443&&12636-CUR.size===10443,"remaining10443");
 ok(!C.whole_repository_audit_complete&&!C.repository_code_executed&&!C.tests_executed&&!C.ref_updated,"coverage no execution");
 ok(classes.unresolved_classification_count===25&&eq(classes.unresolved_paths,oldClass.unresolved_paths)&&!classes.exact_per_class_remaining&&C.unallocated_class_decrements===25,"unresolved classes retained");
 for(const[k,v]of Object.entries(prior.remaining_repository_class_counts_partial))ok(C.remaining_repository_class_counts_partial[k]===v-(NC[k]||0),"class decrement");
 ok(eq(C.remaining_hepta_class_counts,prior.remaining_hepta_class_counts)&&C.remaining_hepta_unique_paths===172,"Hepta unchanged");
 const HR=blobs.filter(e=>e.path.startsWith("codex-rs/hepta-")&&e.path.endsWith(".rs"));ok(HR.length===1535&&HR.every(e=>CUR.has(e.path)),"Hepta Rust candidate only");
 ok(proof.old_commit===I.fixed_commit&&proof.new_commit==="dd25ea192c1be82044066706d38d894f74865ee6"&&proof.changed_leaf_blobs===4,"DD proof");
 const changes=proof.levels.at(-1).changed,CH=new Map(changes.map(x=>[x.path,x])),DD=new Map(formalDD.current_reviewed_files.map(x=>[x.path,x])),FDP=new Set(DD.keys());
 ok(CH.size===4&&DD.size===1795&&formalDD.current_reviewed_path_count===1795,"DD formal");
 for(const c of changes){const d=DD.get(c.path);ok(d&&d.git_blob===c.new.sha&&d.bytes===c.new.size,"DD changed new");}
 for(const[p,r]of CUR)if(!CH.has(p)){const d=DD.get(p);ok(!d||(d.git_blob===r.git_blob&&d.bytes===r.bytes),"DD same blob");if(!d)DD.set(p,r);}
 ok(DD.size===2193&&D.author_candidate_count===2193&&D.formal_accepted===1795&&!D.ROOT_candidate_acceptance&&!D.current7e606_transfer,"DD candidate boundary");
 const pend=[...DD.values()].filter(x=>!FDP.has(x.path)).map(x=>({path:x.path,git_blob:x.git_blob,bytes:x.bytes}));
 ok(pend.length===398&&eq(pend,D.same_blob_candidate_new_to_formal),"DD pending set");
 ok(eq(D.this_batch_same_blob,notes.map(x=>({path:x.path,git_blob:x.git_blob,bytes:x.bytes}))),"DD batch same blobs");
 ok(next.files.length===50&&new Set(next.files.map(x=>x.path)).size===50,"next50");let nb=0;
 for(const n of next.files){const e=E.get(n.path);ok(!CUR.has(n.path)&&e&&e.type==="blob"&&e.sha===n.git_blob&&e.size===n.bytes,"next pin");nb+=n.bytes;}
 ok(nb===909186&&next.total_bytes===909186&&next.whole_file_semantic_credit_awarded===false,"next no credit");
 const context=await doc("CONTEXT_SOURCE_MANIFEST.json"),cr=await doc("CONTEXT_READ_LEDGER.json");
 ok(context.new_full_path_credit===0&&cr.length===22,"context scope");
 for(const c of context.files){const e=E.get(c.path);ok(e&&e.sha===c.git_blob&&e.size===c.bytes&&c.normal_fullfetch&&c.new_full_path_credit===0,"context pin");raw.set(c.path,await text(c));}
 for(const r of cr){ok(r.display_complete&&!r.pending&&r.read_credit===1&&r.new_full_path_credit===0,"context displayed");const s=raw.get(r.path);ok(typeof s==="string","context source");const q=pinText(lines(s).slice(r.start_line-1,r.end_line).join(""));ok(q.bytes===r.range_bytes&&q.sha256===r.range_sha256,"context bytes");}
 const R=await doc("MINIMAL_POSTIMAGE_REPLACEMENTS.json"),PS=await doc("MINIMAL_POSTIMAGE_SCOPE.json");ok(R.edits.length===5&&PS.targets.length===2&&PS.hunk_count===5,"proposal shape");
 for(const t of PS.targets){let s=raw.get(t.path);ok(typeof s==="string"&&eq(pinText(s),t.preimage),"preimage");for(const e of R.edits.filter(e=>e.path===t.path)){ok(s.split(e.old).length===2,"unique replacement");s=s.replace(e.old,e.new);}const p=await text(P.get(I.proposed_documents[t.path]));ok(s===p,"post text");const q=pinText(p);ok(q.bytes===t.bytes&&q.sha256===t.sha256&&q.git_blob===t.git_blob,"post pin");ok(t.status==="static_uncompiled_proposal"&&!t.tests_executed,"proposal not run");}
 const patch=await text(P.get("MINIMAL_FUNCTIONAL.patch")),pl=patch.split("\n");ok(pl.pop()==="","patch LF");let i=0,hunks=0,files=0;
 while(i<pl.length){ok(pl[i].startsWith("--- a/"),"old header");const path=pl[i++].slice(6);ok(pl[i++]==="+++ b/"+path,"new header");files++;const old=raw.get(path).split("\n");ok(old.pop()==="","old LF");const out=[];let cursor=0;
  while(i<pl.length&&pl[i].startsWith("@@")){const m=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(pl[i++]);ok(m,"hunk header");hunks++;const start=+m[1]-1,oc=+m[2],ns=+m[3]-1,nc=+m[4];ok(start>=cursor,"hunk order");out.push(...old.slice(cursor,start));ok(out.length===ns,"new position");let a=0,b=0;
   while(i<pl.length&&!pl[i].startsWith("@@")&&!pl[i].startsWith("--- a/")){const s=pl[i++],tag=s[0],body=s.slice(1);ok(tag===" "||tag==="-"||tag==="+","patch tag");if(tag===" "||tag==="-"){ok(old[start+a]===body,"old hunk text");a++;}if(tag===" "||tag==="+"){out.push(body);b++;}}
   ok(a===oc&&b===nc,"hunk counts");cursor=start+a;
  }out.push(...old.slice(cursor));ok(out.join("\n")+"\n"===await text(P.get(I.proposed_documents[path])),"patch reconstruction");
 }
 ok(files===2&&hunks===5&&PS.regressions_status.includes("design only")&&!PS.resources_or_timeouts_changed&&!PS.dependency_changes,"proposal exact boundary");
 return {schema:"hepta-b44-author-metadata-result-v1",normal:true,checks,source_files:50,source_bytes:totalBytes,source_lines:totalLines,complete_ranges:168,rejected_ranges:3,replacement_ranges:3,context_ranges:22,context_new_path_credit:0,candidate_fixed_paths:2193,candidate_DD25_paths:2193,formal_fixed_paths:1793,formal_DD25_snapshot_paths:1795,fixed_remaining_paths:10443,Hepta_remaining_paths:172,Hepta_Rust_candidate_paths:1535,proposed_files:files,patch_hunks:hunks,next_files:50,next_bytes:nb,project_sources_executed:false,tests_executed:false,H_calls:0,ref_writes:0,source_semantics_proven_by_metadata:false,ROOT_acceptance:false,local_materialization_claimed:false,whole_repository_complete:false};
}

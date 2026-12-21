"use strict";
/* Pure B50 metadata receiver. Project source text is opaque and never evaluated. */
function verifyBatch50(input, blobs, pinText) {
 let checks=0;
 const need=(v,s)=>{checks++;if(!v)throw Error("B50 metadata "+checks+": "+s);};
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b),split=s=>s.match(/[^\n]*\n|[^\n]+$/g)||[];
 const ident=x=>({path:x.path,git_blob:x.git_blob,bytes:x.bytes}),key=x=>x.path+"\0"+x.git_blob+"\0"+x.bytes;
 const cached=new Map();
 function admit(p){need(p&&/^[0-9a-f]{40}$/.test(p.git_blob)&&/^[0-9a-f]{64}$/.test(p.sha256)&&Number.isSafeInteger(p.bytes),"pin shape");const s=blobs[p.git_blob];need(typeof s==="string","complete raw text");let q=cached.get(p.git_blob);if(!q){q=pinText(s);cached.set(p.git_blob,q);}need(q.git_blob===p.git_blob&&q.sha256===p.sha256&&q.bytes===p.bytes,"exact full identity "+p.git_blob);return s;}
 function index(a,field,label){need(Array.isArray(a),label+" array");const m=new Map();for(const x of a){need(x&&typeof x[field]==="string"&&!m.has(x[field]),label+" unique");m.set(x[field],x);}return m;}
 function equalRows(a,b,label){const am=index(a,"path",label+" left"),bm=index(b,"path",label+" right");need(am.size===bm.size,label+" count");for(const [p,x]of am)need(bm.has(p)&&key(x)===key(bm.get(p)),label+" exact");}
 need(input.schema==="hepta-b50-metadata-input-v1","input version");
 need(input.source_commit==="9b849ab60cb26677831b3fcac409317093e9585e"&&input.source_tree==="87bc796d1993c52fb13ebd1a45edd7b0cc446af2","fixed tree");
 need(input.project_source_execution===false&&input.H_calls===0&&input.science_runs===0&&input.ref_mutations===0&&input.local_exact===false,"pure metadata scope");
 const docs={},ext={};
 for(const p of input.documents){need(!Object.hasOwn(docs,p.filename),"unique doc");need(p.normal_create===true&&p.normal_fullfetch===true&&p.local_exact===false,"normal immutable doc");docs[p.filename]=admit(p);}
 for(const [n,p]of Object.entries(input.external))ext[n]=JSON.parse(admit(p));
 const get=n=>{need(Object.hasOwn(docs,n),"document exists "+n);return JSON.parse(docs[n]);};
 const tree=ext.fixed_tree,tm=index(tree.entries.filter(e=>e.type==="blob"),"path","fixed catalog");
 need(tree.complete===true&&tree.commit===input.source_commit&&tree.root_tree===input.source_tree&&tm.size===12636,"full fixed catalog");
 const manifest=get("SOURCE_IDENTITY_MANIFEST.json"),scope=get("FIXED_SCOPE_INPUT.json"),notes=get("SOURCE_READ_NOTES.json"),reads=get("COMPLETE_READ_LEDGER.json"),plan=get("RANGE_PLAN.final.json");
 const fm=index(manifest.files,"path","manifest"),sm=index(scope.files,"path","scope"),nm=index(notes,"path","notes"),raw=index(input.sources,"path","raw"),fetch=index(get("SOURCE_FETCH_LEDGER.actual.json"),"path","fetch"),rm=index(reads,"id","reads"),pm=index(plan,"planned_id","plan");
 need([fm,sm,nm,raw,fetch].every(m=>m.size===50),"50 fixed sources");
 need(scope.source_commit===input.source_commit&&scope.source_tree===input.source_tree&&scope.total_bytes===763771,"scope identity");
 need(reads.length===151&&plan.length===151,"151 attempts");
 const lines={},texts={};let bytes=0,lineCount=0;const classes={};
 for(const [path,p]of fm){
  const t=tm.get(path),n=nm.get(path),f=fetch.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"fixed raw identity");
  need(key(sm.get(path))===key(p)&&key(raw.get(path))===key(p),"raw menu identity");
  texts[path]=admit(p);need(admit(raw.get(path))===texts[path],"raw equality");lines[path]=split(texts[path]);need(lines[path].length===p.lines,"line count");
  bytes+=p.bytes;lineCount+=p.lines;
  need(f&&key(f)===key(p)&&f.sha256===p.sha256&&f.normal_fullfetch===true&&f.semantic_credit===0,"identity fetch no semantic credit");
  need(n&&key(n)===key(p)&&n.sha256===p.sha256&&n.lines===p.lines,"note raw identity");need(n.semantic_read_complete===true&&n.read_credit===1&&n.normal_fullfetch===true,"note complete");
  need(typeof n.semantic_summary_zh==="string"&&n.semantic_summary_zh.length>0&&typeof n.product_chain_zh==="string"&&n.product_chain_zh.length>0,"semantic/consumer notes");
  need(["implementation_candidate","test_or_test_support_source"].includes(n.class)&&n.author_read_label===n.class&&n.classification_normalization===null,"stable ordinary classes");classes[n.class]=(classes[n.class]||0)+1;
  const accepted=reads.filter(r=>r.path===path&&r.read_credit===1).sort((a,b)=>a.start_line-b.start_line);let at=1,joined="";
  for(const r of accepted){need(r.start_line===at,"continuous unique credit");at=r.end_line+1;joined+=lines[path].slice(r.start_line-1,r.end_line).join("");}
  need(at===p.lines+1&&joined===texts[path],"exact EOF union");need(same(n.read_ids,accepted.map(r=>r.id))&&same(n.read_ranges,accepted.map(r=>[r.start_line,r.end_line])),"note ranges");
 }
 need(bytes===763771&&lineCount===21252&&manifest.total_bytes===bytes&&manifest.total_lines===lineCount,"raw aggregate");
 need(classes.implementation_candidate===38&&classes.test_or_test_support_source===12,"38 implementations12 tests");
 let complete=0,rejected=0;
 for(const r of reads){const p=pm.get(r.planned_id),f=fm.get(r.path);need(p&&r.id===r.planned_id&&["path","git_blob","start_line","end_line","range_bytes","range_sha256"].every(k=>same(r[k],p[k])),"planned actual range");need(f&&r.git_blob===f.git_blob&&Number.isInteger(r.start_line)&&r.start_line>=1&&Number.isInteger(r.end_line)&&r.end_line>=r.start_line&&r.end_line<=f.lines,"range bounds");
  const h=pinText(lines[r.path].slice(r.start_line-1,r.end_line).join(""));need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256,"range bytes");
  need(r.complete_display_pending===false,"no pending source display");
  if(r.display_complete){complete++;need(r.read_credit===1&&!r.display_rejected,"complete credit");}
  else {rejected++;need(r.display_rejected===true&&r.read_credit===0&&typeof(r.reason||r.rejection_reason)==="string","reject zero");need(Array.isArray(r.replacement_ids)&&r.replacement_ids.length===1,"single actual replacement");
   const rr=rm.get(r.replacement_ids[0]);need(rr&&rr.display_complete===true&&rr.read_credit===1&&rr.replaces_rejected_id===r.id,"replacement actual");
   need(["path","git_blob","start_line","end_line","range_bytes","range_sha256"].every(k=>same(rr[k],r[k])),"replacement same exact range");
  }
 }
 need(complete===146&&rejected===5,"146 complete5 reject");
 need(same(get("REJECTED_READ_HISTORY.json"),reads.filter(r=>r.display_rejected)),"rejection history");
 const cm=get("CONTEXT_SOURCE_MANIFEST.json"),cr=get("CROSS_BATCH_CONTEXT_READS.json"),cx=index(cm.sources,"path","context manifest"),ir=index(input.context_sources,"path","context input");
 need(cx.size===14&&ir.size===14&&cm.whole_file_coverage_credit===0&&cr.length===27,"context finite count");
 const contextLines={};for(const [path,p]of cx){need(key(ir.get(path))===key(p),"context input identity");const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes,"context fixed raw");const text=admit(p);need(admit(ir.get(path))===text,"context full raw identity");contextLines[path]=split(text);need(contextLines[path].length===p.lines&&p.source_read_credit===0&&p.context_only===true,"context no whole credit");need(p.visible_ranges===cr.filter(r=>r.path===path&&r.display_complete).length,"context range count");}
 index(cr,"id","context display");
 for(const r of cr){const p=cx.get(r.path);need(p&&r.git_blob===p.git_blob&&r.start_line>=1&&r.end_line<=p.lines&&r.start_line<=r.end_line,"context bounds");const h=pinText(contextLines[r.path].slice(r.start_line-1,r.end_line).join(""));need(h.bytes===r.range_bytes&&h.sha256===r.range_sha256&&r.display_complete===true&&r.pending===false&&r.source_read_credit===0,"complete visible context no added coverage");}
 const old=ext.previous_B49_coverage,cov=get("CURRENT_COVERAGE.json"),cl=get("CLASSIFICATION_PENDING.json"),oldcl=ext.previous_B49_classification;
 need(old.current_reviewed_path_count===2443&&cov.same_blob_inherited_count===2443&&cov.current_reviewed_path_count===2493&&cov.formal_inherited_count===1793&&cov.root_formally_accepted_at_delivery===1793,"formal/candidate split");
 need(cov.prior_coverage_git_blob===input.external.previous_B49_coverage.git_blob,"predecessor pin");
 need(same(cov.current_reviewed_files.slice(0,2443),old.current_reviewed_files)&&same(cov.current_reviewed_files.slice(2443),notes)&&same(cov.new_full_read_files,notes),"exact inherited and new rows");
 const union=index(cov.current_reviewed_files,"path","coverage union");need(union.size===2493,"unique candidate");for(const [path,p]of union){const t=tm.get(path);need(t&&p.git_blob===t.sha&&p.bytes===t.size,"coverage fixed identity");}
 need(cov.remaining_repository_unique_paths===12636-union.size&&cov.remaining_repository_unique_paths===10143&&cov.whole_repository_audit_complete===false,"whole repo not done");
 need(same(cov.new_class_counts,classes)&&same(cov.new_semantic_role_counts,classes),"class aggregate");
 for(const [k,v]of Object.entries(old.remaining_repository_class_counts_partial))need(cov.remaining_repository_class_counts_partial[k]===v-(classes[k]||0),"class decrement");
 need(cov.unallocated_class_decrements===25&&cov.exact_per_class_remaining===false&&cl.unresolved_classification_count===25&&same(cl.unresolved_paths,oldcl.unresolved_paths),"classification uncertainty unchanged");
 need(cov.remaining_hepta_unique_paths===172&&same(cov.remaining_hepta_class_counts,old.remaining_hepta_class_counts)&&notes.every(n=>!n.hepta),"no inferred Hepta prefix coverage");
 const proof=ext.dd25_tree_proof,dd=get("DD25_TRANSFER.json"),formal=ext.formal_B36_DD25_COVERAGE;
 need(proof.old_commit===input.source_commit&&proof.old_tree===input.source_tree&&proof.new_commit===dd.source_commit&&proof.new_tree===dd.source_tree&&proof.changed_leaf_blobs===4,"DD25 exact proof pin");
 const changed=proof.levels.flatMap(l=>l.changed).filter(r=>r.old.type==="blob"),changes=index(changed,"path","changed leaves");
 need(changes.size===4&&dd.formal_accepted===1795&&dd.author_candidate_count===2493&&dd.ROOT_candidate_acceptance===false&&dd.current7e606_transfer===false,"DD25 formal/candidate boundary");
 const expected=[...union.values()].map(p=>{const c=changes.get(p.path);if(c){need(p.git_blob===c.old.sha&&p.bytes===c.old.size,"old changed excludes exact");return {path:p.path,git_blob:c.new.sha,bytes:c.new.size};}return ident(p);});
 const form=index(formal.current_reviewed_files,"path","DD25 formal");need(form.size===1795,"DD25 formal1795");
 const ex=index(expected,"path","DD25 expected");
 for(const [path,p]of form)need(ex.has(path)&&key(ex.get(path))===key(p),"formal DD25 retained");
 const extra=expected.filter(p=>!form.has(p.path));equalRows(dd.same_blob_candidate_new_to_formal,extra,"DD25 candidate additions");equalRows(dd.this_batch_same_blob,notes.map(ident),"DD25 current50");
 equalRows(dd.excluded_old_changed_blobs,changed.map(c=>({path:c.path,git_blob:c.old.sha,bytes:c.old.size})),"four old exclude");
 equalRows(dd.included_original_accepted_DD25_changed_blobs,changed.map(c=>({path:c.path,git_blob:c.new.sha,bytes:c.new.size})),"four new retain");
 const next=get("NEXT_SCOPE_PLAN.json"),nextm=index(next.files,"path","next menu");need(nextm.size===50&&next.whole_file_semantic_credit_awarded===0&&next.previous_paths_after_batch50_candidate===2493,"next uncredited50");let nb=0;for(const [path,p]of nextm){const t=tm.get(path);need(t&&t.sha===p.git_blob&&t.size===p.bytes&&!union.has(path),"next exact unread source");nb+=p.bytes;}need(nb===623554&&next.total_bytes===nb,"next bytes");
 const findings=get("FINDINGS.json");need(findings.length===3&&same(findings.map(f=>f.id),["F50-01","F50-02","F50-03"]),"three ordinary static findings");for(const f of findings)need(f.status==="static_confirmed_not_executed"&&f.project_tests_executed===false&&f.security_reproduction===false,"static no reproduction");
 const b=get("OBSERVATION_BOUNDARIES.json");need(b.formal_fixed===1793&&b.formal_DD25===1795&&b.candidate_fixed===2493&&b.candidate_DD25===2493&&b.root_accepted_this_batch===false&&b.refs_changed===false&&b.H_calls===0&&b.project_execution===false&&b.tests_executed===false&&b.science_execution===false&&b.local_exact===false,"scope truth");
 return {schema:"hepta-b50-author-metadata-result-v1",checks,passed:true,source_files:50,source_bytes:bytes,source_lines:lineCount,display_attempts:151,complete_displays:complete,rejected_displays:rejected,rejected_credit:0,context_sources:14,context_complete_ranges:27,context_coverage_credit:0,formal_fixed:1793,formal_DD25_snapshot:1795,candidate_fixed:2493,candidate_DD25_snapshot:2493,next_paths:50,next_bytes:nb,whole_repo_complete:false,project_source_execution:false,H_calls:0,science_runs:0,ref_mutations:0,local_exact:false};
}

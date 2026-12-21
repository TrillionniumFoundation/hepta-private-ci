
const H=new Function(load("b34_hash_helper")+";return{pinText,sha256,utf8};")(),ser=x=>JSON.stringify(x,null,2)+"\n";
let CHECKS=0;function need(v,s){CHECKS++;if(!v)throw Error(s);}
const docs=load("b34_docs"),scope=load("b34_scope"),notes=load("b34_notes"),reads=load("b34_reads"),plans=load("b34_range_plan"),rejected=load("b34_rejected"),sources=load("b34_sources"),fetches=load("b34_fetch_ledger");
const tree=load("f30_fixed_tree"),fixed=new Map(tree.entries.filter(x=>x.type==="blob").map(x=>[x.path,x]));
const prior=load("b33_current_coverage"),formal=load("b32_current_coverage"),priorMap=new Map(prior.current_reviewed_files.map(x=>[x.path,x])),formalMap=new Map(formal.current_reviewed_files.map(x=>[x.path,x]));
const transition=JSON.parse(load("b33_doc_DD25_TREE_TRANSITION_PROOF.actual.json")),dd=load("b34_formal_dd25_coverage"),ddMap=new Map(dd.current_reviewed_files.map(x=>[x.path,x]));
need(H.pinText(load("b33_doc_CURRENT_COVERAGE.json")).git_blob==="9eb4399bd333bee89bed5bce17a2c683d5d47aba","B33 prior exact");
need(H.pinText(load("b32_doc_CURRENT_COVERAGE.json")).git_blob==="2d229bac1e3c257eeb8bfacad8af49dc655de837","B32 formal exact");
need(H.pinText(load("b33_doc_predecessor/ROOT_REVIEW.json")).git_blob==="5b465e210bd273ab655d62bc52517bf3f19d6785","formal ROOT receipt");
need(H.pinText(load("b33_doc_predecessor/ROOT_DD25_TRANSFER_REVIEW.json")).git_blob==="e5ffb1514a8fd9971232c5e131388485684988e5","formal DD25 receipt");
need(H.pinText(load("b34_formal_dd25_coverage_text")).git_blob==="bcb3856f703a1425eb432e3d8eff8576b3762d90","formal DD25 coverage");
need(H.pinText(load("b33_doc_DD25_TREE_TRANSITION_PROOF.actual.json")).git_blob==="290d327d44097f7da1f6ca7942a703872cadd311","exact tree transition");
need(tree.complete===true&&fixed.size===12636,"full tree");
need(tree.commit===scope.source_commit&&tree.root_tree===scope.source_tree,"fixed scope");
need(priorMap.size===1643&&formalMap.size===1593&&ddMap.size===1595,"candidate/formal prior counts");
const rootReceipt=JSON.parse(load("b33_doc_predecessor/ROOT_REVIEW.json")),rootDD=JSON.parse(load("b33_doc_predecessor/ROOT_DD25_TRANSFER_REVIEW.json"));
need(rootReceipt.normal===true&&rootReceipt.cumulative_accepted_paths===1593,"ROOT fixed formal");
need(rootDD.normal===true&&rootDD.current_accepted_live_paths===1595,"ROOT live formal");
for(const r of prior.current_reviewed_files){const f=fixed.get(r.path);need(!!f&&r.git_blob===f.sha,"inherited fixed blob");if(r.bytes!==undefined)need(r.bytes===f.size,"inherited fixed size");}
for(const r of formal.current_reviewed_files)need(priorMap.get(r.path)?.git_blob===r.git_blob,"B32 contained exactly");
const scopeMap=new Map(scope.files.map(x=>[x.path,x])),noteMap=new Map(notes.map(x=>[x.path,x])),planMap=new Map(plans.map(x=>[x.planned_id,x])),rowMap=new Map(reads.map(x=>[x.id,x])),fetchMap=new Map(fetches.map(x=>[x.path,x]));
need(scopeMap.size===scope.files.length&&noteMap.size===notes.length&&notes.length===50&&fetchMap.size===50,"50 unique");
need(reads.length===rowMap.size&&plans.length===planMap.size&&plans.length===reads.length&&reads.length===204,"204 planned unique attempts");
need(rejected.length===5&&reads.filter(x=>x.read_credit===1).length===199,"5 zero and 199 complete");
need(reads.every(x=>x.complete_display_pending===false),"no pending displays");
let totalBytes=0,totalLines=0;const counts={};
for(const n of notes){
 const s=scopeMap.get(n.path),f=fixed.get(n.path),x=sources[n.path],v=fetchMap.get(n.path);need(!!s&&!!f&&!!x&&!!v,"source sets");
 const p=H.pinText(x.content),lines=x.content.match(/[^\n]*\n|[^\n]+$/g)||[];
 need(p.git_blob===s.git_blob&&p.git_blob===n.git_blob&&p.git_blob===f.sha&&p.git_blob===v.git_blob,"source blob");
 need(p.bytes===s.bytes&&p.bytes===n.bytes&&p.bytes===f.size&&p.bytes===v.bytes,"source bytes");
 need(p.sha256===n.sha256&&p.sha256===v.sha256,"source sha");
 need(lines.length===n.lines&&v.lines===n.lines,"source lines");
 need(n.semantic_read_complete===true&&n.read_credit===1&&n.normal_full_git_fetch===true&&n.local_exact===true,"original local identity and semantic completeness");
 need(v.read_credit===0&&v.semantic_read_complete===false,"fetch zero semantic");
 need(!priorMap.has(n.path),"new unique source");
 need(n.class===load("b34_classification")[n.path]&&n.hepta===false,"classification");
 const rr=reads.filter(r=>r.path===n.path&&r.read_credit===1).sort((a,b)=>a.start_line-b.start_line);let next=1;
 for(const r of rr){need(r.start_line===next&&r.end_line>=next,"full continuity");next=r.end_line+1;}
 need(next===lines.length+1,"complete EOF");
 need(JSON.stringify(n.read_ids)===JSON.stringify(rr.map(r=>r.id)),"notes exact ranges");
 need(JSON.stringify(n.read_ranges)===JSON.stringify(rr.map(r=>[r.start_line,r.end_line])),"note exact coordinates");
 counts[n.class]=(counts[n.class]||0)+1;totalBytes+=p.bytes;totalLines+=lines.length;
}
need(totalBytes===873201&&totalLines===24146,"totals");
need(counts.implementation_candidate===19&&counts.test_or_test_support_source===31,"classes");
for(const r of reads){
 const p=planMap.get(r.id);need(!!p,"plan row");
 for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(r[k]===p[k],"plan coordinate "+k);
 const x=sources[r.path],lines=x.content.match(/[^\n]*\n|[^\n]+$/g)||[],t=lines.slice(r.start_line-1,r.end_line).join(""),pin=H.pinText(t);
 need(pin.bytes===r.range_bytes&&pin.sha256===r.range_sha256,"display exact bytes");
 if(r.read_credit===1){need(r.display_complete===true&&!r.display_rejected,"positive visible only");need(Boolean(r.tool_chunk_id)||Boolean(r.cached_display_id&&r.display_transport),"explicit transport observation");}
 else need(r.read_credit===0&&r.display_complete===false&&r.display_rejected===true,"rejected zero");
}
let replaced=0;
for(const r of rejected){
 need(rowMap.get(r.id).read_credit===0&&r.display_complete===false&&r.display_rejected===true,"preserve rejection");
 const rs=r.replaced_by.map(id=>rowMap.get(id));need(rs.every(x=>x&&x.read_credit===1),"all replacements visible");let next=r.start_line;
 for(const x of rs){need(x.path===r.path&&x.git_blob===r.git_blob&&x.start_line===next&&planMap.get(x.id).replaces===r.id,"replacement contiguous");next=x.end_line+1;replaced++;}
 need(next===r.end_line+1,"replacement complete old range");
}
need(replaced===7,"seven replacement displays");
const c=load("b34_context_final");for(const x of c.sources){const raw=load("b34_context")[x.path];const p=H.pinText(raw.content);need(p.git_blob===x.git_blob&&p.bytes===x.bytes&&p.sha256===x.sha256,"context bytes");need(x.full_file_coverage_credit===0,"context no full credit");}
for(const r of c.reads){const raw=load("b34_context")[r.path].content,lines=raw.match(/[^\n]*\n|[^\n]+$/g)||[],p=H.pinText(lines.slice(r.start_line-1,r.end_line).join(""));need(p.bytes===r.range_bytes&&p.sha256===r.range_sha256,"context displayed bytes");need(r.display_complete===true&&r.read_credit===1&&r.new_coverage_credit===0,"context visible no full credit");}
const remaining=JSON.parse(JSON.stringify(prior.remaining_repository_class_counts)),hepta=JSON.parse(JSON.stringify(prior.remaining_hepta_class_counts));
for(const [k,n]of Object.entries(counts)){remaining[k]-=n;need(remaining[k]>=0,"remaining nonnegative");}
need(Object.values(remaining).reduce((a,b)=>a+b,0)===12636-1693,"exact residual");
const current=[...prior.current_reviewed_files,...notes.map(n=>({...n,scope:"new_full_semantic_coverage_same_blob_9b849"}))].sort((a,b)=>a.path<b.path?-1:a.path>b.path?1:0);
need(current.length===1693&&new Set(current.map(x=>x.path)).size===1693,"candidate union");
const changed=new Map();for(const level of transition.levels)for(const x of level.changed)if(x.old.type==="blob")changed.set(x.path,x);
need(changed.size===4,"four DD25 changed leaves");
need(transition.old_commit===scope.source_commit&&transition.old_tree===scope.source_tree&&transition.new_commit==="dd25ea192c1be82044066706d38d894f74865ee6"&&transition.new_tree==="7dbed7e359f00a64af682449c248624fe734c2d7","fixed transition");
for(const r of dd.current_reviewed_files){const e=changed.get(r.path)?.new||fixed.get(r.path);need(!!e&&e.sha===r.git_blob,"formal DD25 same tree");}
const pendingPrior=prior.current_reviewed_files.filter(x=>!formalMap.has(x.path));need(pendingPrior.length===50,"only B33 pending predecessor");
for(const n of [...pendingPrior,...notes]){need(!changed.has(n.path)&&!ddMap.has(n.path),"new DD25 path unchanged and unique");}
const ddCurrent=[...dd.current_reviewed_files,...pendingPrior,...notes];need(new Set(ddCurrent.map(x=>x.path)).size===1695,"DD25 candidate exact union");
const future=load("b34_next_scope");need(future.files.length===50&&new Set(future.files.map(x=>x.path)).size===50,"future 50");
const currentSet=new Set(current.map(x=>x.path));for(const r of future.files){const f=fixed.get(r.path);need(!!f&&f.sha===r.git_blob&&f.size===r.bytes,"future fixed");need(!currentSet.has(r.path)&&r.read_credit===0,"future unread");}
need(future.files.reduce((s,r)=>s+r.bytes,0)===future.total_bytes&&future.total_bytes===391075,"future bytes");
const coverage={schema:"hepta-cumulative-full-source-coverage-batch34-v1",source_commit:scope.source_commit,source_tree:scope.source_tree,prior_coverage_git_blob:"9eb4399bd333bee89bed5bce17a2c683d5d47aba",same_blob_inherited_count:1643,formal_prior_coverage_git_blob:"2d229bac1e3c257eeb8bfacad8af49dc655de837",prior_root_review_git_blob:"5b465e210bd273ab655d62bc52517bf3f19d6785",formal_inherited_count:1593,inherited_pending_root_count:50,inherited_pending_batches:["B33"],new_full_read_count:50,new_full_lines:24146,new_full_bytes:873201,new_class_counts:counts,new_hepta_class_counts:{},new_full_read_files:notes,current_reviewed_path_count:1693,current_reviewed_files:current,root_formally_accepted_at_delivery:1593,new_50_root_review_pending:true,remaining_repository_class_counts:remaining,remaining_hepta_class_counts:hepta,hepta_directory_counts:prior.hepta_directory_counts,scope:"Candidate fixed-source semantic union only. B33 predecessor and B34 both await ROOT acceptance. Whole repository incomplete. Fetches, duplicates, truncated displays and context-only ranges add no full-file credit.",repository_code_executed:false,tests_executed:false,ref_updated:false};
const transfer={schema:"hepta-batch34-dd25-explicit-same-blob-transfer-candidate-v1",fixed_commit:scope.source_commit,fixed_tree:scope.source_tree,dd25_commit:transition.new_commit,dd25_tree:transition.new_tree,formal_prior_dd25_coverage_git_blob:"bcb3856f703a1425eb432e3d8eff8576b3762d90",formal_prior_dd25_review_git_blob:"e5ffb1514a8fd9971232c5e131388485684988e5",tree_transition_proof_git_blob:"290d327d44097f7da1f6ca7942a703872cadd311",pending_prior_batch33_transfer_git_blob:"ba89a2cdd486e18ebfffb038f077ca7359dfa4aa",accepted_prior_paths:1595,pending_prior_same_blob_paths:50,candidate_predecessor_paths:1645,new_same_blob_paths:50,candidate_paths:1695,new_paths:notes.map(n=>({path:n.path,git_blob:n.git_blob,bytes:n.bytes})),pending_predecessor_paths:pendingPrior.map(n=>({path:n.path,git_blob:n.git_blob,bytes:n.bytes})),changed_prompt_blobs_inherited_as_new:false,root_acceptance_pending:true,whole_repository_complete:false,project_execution:false};
docs["CURRENT_COVERAGE.json"]=ser(coverage);docs["DD25_SAME_BLOB_TRANSFER.json"]=ser(transfer);
docs["DD25_TREE_TRANSITION_PROOF.actual.json"]=load("b33_doc_DD25_TREE_TRANSITION_PROOF.actual.json");
docs["predecessor/ROOT_REVIEW.json"]=load("b33_doc_predecessor/ROOT_REVIEW.json");
docs["predecessor/ROOT_DD25_TRANSFER_REVIEW.json"]=load("b33_doc_predecessor/ROOT_DD25_TRANSFER_REVIEW.json");
store("b34_current_coverage",coverage);store("b34_dd25_transfer",transfer);store("b34_docs",docs);
const result={schema:"hepta-batch34-functions-metadata-validation-v1",normal:true,checks:CHECKS,source_files:50,source_bytes:873201,source_lines:24146,complete_display_segments:199,rejected_display_segments:5,complete_replacement_segments:7,rejected_credit:0,context_new_credit:0,formal_prior_fixed:1593,formal_prior_dd25:1595,pending_predecessor_fixed:1643,pending_predecessor_dd25:1645,candidate_fixed:1693,candidate_dd25:1695,pending_root_batches:["B33","B34"],next_source_files:50,next_source_bytes:391075,remaining_repository_class_counts:remaining,remaining_hepta_class_counts:hepta,execution_kind:"functions.exec JS pure metadata only: bytes, standard SHA/Git integrity hashes, JSON, ranges, exact sets; no local audited-source execution",audited_source_imported_or_executed:false,tests_or_science_executed:false,H_or_remote_process_called:false,Git_refs_written:false,local_executor_status:"offline; original metadata session49905 not re-issued"};
store("b34_metadata_actual",result);text(result);

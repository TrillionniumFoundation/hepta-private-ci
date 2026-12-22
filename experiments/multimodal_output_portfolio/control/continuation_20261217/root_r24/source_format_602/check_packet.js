function checkR25Fmt602Packet(input,I) {
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error("602 format static: "+m);};
const pin=s=>I.pinText(s),p=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const stable=v=>Array.isArray(v)?v.map(stable):v&&typeof v==="object"?Object.fromEntries(Object.keys(v).sort().map(k=>[k,stable(v[k])])):v;
const eq=(a,b)=>JSON.stringify(stable(a))===JSON.stringify(stable(b));
const s=input.sources,make=new Function(s.packetBuilder+";return freezeR25Fmt602;")(),out=make(s,I),expected=input.expected;
for(const[key,raw]of Object.entries({sourceList:out.source_list.content,contextEvidence:out.context_evidence.content,contextResult:JSON.stringify(out.context_result,null,2)+"\n",nativeInput:out.packet.inputs[0].content,request:out.packet.requests[0].content,binding:JSON.stringify(out.packet.receiver_binding,null,2)+"\n"}))
 need(typeof expected[key]==="string"&&raw===expected[key],"entire exact generated original "+key);
const request=JSON.parse(expected.request),cfg=JSON.parse(request.stdin),list=JSON.parse(expected.sourceList),context=JSON.parse(expected.contextEvidence),donor=JSON.parse(s.templateRequest),oldCfg=JSON.parse(donor.stdin);
need(list.count===37&&list.files.length===37&&new Set(list.files.map(r=>r.path)).size===37,"complete unique 37 publication paths");
need(list.total_bytes===list.files.reduce((n,r)=>n+r.bytes,0)&&cfg.files.length===37,"whole byte and actual subset denominators");
const own=[["check_context.js","contextChecker"],["build_packet.js","packetBuilder"],["check_packet.js","staticChecker"]];
for(const[name,key]of own){const row=list.files.find(r=>r.path.endsWith("/source_format_602/"+name));need(row&&eq(p(row),pin(s[key])),"self-listed real preparation source "+name);}
for(const row of cfg.files)need(eq(pin(row.content),p(row)),"entire inline selected body "+row.path);
for(const key of ["host","executable","cwd","env","cpu_quota_percent","memory_max_bytes","nice","timeout_seconds"])need(eq(request[key],donor[key]),"unchanged actual native profile "+key);
need(eq(cfg.limits,oldCfg.limits)&&eq(cfg.tools,oldCfg.tools)&&eq(cfg.support,oldCfg.support)&&cfg.formatter_uv===oldCfg.formatter_uv,"whole unchanged resources/tools/formatter support");
need(request.args.length===5&&eq(request.args.slice(0,3),["-I","-B","-c"])&&request.args[3]===s.carrier&&request.args[4]===pin(request.stdin).sha256&&request.stdin===expected.nativeInput,"exact source and stdin dispatch");
need(pin(request.stdin).bytes<=1048576&&cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r24-fmt-supplement-r25-602-complete37-part00-v1","fresh one-part bounded native root");
need(!JSON.parse(s.templateRequest).idempotency_key.includes("r25-602-complete37")&&request.idempotency_key.includes("r25-602-complete37-part00-v1"),"new stable key, no old replay");
need(context.publication_parent==="6028413cf808ede85d158aefda62c49f2387b5a3"&&context.current_exact_context_result.whole_shallow_tree_objects===13&&context.current_exact_context_result.first_missing_paths.length===8,"current complete tree context, not legacy absence");
need(context.current_exact_context_result.formerly_absent_now_present.length===2&&context.current_exact_context_result.inherited_formatter_sources.length===4,"positive current membership of former new dirs and reused sources");
need(context.current_exact_context_result.expected_default_selected_paths.length===0&&context.current_exact_context_result.expected_default_excluded_paths.length===37&&eq(out.packet.receiver_binding.selected,[0]),"zero selected targets is explicit, not language-format qualification");
const extra=JSON.parse(s.addendum);
need(out.existing_formatted_exclusions.length===3&&out.existing_formatted_exclusions.every(r=>r.post_format_retest===false&&!cfg.files.some(f=>f.git_blob===r.git_blob)),"three previously tested and identical formatted inputs are excluded");
need(extra.external_compiler_archive.whole_file_count===298&&extra.external_compiler_archive.parts.length===6&&!extra.external_compiler_archive.recollected_or_formatted,"external original source packs retained without whole recollection");
need(list.files.some(r=>r.git_blob==="f5c570977b7983337a21e4e92d4e4068c22e1e46")&&list.files.some(r=>r.git_blob==="4dbad9e6eb57fb7b701f8fd7f4719c60e8652217"),"old rejected and corrected accepting receiver both retained");
const rejects=[],check=new Function(s.contextChecker+";return checkR25SourceFmt602Context;")();
const baseContext={...s,publicationList:expected.sourceList,contents:{...s.contents,...Object.fromEntries(own.map(([,key])=>[pin(s[key]).git_blob,s[key]]))}};
function reject(name,edit){const bad={...baseContext,trees:{...baseContext.trees},contents:{...baseContext.contents}};edit(bad);let message=null;try{check(bad,I);}catch(e){message=String(e);}need(message!==null,"reject "+name);rejects.push({name,message});}
reject("wrong base commit",x=>{const c=JSON.parse(x.commit);c.sha="6b584091a0170eb488fe89754179b6ab44860be1";x.commit=JSON.stringify(c);});
reject("omitted current tree entry",x=>{const t=JSON.parse(x.trees.root_r24);t.tree.pop();x.trees.root_r24=JSON.stringify(t);});
reject("old absence substituted for existing reference directory",x=>{const t=JSON.parse(x.trees.root_r24);t.tree=t.tree.filter(e=>e.path!=="reference_head_rne");x.trees.root_r24=JSON.stringify(t);});
reject("changed complete source bytes",x=>{const row=list.files[0];x.contents[row.git_blob]+=" ";});
reject("missing original ROOT source",x=>{const q=JSON.parse(x.publicationList);q.files.shift();x.publicationList=JSON.stringify(q);});
return{schema:"hepta.r25.source-format-602-static-result.v1",passed:true,checks,context_checks:out.context_result.checks,
 entire_generated_artifacts_equal:true,unchanged_generic:{carrier:pin(s.carrier),builder:pin(s.builder),receiver:pin(s.receiver),checker:pin(s.genericChecker)},
 original_list:pin(s.sourceList),addendum:pin(s.addendum),publication_list:pin(expected.sourceList),context:pin(expected.contextEvidence),context_result:pin(expected.contextResult),
 input:pin(expected.nativeInput),request:pin(expected.request),receiver_binding:pin(expected.binding),
 source_count:37,source_bytes:list.total_bytes,languages:{javascript:30,python:7,rust:0},expected_default_selected:0,
 source_immutable_files_expected:107,originals_and_postimages_required:true,whole_logs_required:true,actual_native_pending:true,
 native_or_scientific_calls:0,H_calls:0,refs_changed:0,source_semantic_coverage_added:0,
 unchanged_resource_limits:cfg.limits,excluded_previously_qualified:out.existing_formatted_exclusions.map(({publication_path,git_blob,bytes})=>({publication_path,git_blob,bytes})),rejected_mutations:rejects};
}

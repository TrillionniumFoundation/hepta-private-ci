
const h=Function(load("r199_helpers"))(), b=load("ndu_hia_flow_source");
const by=new Map(b.members.map(f=>[f.name,f]));const get=n=>{if(!by.has(n))throw Error("missing "+n);return by.get(n).content;};
const results=[];const check=(name,passed)=>{results.push({name,passed:passed===true});};
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
check("unique source member names",by.size===42);
for(const f of b.members)check("complete member "+f.name,h.utf8(f.content).length===f.bytes&&h.sha256(h.utf8(f.content))===f.sha256);
const parent=JSON.parse(get("source_v1/limb/WORD128_CORE_PARENT.json")), core=JSON.parse(get("source_v1/limb/FLOW_ENDPOINT_CORE.json"));
const old=load("ndu_hia_primitive_source_files").find(f=>f.name==="source_v1/limb/WORD128_CORE.json");
check("exact previously retained helper bytes",get("source_v1/limb/WORD128_CORE_PARENT.json")===old.content);
check("two functions preserve helper structure",core.functions.length===2&&equal(core.functions[0],parent.functions[0]));
const authored=Function(get("source_v1/limb/author_flow_endpoint_core.js")+";return authorFlowEndpointCore;")()(parent);
check("structural author reconstructs complete new Core",equal(core,authored));
const f=core.functions[1],ops=f.blocks.flatMap(x=>x.ops),calls=ops.filter(x=>x.op==="call");
check("new wrapper shape",f.name==="ndu_riccati_flow_endpoint_v1"&&f.blocks.length===22&&ops.length===640);
check("six private original helper calls",calls.length===6&&calls.every(o=>o.attrs.function===parent.functions[0].name));
check("explicit private allocation and release",ops.filter(o=>o.op==="buffer.try_new").length===1&&ops.filter(o=>o.op==="owner.drop").length===3&&ops.filter(o=>o.op==="loan.end").length===2);
const blocks=new Map(f.blocks.map(x=>[x.id,x]));check("unique wrapper blocks",blocks.size===f.blocks.length);
const globalNames=new Set();
for(const block of f.blocks){
 const scope=new Map();for(const p of block.params){check("unique SSA "+p.name,!globalNames.has(p.name));globalNames.add(p.name);scope.set(p.name,p.type);}
 for(const o of block.ops){
  check("defined local operands "+block.id+":"+o.op+":"+(o.out[0]?.name||scope.size),o.args.every(a=>scope.has(a)));
  for(const v of o.out){check("unique SSA "+v.name,!globalNames.has(v.name));globalNames.add(v.name);scope.set(v.name,v.type);}
 }
 const edges=block.term.op==="jump"?[block.term]:block.term.op==="branch"?[block.term.then,block.term.else]:[];
 if(block.term.op==="branch")check("Boolean branch "+block.id,scope.get(block.term.cond)==="bool");
 for(const e of edges){const to=blocks.get(e.target);check("typed edge "+block.id+"->"+e.target,!!to&&e.args.length===to.params.length&&e.args.every((a,i)=>scope.get(a)===to.params[i].type));}
 if(block.term.op==="ret")check("status-only return "+block.id,block.term.values.length===1&&scope.get(block.term.values[0])==="u32");
}
const policy=JSON.parse(get("POLICY.json")),freeze=JSON.parse(get("EXECUTION_FREEZE.json")),budget=JSON.parse(get("BUDGET.json")),runtime=JSON.parse(get("RUNTIME_OBSERVED.json"));
const request=JSON.parse(get("MATERIALIZE_REQUEST.json")),payload=JSON.parse(request.stdin);
check("original new namespace",b.new_namespace===policy.root&&policy.root===payload.root&&request.cwd==="/home/qian-qi");
check("materializer exact source",request.args[4]===get("source_v1/outer/materialize_flow_endpoint.py"));
check("bounded full materializer stdin",h.utf8(request.stdin).length===874599&&h.sha256(h.utf8(request.stdin))==="1d0aeaa277538c94a894b86bf485a76be32c130ac3aed52d902a56f2c91fd790");
check("payload contracts exact text",payload.freeze_content===get("EXECUTION_FREEZE.json")&&payload.policy_content===get("POLICY.json")&&payload.runtime_content===get("RUNTIME_OBSERVED.json"));
check("payload contracts exact structures",equal(payload.freeze,freeze)&&equal(payload.policy,policy));
check("whole source and runtime counts",payload.copies.length===82&&payload.new_sources.length===10&&freeze.files.length===92&&runtime.files.length===98&&Object.keys(policy.selectors).length===43);
const fm=new Map(freeze.files.map(x=>[x.path,x]));check("unique frozen names",fm.size===92);
for(const n of payload.new_sources){const ff=fm.get(n.path),mf=by.get("source_v1/"+n.path);check("new source/freeze/payload "+n.path,!!ff&&!!mf&&n.content===mf.content&&n.bytes===ff.bytes&&n.sha256===ff.sha256);}
for(const c of payload.copies){const ff=fm.get(c.to);check("inherited original copy "+c.to,!!ff&&c.to.startsWith("project/")&&c.from.startsWith(payload.parent+"/source_v1/project/")&&c.bytes===ff.bytes&&c.sha256===ff.sha256);}
check("materializer isolated H resources",request.host==="rog"&&request.executable==="/usr/bin/python3.14"&&equal(request.args.slice(0,4),["-I","-S","-B","-c"])&&Object.keys(request.env).length===0&&request.timeout_seconds===60&&request.memory_max_bytes===268435456&&request.nice===10&&request.cpu_quota_percent===100&&request.idempotency_key===policy.keys.materialize);
for(const phase of ["emit","native"]){
 const t=JSON.parse(get(phase.toUpperCase()+"_REQUEST.template.json")),r=t.request;
 check("conditional fixed request "+phase,t.dispatchable===false&&r.stdin===null&&t.preceding_phase===(phase==="emit"?"materialize":"emit")&&r.host==="rog"&&r.executable===request.executable&&r.cwd===policy.root&&Object.keys(r.env).length===0&&r.nice===10&&r.cpu_quota_percent===100&&r.memory_max_bytes===536870912&&r.timeout_seconds===(phase==="emit"?180:60)&&r.idempotency_key===policy.keys[phase]);
 check("stage exact program and pins "+phase,equal(r.args.slice(0,5),["-I","-S","-B",policy.root+"/source_v1/outer/flow_endpoint_stage.py",phase])&&r.args[5]==="16191"&&r.args[6]===by.get("EXECUTION_FREEZE.json").sha256&&r.args[7]==="4318"&&r.args[8]===by.get("POLICY.json").sha256&&r.args[9]==="61516"&&r.args[10]===by.get("RUNTIME_OBSERVED.json").sha256);
}
check("unchanged fixed work and H caps",equal(policy.work_seconds,{materialize:50,emit:150,native:50})&&equal(policy.H_seconds,{materialize:60,emit:180,native:60}));
check("finite numeric scope and original failure retained",budget.numeric.entry_calls===207&&budget.numeric.valid_point_calls===194&&budget.numeric.domain_abi_rejections===13&&budget.numeric.paired_intervals===27&&budget.numeric.old_556_reruns===0&&policy.helper_actual_lineage.complete_metadata_fidelity===false);
check("complete budget fits declared limits",budget.materialization.fd_read_including_max_receipt_upper<=budget.materialization.read_cap&&budget.materialization.write_including_max_receipt_upper<=budget.materialization.write_cap&&budget.materialization.files_including_receipt<=budget.materialization.max_files);
const caller=Function(get("source_v1/caller/lossless_stage_acceptance.js")+";return {fixedLosslessRegressionChecks,losslessToolJson};")();
const metadata=caller.fixedLosslessRegressionChecks();for(const x of metadata.checks)check("independent metadata regression "+x.name,x.passed);
let rejected=false;try{caller.losslessToolJson({content:[{type:"text",text:'{"job":{"request_fingerprint":1.5357734220822767e19}}'}]});}catch{rejected=true;}check("unsafe exponential integer token rejected",rejected);
const fail=results.filter(x=>!x.passed);
return {schema:"hepta.hia.flow-endpoint.root-source-review.v1",source:load("ndu_hia_flow_source_pin"),checks:results.length,passed:fail.length===0,failed:fail,results,structural_author_calls:1,metadata_regression_checks:metadata.checks.length+1,original_HIA_verifier_calls:0,emissions:0,native_target_calls:0,numeric_reference_entries:0,manual_review:["All ten new source bodies reviewed, including the exact Core author and unchanged helper binding.","Four complete multiplications, one addition and one floor division preserve N/D/r widths; signed outward endpoints include magnitude 2^34.","Length and input-domain gates precede private allocation; ordinary failure releases private storage without public output stores.","Actual native test uses independent Python integer divmod, full byte journals and original emitted ELF.","Predecessor raw server JSON is rechecked in Python before subsequent stages, preserving exact u64 fingerprints.","Qualification remains finite-case and profile-specific; no exponential, law calibration, graph rollout or whole backend refinement claim."]};

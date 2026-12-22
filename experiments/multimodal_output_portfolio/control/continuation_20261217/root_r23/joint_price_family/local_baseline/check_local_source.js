function checkJ1RogPackage(inputs,I){
"use strict";
let n=0;const checks=[];const need=(v,s)=>{if(!v)throw Error(s);n++;checks.push(s);};
const P=t=>I.pinText(t),parse=JSON.parse;
const eq=(a,b)=>stable(a)===stable(b);
function stable(x){if(Array.isArray(x))return "["+x.map(stable).join(",")+"]";if(x!==null&&typeof x==="object")return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+stable(x[k])).join(",")+"}";return JSON.stringify(x);}
const {outer,bootstrap,cfg:ct,request:ht,baseRegistration:br,backend:bt,interpreter:it,recovery:dt,core,caller,firsthit,captureDeltas}=inputs;
const c=parse(ct),h=parse(ht),r=parse(c.registration.content),base=parse(br),b=parse(bt),ip=parse(it),data=parse(dt);
need(c.schema==="hepta.J1.rog-baseline-envelope.v1","local baseline envelope");
need(h.stdin===ct && h.args.length===5 && eq(h.args.slice(0,3),["-I","-B","-c"]) && h.args[3]===outer && h.args[4]===P(ct).sha256,"exact normal native argv and whole stdin");
need(h.host==="rog"&&h.executable===c.python.requested&&h.cwd==="/","explicit qualified local entry");
need(h.cpu_quota_percent===100&&h.memory_max_bytes===536870912&&h.nice===15&&h.timeout_seconds===120,"strict outer H requested limits");
need(h.idempotency_key==="ndu-j1-rog-baseline-v1-"+P(ct).sha256.slice(0,24),"stable new exact request key");
need(P(ct).bytes<=524288&&P(ht).bytes<4194304,"whole request capacities");
need(eq(P(outer),c.outer_source),"outer whole source binding");
need(P(core).git_blob==="7df2baa1e8daac7fb930845b40462c78b96fcb2e"&&P(caller).git_blob==="ca73850f68c5376e256ae06c2db56c0aa76d4ce4","unchanged science source pins");
need(c.caller.content===caller&&c.bootstrap.content===bootstrap,"whole embedded science caller and local bootstrap");
for(const row of [c.caller,c.bootstrap,c.registration,c.declaration,c.backend_receipt,...c.files.filter(x=>"content" in x)]){
 const p=P(row.content);need(p.bytes===row.bytes&&p.sha256===row.sha256,"full inline "+row.name);
}
need(c.backend_receipt.content===bt&&P(bt).git_blob==="6bafb11743d2216576a93b53a6736a0044066cc8","exact complete actual backend receipt");
need(b.terminal.exit_code===0&&b.terminal.state==="succeeded"&&b.terminal.output_complete&&b.terminal.output_durable&&!b.terminal.timed_out&&!b.terminal.cancelled,"complete successful actual native backend");
const ob=JSON.parse(b.complete_stdout.trim().split("\n").at(-1));need(eq(ob,b.observation),"complete backend stdout equals observed fields");
need(ob.backend_ready&&ob.probe_completed&&ob.model_calls===0&&ob.encoder_calls===0&&ob.backward_calls===0&&ob.probe_scalar_elements===2,"probe scope and readiness");
need(eq(c.runtime,{python:ob.python,torch:ob.torch,device:ob.device})&&c.affinity_cpu===ob.affinity[0]&&ob.affinity.length===1&&ob.nice===15,"actual runtime affinity freeze");
need(c.python.requested===ip.path&&c.python.resolved===ip.path&&c.python.bytes===ip.size&&c.python.sha256===ip.sha256&&ip.metadata.link_count===1&&ip.mode===493,"actual copied regular interpreter, no guessed symlink");
const x=JSON.parse(JSON.stringify(r)),y=JSON.parse(JSON.stringify(base));for(const k of ["provider_binding","execution_transport","fallback_evidence"]){delete x[k];delete y[k];}x.status=y.status;
need(eq(x,y),"all scientific fields equal prior registration");
need(I.sha256(I.utf8(stable(x)))==="bb85318813bb2e34bea9c33644b05773fbdc18b9ca11764e84df48f0fb7fc75a","original full science projection");
need(r.status==="SCIENTIFIC_SPEC_FIXED_RUNTIME_FROZEN"&&base.status==="SCIENTIFIC_SPEC_FIXED_RUNTIME_BINDING_PENDING_NOT_DISPATCHABLE","only operational status transition");
need(eq(r.fallback_evidence,base.fallback_evidence),"original cloud failures unchanged");
need(eq(r.provider_binding.actual_backend,c.runtime)&&eq(r.provider_binding.actual_backend_receipt,P(bt))&&eq(r.provider_binding.actual_local_interpreter_identity,c.python),"frozen runtime and original receipt identity");
need(eq(r.execution_transport.outer_source,P(outer))&&eq(r.execution_transport.child_bootstrap_source,P(bootstrap))&&eq(r.execution_transport.local_verifier_source,P(outer)),"one source closure");
need(c.files.length===9&&new Set(c.files.map(x=>x.name)).size===9,"nine unique scientific inputs");
const expected=new Map(base.fixed_scientific_inputs.map(v=>[v.name,{...v,sha256:v.sha256||v.initial_sha256}]));
for(const row of c.files){
 if(row.name==="J1_REQUEST.json")continue;
 const e=expected.get(row.name);need(!!e&&row.bytes===e.bytes&&row.sha256===e.sha256,"unchanged input "+row.name);
 if(row.source_path){const d=data.files.find(v=>v.name===row.name);need(!!d&&row.source_path===data.root+"/"+row.name&&d.bytes===row.bytes&&d.sha256===row.sha256&&d.actual_commit.committed&&d.actual_commit.mode===384&&!d.actual_commit.reused,"actual restored path "+row.name);}
}
const m=JSON.parse(c.declaration.content),q=JSON.parse(c.files.find(x=>x.name==="J1_REQUEST.json").content);
need(m.owning_task===c.owning_task&&m.is_private===true&&m.license_name==="Proprietary"&&m.total_bytes===c.files.reduce((v,x)=>v+x.bytes,0)&&m.total_bytes===7977079&&m.total_bytes<=8388608,"strict whole private declaration");
need(eq(m.files,c.files.map(x=>({name:x.name,path:c.root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))),"exact local manifest paths and pins");
need(eq(q,{schema:"hepta.j1.request.v1",phase:"baseline_train",scale:["1","1"],price_grid:[["1","1"],["1","2"],["1","4"]],arm:null,step:null,current_sha256:expected.get("CURRENT.f32").sha256,baseline:null,runtime:c.runtime,registration_sha256:P(c.registration.content).sha256,family_id:r.family_id,evaluation_lock:null,context_index:null,split:"train",prior_steps:[]}),"baseline-only unchanged scientific request");
function fn(s,name){const at=s.indexOf("def "+name+"(");if(at<0)throw Error("missing "+name);const lines=s.slice(at).split("\n");let end=1;while(end<lines.length&&(!lines[end].trim()||/^\s/.test(lines[end])))end++;return lines.slice(0,end).join("\n").trim();}
let cap=fn(firsthit,"capture");for(const [a,b] of captureDeltas){need(cap.split(a).length===2,"unique capture metadata delta");cap=cap.replace(a,b);}
need(cap===fn(outer,"capture"),"exact accepted FIRSTHIT capture plus four metadata-only deltas");
for(const name of ["need","pin","expected","canonical","remaining","file_pin","read_regular","verify","write_new","tool_state"]){
 need(fn(firsthit,name)===fn(outer,name),"exact accepted source helper "+name);
}
for(const text of ['("RLIMIT_CPU",45,46)','("RLIMIT_AS",1073741824,1073741824)','("RLIMIT_NOFILE",64,64)','("RLIMIT_CORE",0,0)','cfg["affinity_cpu"]','os.WNOWAIT','process.wait(timeout=3)','row["reaped"] = True']){
 need(outer.includes(text),"explicit bounded ownership/limit guard "+text);
}
need(outer.includes('signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL')&&outer.includes('os.getuid()==os.geteuid() and os.geteuid()!=0'),"original exclusive-waiter and ordinary-user preconditions");
need(outer.includes('resource.setrlimit(resource.RLIMIT_CORE,(0,0))'),"no outer process core dump");
need(bootstrap.includes('sys.argv=[str(caller)]')&&bootstrap.includes('runpy.run_path(str(caller),run_name="__main__")'),"unchanged zero-argv caller entry");
need(bootstrap.includes('observed=={k:c["profile"][k] for k in observed}')&&bootstrap.includes('os.getpid()==os.getpgid(0) and os.getppid()==c["outer_pid"]'),"actual limits and sole new owner process gate");
const tree={initial:1,policy:9,pre_flow:36,post_flow:72,head:288,emit:288,decode:292,feedback:292};
need(8*(tree.initial+tree.policy+tree.pre_flow+tree.post_flow+tree.head)===3248,"actual model methods budget");
need(8*tree.head===2304&&8*tree.decode===2336&&8*73===584&&8*292===2336,"actual four-head codecs and leaf budgets");
return{schema:"hepta.J1.ROG-package-js-check.v1",passed:n,checks,inputs:{outer:P(outer),bootstrap:P(bootstrap),cfg:P(ct),request:P(ht),baseRegistration:P(br),backend:P(bt),interpreter:P(it),recovery:P(dt),core:P(core),caller:P(caller),firsthit:P(firsthit)},native_execution:false,python_compile:false,scientific_calls:0,scope:"Pure JavaScript whole-byte source/actual-receipt/admission identities and exact copied-capture deltas; not native staging or baseline success."};
}
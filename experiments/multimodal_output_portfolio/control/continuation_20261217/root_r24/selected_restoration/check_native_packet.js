function checkJ2NativePacket(input,I){
 const checks=[];const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const need=(v,label)=>{if(!v)throw Error(label);checks.push(label)};
 const pin=t=>{const p=I.pinText(t);return{bytes:p.bytes,sha256:p.sha256,git_blob:p.git_blob}};
 const c=JSON.parse(input.cfg),r=JSON.parse(input.request),t=JSON.parse(input.template),g=JSON.parse(input.registration);
 const route=c.route,n=g.route_order.indexOf(route);
 need(n>=0&&n<4,"one preregistered fixed route");
 need(c.schema==="hepta.J2.rog-forward-envelope.v1","independent J2 envelope");
 need(c.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-j2-restoration-snapshot-v1-"+String(n).padStart(2,"0"),"one fresh route root");
 need(c.owning_task==="ndu-j2-"+route.replace(/_/g,"-")+"-v1","one route owner");
 need(eq(c.outer_source,pin(input.outer)),"entire actual outer source bound");
 need(eq(r.args,["-I","-B","-c",input.outer,pin(input.cfg).sha256]),"actual isolated exact source and whole stdin pin");
 need(r.stdin===input.cfg&&r.executable===c.python.requested&&r.cwd==="/"&&r.host==="rog","exact native invocation");
 need(r.idempotency_key==="ndu-j2-rog-forward-v1-"+pin(input.cfg).sha256.slice(0,24),"unique deterministic native request key");
 const limits={host:"rog",cpu_quota_percent:100,memory_max_bytes:536870912,nice:15,timeout_seconds:120};
 need(eq(c.outer_requested,limits),"unchanged stricter H resource envelope");
 need(["cpu_quota_percent","memory_max_bytes","nice","timeout_seconds"].every(k=>r[k]===limits[k]),"actual native limits match source envelope");
 const env={PYTHONDONTWRITEBYTECODE:"1",CUDA_VISIBLE_DEVICES:"",OMP_NUM_THREADS:"1",MKL_NUM_THREADS:"1",OPENBLAS_NUM_THREADS:"1",NUMEXPR_NUM_THREADS:"1",VECLIB_MAXIMUM_THREADS:"1",BLIS_NUM_THREADS:"1"};
 need(eq(r.env,env),"same actual six single-thread controls and disabled GPU");
 need(eq(c.python,t.python)&&eq(c.runtime,t.runtime)&&eq(c.runtime,g.runtime)&&c.affinity_cpu===0,"same qualified actual local backend");
 need(c.bootstrap.content===input.bootstrap&&c.caller.content===input.caller&&c.registration.content===input.registration&&c.backend_receipt.content===input.backend,"whole four admission bodies");
 for(const key of ["bootstrap","caller","registration","backend_receipt","declaration"]){
  const row=c[key],p=pin(row.content);need(row.bytes===p.bytes&&row.sha256===p.sha256,key+" full bytes and digest");
 }
 need(eq(g.sources.caller,pin(input.caller))&&eq(g.sources.selected_core,pin(input.core)),"same frozen scientific sources");
 need(pin(input.baselineOuter).git_blob==="325747ee4d317d7b2fd40ad59a2bbff11bb65027","actually executed accepted baseline helper library");
 need(pin(input.bootstrap).git_blob==="da0e2908d7eb169a90022e96bd016ae8df29fb3a","unchanged accepted bounded child bootstrap");
 need(input.outer.includes('_BASE_PATH=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-j1-rog-baseline-v1/source/ROG_OUTER.py")')&&input.outer.includes(pin(input.baselineOuter).sha256),"whole actual existing baseline transport admitted");
 need(input.outer.includes('exec(compile(_BASE_RAW,str(_BASE_PATH),"exec"),globals())')&&input.outer.includes('_BASE_PREPARE=prepare'),"reuse admitted library with non-main entry");
 for(const name of ["capture","private_file","output_row","postimages","resource_receipt","own_host_limits","tool_state"]){
  need(!new RegExp("^def "+name+"\\(","m").test(input.outer)&&new RegExp("^def "+name+"\\(","m").test(input.baselineOuter),"unchanged inherited "+name+" implementation");
 }
 need(c.files.length===14&&new Set(c.files.map(x=>x.name)).size===14,"exact fourteen scientific private files");
 need(eq(c.files,[...t.common_inputs,t.route_requests[route]]),"whole route template without unregistered extra data");
 let total=0;
 for(const row of c.files){
  total+=row.bytes;
  need(row.bytes>0&&row.bytes<=4194304,"bounded file "+row.name);
  if("content" in row){const p=pin(row.content);need(row.bytes===p.bytes&&row.sha256===p.sha256,"whole inline "+row.name)}
 }
 need(total===t.full_input_bytes_by_route[route]&&total<=8388608&&pin(input.cfg).bytes<=524288,"actual aggregate private and envelope limits");
 const manifest=JSON.parse(c.declaration.content),expected={schema:"hepta-private-input-manifest-v1",owning_task:c.owning_task,is_private:true,license_name:"Proprietary",total_bytes:total,files:c.files.map(x=>({name:x.name,path:c.root+"/inputs/"+x.name,bytes:x.bytes,sha256:x.sha256}))};
 need(eq(manifest,expected),"whole exact owner/path/byte private manifest");
 const science=JSON.parse(c.files.find(x=>x.name==="J2_REQUEST.json").content);
 need(science.registration_sha256===pin(input.registration).sha256&&science.route===route&&science.current_sha256===g.current_sha256,"exact route to frozen registration and common theta7");
 need(c.run_nonce===I.sha256(I.utf8(pin(input.outer).sha256+pin(input.registration).sha256+pin(c.declaration.content).sha256)).slice(0,32),"deterministic complete envelope nonce");
 const j1=c.files.find(x=>x.name==="J1_LOADER.py");
 need(j1.sha256===g.sources.original_loader.sha256&&j1.bytes===g.sources.original_loader.bytes,"original scientific loader unchanged");
 for(const [name,p] of Object.entries(g.sources.original_science)){
  const q=c.files.find(x=>x.name===name);need(q&&q.bytes===p.bytes&&q.sha256===p.sha256,"original science remains unchanged "+name);
 }
 need(c.files.find(x=>x.name==="CURRENT.f32").sha256===g.current_sha256&&c.files.find(x=>x.name==="THETA0.f32").sha256===g.origin_sha256,"original exact shared-weight ball inputs");
 need(c.files.find(x=>x.name==="J1_BASELINE.json.gz").sha256===g.reference.bundle.sha256&&c.files.find(x=>x.name==="J1_BASELINE_RECEIPT.json").sha256===g.reference.root_reception.sha256,"whole actual old all-four reference and receipt");
 need(g.scientific_budget.new_encoder_calls===0&&g.scientific_budget.new_gradients===0&&g.scientific_budget.new_optimization_proposals===0,"forward-only study, not a training claim");
 need(input.outer.includes('capture("J2_CHILD",argv,ROOT/"work",60,environment)')&&input.outer.includes('need(remaining()>=63,'),"one unchanged wall-capped capture with reap reserve");
 need(input.outer.includes('if commands and commands[0].get("pid") is not None and commands[0].get("reaped") is not True:'),"no unstable spool represented as whole readback");
 need(input.outer.includes('"full_media_cold_verification_pending"')&&input.outer.includes("this outer is not an independent NDU implementation."),"explicit cold and exact-replay scope");
 need(input.outer.includes('logical_eligible=inner["logical_eligible"]')&&input.outer.includes('science_completed=True,transport_complete=True'),"complete forward versus scientific eligibility separated");
 const attempts=g.scientific_budget.complete_model_methods_per_route;
 need(eq(attempts,{identity:944,selected_overwrite:1520,selected_residual_quarter:1520,numeric_identity_text_head:1088})&&Object.values(attempts).reduce((s,x)=>s+x,0)===5072,"all finite route model-method budgets");
 return{schema:"hepta.j2.native-packet-source-check.v1",route,checks:checks.length,check_names:checks,input_count:14,input_bytes:total,model_methods:g.scientific_budget.complete_model_methods_per_route[route],inputs:Object.fromEntries(Object.entries(input).map(([k,v])=>[k,pin(v)])),native_executions:0,python_compile_or_execution:0,model_calls:0,scope:"Pure JavaScript full-byte/pin/manifest/source binding; not native execution, parser validation or scientific success."};
}


function utf8(s){
 const a=[];for(const c of s){let v=c.codePointAt(0);if(v>=0xd800&&v<=0xdfff)v=0xfffd;
 if(v<0x80)a.push(v);else if(v<0x800)a.push(0xc0|(v>>6),0x80|(v&63));else if(v<0x10000)a.push(0xe0|(v>>12),0x80|((v>>6)&63),0x80|(v&63));else a.push(0xf0|(v>>18),0x80|((v>>12)&63),0x80|((v>>6)&63),0x80|(v&63));}
 return new Uint8Array(a);
}
function padded(a){const n=a.length,m=Math.ceil((n+9)/64)*64,b=new Uint8Array(m);b.set(a);b[n]=128;const hi=Math.floor(n/536870912),lo=(n*8)>>>0;for(let i=0;i<4;i++){b[m-8+i]=(hi>>>(24-8*i))&255;b[m-4+i]=(lo>>>(24-8*i))&255;}return b;}
function hexWords(a){return Array.from(a,v=>(v>>>0).toString(16).padStart(8,"0")).join("");}
function sha256(a){
 const b=padded(a),K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),r=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<64;i++){const u=w[i-15],v=w[i-2];w[i]=(w[i-16]+(r(u,7)^r(u,18)^(u>>>3))+w[i-7]+(r(v,17)^r(v,19)^(v>>>10)))>>>0;}
  let [a,c,d,e,f,g,h,j]=H;
  for(let i=0;i<64;i++){const t1=(j+(r(f,6)^r(f,11)^r(f,25))+((f&g)^((~f)&h))+K[i]+w[i])>>>0,t2=((r(a,2)^r(a,13)^r(a,22))+((a&c)^(a&d)^(c&d)))>>>0;j=h;h=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;}
  const v=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function sha1(a){
 const b=padded(a),H=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80),rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
  let [a,c,d,e,f]=H;
  for(let i=0;i<80;i++){let fn,k;if(i<20){fn=(c&d)|((~c)&e);k=0x5a827999;}else if(i<40){fn=c^d^e;k=0x6ed9eba1;}else if(i<60){fn=(c&d)|(c&e)|(d&e);k=0x8f1bbcdc;}else{fn=c^d^e;k=0xca62c1d6;}const t=(rol(a,5)+fn+f+k+w[i])>>>0;f=e;e=d;d=rol(c,30);c=a;a=t;}
  const v=[a,c,d,e,f];for(let i=0;i<5;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function pinText(s){const b=utf8(s),pre=utf8("blob "+b.length+"\0"),obj=new Uint8Array(pre.length+b.length);obj.set(pre);obj.set(b,pre.length);return{bytes:b.length,sha256:sha256(b),git_blob:sha1(obj)};}
/* Pure metadata binder. Returned hashes are computed identities, not native or Git receipts. */
function bindJointBiasCold(templateText,coldRunnerText,bootstrapText,warmInputText,warmResultText,warmManifestText,terminal,warmRuntimeText) {
  const need=(ok,why)=>{if(!ok)throw Error(why);};
  const parse=(s,label)=>{need(typeof s==="string"&&utf8(s).length<=8388608,label+" whole text cap");const x=JSON.parse(s);
    const visit=(v,d)=>{need(d<=128,"bounded JSON depth");if(typeof v==="number")need(Number.isFinite(v),"finite JSON number");else if(v&&typeof v==="object")for(const y of Object.values(v))visit(y,d+1);};visit(x,0);return x;};
  const checkText=(s,bytes,digest,label)=>{const p=pinText(s);need(p.bytes===bytes&&p.sha256===digest,label+" exact text identity");return p;};
  checkText(templateText,22239,"d61bf664ec7684f59474a2c6f540596117f10fec2ebe502d5acb1819a264f3dd","frozen null template");
  checkText(coldRunnerText,27620,"18f480661f125990aaba2d3e09e9ca206c362ef18e5a8036eadf74fe4246b340","frozen cold runner");
  checkText(bootstrapText,7725,"6a54b13e2de56963c1c2bcac43a8bd7def6ff09bb2308b5e049087e8168d6401","frozen cold bootstrap");
  const cfg=parse(templateText,"template");need(cfg.warm_run===null,"only original unbound template");
  const wi=checkText(warmInputText,cfg.warm_original_input.bytes,cfg.warm_original_input.sha256,"actual original warm INPUT");
  const input=parse(warmInputText,"warm INPUT"),out=parse(warmResultText,"warm RESULT"),man=parse(warmManifestText,"warm MANIFEST");
  need(input.schema==="video-bias-joint-event-execution.v1"&&input.phase==="warm"&&
       input.task_root==="/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-v1","fixed original warm");
  need(out.schema==="video-bias-joint-event-execution.v1.result"&&out.status==="complete"&&
       out.exit_code===0&&out.error===null&&out.input_sha256===wi.sha256&&man.functional_complete===true&&
       man.original_exit_code===0,"actual completed original publication");
  const result=out.result;
  need(result&&result.warm_scientific_accepted===true&&result.status==="warm_accepted_pending_cold"&&
       result.automatic_adoption===false&&result.cold_pass_claimed===false&&
       result.heldout_contexts===0&&result.new_VJP===0&&result.new_LP===0&&result.raw_encoder_forwards===0&&
       Number.isInteger(result.selected_rows)&&result.selected_rows>=16&&result.selected_rows<=1024,"actual warm scientifically accepted");
  const a=result.actual,s=a.summary;
  need(s.scientific_eligible&&s.all_original_96_pass&&s.counts_membership_eligible&&s.domain_and_complete&&
       s.exact_text_and_actions&&s.all_laws_profiles_available&&s.actual_original_quality_rows.length===96&&
       s.actual_original_quality_rows.every(x=>x.available&&x.passed),"actual all96/domain/law warm gates");
  need(result.probe_guard.passed&&result.full_tree_guard.passed&&result.full_tree_guard.all584_leaf_Q32_checked&&
       result.full_tree_guard.strict_positive_probability_Q32_leaves.length>0&&
       result.comparison.mean.nondecreasing_proved&&result.comparison.implicit_cubic_q8over9.strictly_positive&&
       result.comparison.resource.exactly_unchanged,"actual complete early/Q32/objective guards");
  const nd=result.comparison.implicit_cubic_q8over9.difference_interval[0];
  need(BigInt(nd[0])>0n&&BigInt(nd[1])>0n,"exact positive actual NDU lower");
  need(terminal&&terminal.original_execution_verified_by_ROOT===true&&terminal.status==="succeeded"&&
       terminal.exit_code===0&&terminal.output_complete===true&&terminal.output_durable===true&&
       terminal.log_truncated===false&&terminal.cancelled===false&&terminal.timed_out===false&&
       terminal.source_input_sha256===wi.sha256&&
       /^[0-9a-f]+-[0-9a-f]+-[0-9a-f]+$/.test(terminal.job_id)&&
       /^[0-9a-f]{64}$/.test(terminal.request_digest)&&/^[0-9a-f]{32}$/.test(terminal.contract_nonce)&&
       terminal.idempotency_key==="ndu-head-bias-joint-warm-v1-"+wi.sha256.slice(0,12)&&
       (terminal.whole_cgroup_CPU_seconds===null||(Number.isFinite(terminal.whole_cgroup_CPU_seconds)&&terminal.whole_cgroup_CPU_seconds>=0&&terminal.whole_cgroup_CPU_seconds<=930))&&
       (terminal.wall_seconds===null||(Number.isFinite(terminal.wall_seconds)&&terminal.wall_seconds>=0&&terminal.wall_seconds<=1260)),
       "ROOT must supply actual original durable H terminal; unexposed final costs stay null");
  if(terminal.whole_cgroup_CPU_seconds===null||terminal.wall_seconds===null)
    need(typeof terminal.final_resource_unavailable_reason==="string"&&terminal.final_resource_unavailable_reason.trim(),
         "explicit reason for unexposed final resource fields");
  const root=input.task_root+"/actual_one",rp=pinText(warmResultText),mp=pinText(warmManifestText);
  need(man.result.bytes===rp.bytes&&man.result.sha256===rp.sha256&&man.result.name==="RESULT.json","whole actual manifest/result");
  const files=new Map();
  for(const x of man.files){need(typeof x.name==="string"&&!x.name.startsWith("/")&&!x.name.split("/").some(p=>["",".",".."].includes(p))&&
      Number.isSafeInteger(x.bytes)&&x.bytes>=0&&/^[0-9a-f]{64}$/.test(x.sha256)&&!files.has(x.name),"unique safe complete manifest pin");files.set(x.name,x);}
  const bind=p=>{need(p&&files.has(p.name),"artifact actually in manifest");const q=files.get(p.name);
    need(q.bytes===p.bytes&&q.sha256===p.sha256,"actual artifact identity");return {name:p.name,path:root+"/"+p.name,bytes:p.bytes,sha256:p.sha256};};
  const artifacts={
    checkpoint:bind(s.candidate.checkpoint),layout:bind(s.candidate.layout),edit:bind(s.candidate.edit_file),
    event_selection:bind(result.event_selection),event_menu:Array.from({length:6},(_,i)=>bind(files.get("event_menu/"+String(i).padStart(2,"0")+".json"))),
    assessment:bind(s.assessment),structure:bind(s.structure),endpoint:bind(a.endpoint),
    probe_guard:bind(files.get("ACTUAL_VIDEO_PROBE_GUARD.json")),tree_guard:bind(files.get("FULL_ACTUAL_TREE_GUARD.json")),
    operation_counts:bind(files.get("ACTUAL_OPERATION_COUNTS.json")),runtime:bind(out.runtime),archives:s.archives.map(bind)};
  need(artifacts.archives.length===8&&s.candidate.checkpoint.sha256===result.frozen_single_endpoint.checkpoint.sha256,
       "one original frozen endpoint and complete8 actual ZIPs");
  need(result.probe_guard.selected_rows===result.selected_rows&&result.probe_guard.all128_terminal_rows_present&&
       result.probe_guard.all_unselected_coordinates_exact&&result.probe_guard.all_selected_coordinate_errors_nonincrease&&
       result.larger_gain_goal.available===true&&result.larger_gain_goal.multiplier===16&&
       result.larger_gain_goal.separate_from_original96_scientific_feasibility===true,
       "actual joint coordinate guards; larger-gain goal separate from eligibility");
  const observed=parse(warmRuntimeText,"actual complete warm RUNTIME"),observedPin=pinText(warmRuntimeText);
  need(observedPin.bytes===artifacts.runtime.bytes&&observedPin.sha256===artifacts.runtime.sha256&&
       observed.schema==="joint-video-bias-runtime.v1"&&
       observed.observation_time==="before final RESULT/MANIFEST; ROOT must check original terminal H telemetry"&&
       observed.whole_cgroup_CPU_seconds>=0&&observed.whole_cgroup_CPU_seconds<=930&&
       observed.wall_seconds_since_entry>=0&&observed.wall_seconds_since_entry<=1260,
       "exact separately marked prepublication RUNTIME, never final cost substitution");
  cfg.warm_run={schema:"joint-bias-event-actual-warm-binding.v1",terminal:JSON.parse(JSON.stringify(terminal)),
    prepublication_runtime_observation:{source_sha256:observedPin.sha256,not_final_resource_cost:true,
      whole_cgroup_CPU_seconds:observed.whole_cgroup_CPU_seconds,wall_seconds_since_entry:observed.wall_seconds_since_entry},
    input:cfg.warm_original_input,result:{path:root+"/RESULT.json",bytes:rp.bytes,sha256:rp.sha256},
    manifest:{path:root+"/MANIFEST.json",bytes:mp.bytes,sha256:mp.sha256},artifacts};

  const inputText=JSON.stringify(cfg,null,2)+"\n",ip=pinText(inputText);
  const body={schema:"joint-bias-event-bundle.v1",task_root:cfg.task_root,files:[
    {name:"INPUT.json",bytes:ip.bytes,sha256:ip.sha256,content:inputText},
    {name:"source/run_joint_bias_cold.py",bytes:pinText(coldRunnerText).bytes,sha256:pinText(coldRunnerText).sha256,content:coldRunnerText}]};
  const bundleText=JSON.stringify(body)+"\n",bp=pinText(bundleText);
  need(bp.bytes<=524288&&ip.bytes<=262144,"bounded complete direct carrier");
  const nonce=sha256(utf8("N7-cold-original-"+ip.sha256)).slice(0,32);
  const request={host:"desktop",executable:"/usr/bin/python3",
    args:["-I","-B","-c",bootstrapText,String(bp.bytes),bp.sha256,nonce],
    cwd:"/home/qian-qi/HeptaRuntimeTasks",env:{LANG:"C.UTF-8",LC_ALL:"C.UTF-8",XDG_RUNTIME_DIR:"/run/user/1000"},
    cpu_quota_percent:100,memory_max_bytes:2147483648,nice:15,timeout_seconds:470,
    idempotency_key:"ndu-head-bias-joint-cold-v1-"+ip.sha256.slice(0,12),stdin:bundleText};
  const contract={schema:"joint-bias-bound-cold-process.v1",prepared_only:true,ROOT_unique_launcher:true,
    bound_from_actual_accepted_warm:true,source_warm_job:terminal.job_id,source_warm_result_sha256:rp.sha256,
    task_root:cfg.task_root,input:{bytes:ip.bytes,sha256:ip.sha256},
    runner:cfg.event_sources["run_joint_bias_cold.py"],
    bootstrap:{bytes:pinText(bootstrapText).bytes,sha256:pinText(bootstrapText).sha256},
    bundle:{bytes:bp.bytes,sha256:bp.sha256},contract_nonce:nonce,resources:cfg.budget,menu:cfg.cold_plan,
    whole_scientific_byte_comparisons:16,new_LP:0,new_VJP:0,new_event_selection:0,
    automatic_adoption:false,heldout_used:false,global_optimum_claimed:false,
    native_terminal_requirements:{original_identity:true,exit_code:0,output_complete:true,output_durable:true,
      full_stdout_stderr:true,log_truncated:false,terminal_publication_protocol:1,
      final_resource_costs_reported_if_exposed_else_null:true,prepublication_runtime_is_not_final_cost:true},
    actual_result_pins_not_predicted:true,binders_generated_native_receipts:false,
    request,serialized_request_bytes:utf8(JSON.stringify(request)).length};
  const processText=JSON.stringify(contract,null,2)+"\n";
  return {input:{content:inputText,...ip},bundle:{content:bundleText,...bp},
    process:{content:processText,...pinText(processText)},request,
    normal_Git_objects_created:false,H_executed:false,native_cold_receipt_created:false,
    next_step:"ROOT normal-create/full-fetch these concrete texts, review exact request, then uniquely execute if original warm evidence is accepted."};
}

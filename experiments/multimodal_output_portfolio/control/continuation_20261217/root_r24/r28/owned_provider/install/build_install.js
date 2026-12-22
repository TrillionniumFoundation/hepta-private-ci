function buildOwnedEncoderInstall(input,I){
"use strict";let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const canon=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(canon).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}",eq=(a,b)=>canon(a)===canon(b),pinOnly=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob});
const fixed={source:"08c309baa4af3a85106ccb930e37d9cc90fc2246",preflightSource:"c6f303324128cf686b0fe09945ac46e1f458932c",preflightRequest:"dbcc153ba688db9e8b0f3b3bd5705f8503caeae8",preflightInput:"bec65a0b6c279ba1ad3e8ccb991c9fcadc6b1bc4"};
const pins={};for(const[k,p]of Object.entries(fixed)){pins[k]=I.pinText(input[k]);need(pins[k].git_blob===p,"complete fixed source "+k);}
for(const k of ["result","manifest","launch","status","output"]){need(typeof input[k]==="string"&&input[k].length>0,"complete true original "+k);pins[k]=I.pinText(input[k]);}
const req=JSON.parse(input.preflightRequest),cfg=JSON.parse(input.preflightInput),r=JSON.parse(input.result),mf=JSON.parse(input.manifest),launch=JSON.parse(input.launch),status=JSON.parse(input.status),hout=JSON.parse(input.output);
const line=input.source.split("\n").find(x=>x.startsWith("SPEC = json.loads("));const spec=JSON.parse(JSON.parse(line.slice("SPEC = json.loads(".length,-1))),job=launch.job,root=spec.preflight_root;
need(req.stdin===input.preflightInput&&eq(req.args,["-I","-B","-c",input.preflightSource,pins.preflightInput.sha256]),"full frozen native preflight request");
need(eq(cfg.source,pins.preflightSource)&&eq(spec.preflight_source,pins.preflightSource)&&eq(spec.preflight_input,pins.preflightInput),"fixed prerequisite source/input");
need(launch.audit_recorded===true&&launch.reused===false&&launch.local_record_pending===false&&launch.launch.ok===true,"whole original recorded single launch");
need(typeof job.id==="string"&&job.id.length>0&&job.launch_state==="launched"&&job.launch_error===null&&job.execution_mode==="operator","original H launch");
for(const k of ["host","cwd","executable","idempotency_key","args"])need(eq(job[k],req[k]),"H exact "+k);
need(eq(job.env_keys,Object.keys(req.env).sort()),"H original environment key set");
need(status.job_id===job.id&&hout.job_id===job.id&&status.audit_recorded===true&&hout.audit_recorded===true,"same H identity");
need(status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&status.cancelled===false&&status.automatic_retry===false,"actual successful terminal");
for(const k of ["output_complete","output_durable","terminal_publication_confirmed"])need(status[k]===true,"durable "+k);
for(const k of ["stdout","stderr"]){
 const log=hout[k],raw=I.utf8(log.text),hex=Array.from(raw,x=>x.toString(16).padStart(2,"0")).join("");
 need(log.offset===0&&log.eof===true&&log.next_offset===raw.length&&log.size===raw.length&&log.bytes_hex===hex,"whole log "+k);
 need(status.log_bytes[k].seen===raw.length&&status.log_bytes[k].stored===raw.length&&status.log_truncated[k]===false&&status.log_synced[k]===true&&status.log_errors[k]===null,"durable log "+k);
}
need(hout.stderr.text==="","no native failure stderr");const out=JSON.parse(hout.stdout.text);
need(out.schema==="hepta.owned-encoder.native-preflight-result.v1"&&out.passed===true&&out.exit_code===0&&out.complete_original_H_terminal_and_full_reception_required===true,"stdout passed schema");
need(eq(pinOnly(out.result),pins.result)&&out.result.path===root+"/PREFLIGHT_RESULT.json"&&eq(pinOnly(out.manifest),pins.manifest)&&out.manifest.path===root+"/PREFLIGHT_MANIFEST.json","stdout artifact bindings");
need(mf.schema==="hepta.owned-encoder.native-preflight-manifest.v1"&&eq(mf.result,out.result)&&mf.passed===true&&mf.all_postimages_complete===true&&mf.normal_registration_changed===false&&mf.actual_cloud_execution===false,"whole preflight manifest");
need(pins.result.bytes<=1<<20&&pins.manifest.bytes<=65536,"publication sizes");
need(r.schema===out.schema&&r.passed===true&&eq(r.input,pins.preflightInput)&&r.external_operations_denied.length===0,"result/input");
for(const k of ["error_type","error","traceback","postimage_error"])need(!Object.hasOwn(r,k),"no failure "+k);
for(const k of ["normal_registration_changed","actual_cloud_execution","science_executed"])need(r[k]===false,"preflight scope "+k);
need(eq(r.actual_child_limits,{CPU:[40,41],AS:[536870912,536870912],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0]}),"observed hard process limits");
need(Number.isFinite(r.cpu_seconds)&&r.cpu_seconds>=0&&r.cpu_seconds<=38&&Number.isFinite(r.wall_seconds)&&r.wall_seconds>=0&&r.wall_seconds<=54,"finite publication CPU/wall");
need(Number.isInteger(r.peak_rss_bytes)&&r.peak_rss_bytes>0&&r.peak_rss_bytes<=536870912,"observed RSS");
const f=r.functional,o=f.owned_extension;
need(f.schema==="hepta.owned-encoder.native-functional-suite.v1"&&f.passed===true&&f.retained_old60_and_private600.passed===true&&o.passed===true&&f.no_formal_registration_or_provider_execution===true,"both actual functional suites");
need(o.actual_provider_calls===0&&o.actual_public_downloads===0&&o.actual_installs===0&&o.science_or_encoder_executed===false&&o.two_child_handoff_is_simulated_only===true,"explicit fixture limits");
const cases={success:"succeeded",prep_failure:"failed",handoff_failure:"failed",cancel:"cancelled",ownership_lost:"unknown"};
for(const[k,state]of Object.entries(cases)){
 const c=o.process_lifecycle_fixtures[k];need(c.no_real_processes_or_pid_reuse===true&&c.status.state===state,"safe lifecycle "+k);
 const hist=c.status.phase_history;need(hist.length===(k==="success"?2:1),"phase count "+k);
 if(k==="ownership_lost")need(c.status.cloud_execution_stopped===false&&hist[0].unique_reap_count===0&&!c.events.some(e=>e[0]==="signal"||e[0]==="reap"),"lost owner preserves UNKNOWN");
 else need(c.status.cloud_execution_stopped===true&&hist.every(h=>h.unique_reap_count===1&&h.leader_held_with_wnowait===true&&h.group_quiet_before_reap===true),"unique reap "+k);
}
const post=new Map();for(const row of r.whole_postimages){need(!post.has(row.path),"unique postimage");post.set(row.path,pinOnly(row));}
for(const[path,p]of Object.entries(spec.current))need(eq(post.get(path),p),"current preimage "+path);
const map=JSON.parse(cfg.files["release-map.json"].content),rt=JSON.parse(cfg.files["runtime-files.json"].content),registries={job:map.original_routing.job_registry.releases["private-owned-encoder-v1"].files,control:map.original_routing.control.files,compute:{...rt.files,"bootstrap_fixed.py":cfg.files["bootstrap_fixed.py"].sha256}};
const compiled=new Map();for(const row of r.compiled){const key=row.group+"/"+row.relative;need(!compiled.has(key),"unique compiled source");compiled.set(key,pinOnly(row));}
let expectedCount=0;for(const[group,files]of Object.entries(registries))for(const[name,digest]of Object.entries(files))if(name.endsWith(".py")){
 const key=group+"/"+name,p=compiled.get(key);need(p?.sha256===digest&&eq(p,post.get(root+"/staged/"+key)),"whole staged compile "+key);expectedCount++;
}
for(const[name,sha]of [["encoder_credit_shard.py","942b2db68fa698ecd809e2251f349feabe3ab948"],["provider-preparation-component.py","f846b0a35267c69f02a65acb7b9351d9a565a394"]]){
 need(compiled.get("fixture-source/"+name)?.git_blob===sha,"compile-only source "+name);expectedCount++;
}
need(expectedCount===70&&compiled.size===70&&r.native_compiled_file_count===70,"complete70 compile set");
const config={schema:spec.schema,source:pins.source,preflight:{result:pins.result,manifest:pins.manifest},root_full_H_acceptance:{schema:"hepta.root-original-H-preflight-acceptance.v1",job_id:job.id,launch:pins.launch,status:pins.status,output:pins.output,original_job_terminal_success:true,complete_originals_accepted:true}};
const configText=canon(config)+"\n",configPin=I.pinText(configText);need(configPin.bytes<=128<<10,"small actual install envelope");
const request={...req,args:["-I","-B","-c",input.source,configPin.sha256],stdin:configText,idempotency_key:"ndu-owned-encoder-normal-install-v1-"+configPin.sha256.slice(0,24)};
const requestText=canon(request)+"\n";
return{schema:"hepta.owned-encoder.normal-install-packet.v1",checks,passed:true,input_pins:pins,original_preflight_job:job.id,configText,configPin,requestText,requestPin:I.pinText(requestText),formal_installation_performed:false,cloud_execution:false,actual_preflight_bound:true,preflight_interpreter_observation:r.interpreter};
}

function verifyOwnedEncoderActualInstallation(input,I){
"use strict";let checks=0;const need=(x,m)=>{checks++;if(!x)throw Error(m);},canon=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(canon).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}",eq=(a,b)=>canon(a)===canon(b),p3=x=>({bytes:x.bytes,sha256:x.sha256,git_blob:x.git_blob}),pins={};
for(const[k,p]of Object.entries({installerSource:"08c309baa4af3a85106ccb930e37d9cc90fc2246",preflightInput:"bec65a0b6c279ba1ad3e8ccb991c9fcadc6b1bc4",preflightResult:"e8e89f969a430166138896654b025013fb4065c0",prerequisitePacket:"0dc8c01f323d3540c147cd6d82aeb5e5f2e50c76"})){pins[k]=I.pinText(input[k]);need(pins[k].git_blob===p,"whole fixed "+k);}
for(const k of ["launch","status","output","result","manifest"]){need(typeof input[k]==="string"&&input[k].length>0,"whole actual "+k);pins[k]=I.pinText(input[k]);}
const line=input.installerSource.split("\n").find(x=>x.startsWith("SPEC = json.loads(")),spec=JSON.parse(JSON.parse(line.slice("SPEC = json.loads(".length,-1))),prior=JSON.parse(input.prerequisitePacket),req=JSON.parse(prior.requestText),cfg=JSON.parse(prior.configText);
const launch=JSON.parse(input.launch),status=JSON.parse(input.status),hout=JSON.parse(input.output),r=JSON.parse(input.result),mf=JSON.parse(input.manifest),job=launch.job;
need(prior.passed===true&&prior.actual_preflight_bound===true&&I.pinText(prior.requestText).git_blob==="3ec466e9ccb2834b977d5355380bd381c288eaa7"&&I.pinText(prior.configText).git_blob==="07d8cc18f6b9f63794f401a5b77c0f7f5ab59a12","admitted unique request");
need(launch.audit_recorded===true&&launch.local_record_pending===false&&launch.reused===false&&launch.launch.ok===true&&job.launch_state==="launched"&&job.launch_error===null&&job.execution_mode==="operator","original single H");
for(const k of ["host","cwd","executable","idempotency_key","args"])need(eq(job[k],req[k]),"exact H "+k);
need(eq(job.env_keys,Object.keys(req.env).sort()),"exact environment keys");
need(status.job_id===job.id&&hout.job_id===job.id&&status.audit_recorded===true&&hout.audit_recorded===true,"same H");
need(status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&status.cancelled===false&&status.automatic_retry===false,"terminal success0");
for(const k of ["output_complete","output_durable","terminal_publication_confirmed"])need(status[k]===true,"durable "+k);
for(const k of ["stdout","stderr"]){const log=hout[k],raw=I.utf8(log.text);need(log.offset===0&&log.eof===true&&log.next_offset===raw.length&&log.size===raw.length&&log.bytes_hex===Array.from(raw,x=>x.toString(16).padStart(2,"0")).join(""),"whole exact log "+k);need(status.log_bytes[k].seen===raw.length&&status.log_bytes[k].stored===raw.length&&status.log_synced[k]===true&&status.log_truncated[k]===false&&status.log_errors[k]===null,"durable full log "+k);}
need(hout.stderr.text==="","empty stderr");const out=JSON.parse(hout.stdout.text),schema="hepta.owned-encoder.normal-install-result.v1";
need(out.schema===schema&&out.passed===true&&out.exit_code===0&&out.normal_registration_changed===true&&out.original_H_terminal_and_full_reception_required===true,"actual stdout");
need(out.result.path===spec.root+"/INSTALL_RESULT.json"&&eq(p3(out.result),pins.result)&&out.manifest.path===spec.root+"/INSTALL_MANIFEST.json"&&eq(p3(out.manifest),pins.manifest),"full artifacts");
need(mf.schema==="hepta.owned-encoder.normal-install-manifest.v1"&&mf.passed===true&&mf.normal_registration_changed===true&&mf.atomic_replacements_completed===2&&eq(mf.result,out.result),"whole manifest");
need(pins.result.bytes<=1048576&&pins.manifest.bytes<=65536,"bounded output");
need(r.schema===schema&&r.passed===true&&r.normal_registration_changed===true&&eq(r.input,prior.configPin)&&eq(r.actual_preflight,cfg.preflight)&&eq(r.ROOT_external_H_assertion,cfg.root_full_H_acceptance),"actual prerequisite chain");
for(const k of ["science_executed","execution_job_or_account_ledger_modified","old_releases_modified"])need(r[k]===false,"scope "+k);
need(r.provider_calls===0&&eq(r.normal_source_closure,spec.normal_source_closure),"same closure no provider");
for(const k of ["error_type","error","traceback","postimage_error"])need(!Object.hasOwn(r,k),"no failure "+k);
need(Number.isFinite(r.cpu_seconds)&&r.cpu_seconds>=0&&r.cpu_seconds<=38&&Number.isFinite(r.wall_seconds)&&r.wall_seconds>=0&&r.wall_seconds<=54,"bounded complete publication");
need(Number.isInteger(r.checks)&&r.checks===r.check_names.length&&r.check_names.every(x=>typeof x==="string"&&x.length>0),"complete native check names");
const before=JSON.parse(input.preflightResult),sources=JSON.parse(input.preflightInput),prePost=new Map();
for(const row of before.whole_postimages){need(!prePost.has(row.path),"unique prerequisite postimage");prePost.set(row.path,p3(row));}
const m=JSON.parse(sources.files["release-map.json"].content),rt=JSON.parse(sources.files["runtime-files.json"].content),inventory={job:m.original_routing.job_registry.releases["private-owned-encoder-v1"].files,control:m.original_routing.control.files,compute:{...rt.files,"bootstrap_fixed.py":spec.new_files["bootstrap_fixed.py"].sha256,"runtime-files.json":spec.new_files["runtime-files.json"].sha256}},created=new Map(),post=new Map(),groups={};
const add=(path,p)=>{need(p&&(!post.has(path)||eq(post.get(path),p)),"expected original identity");post.set(path,p);};
const changes=[["/home/qian-qi/.config/hepta-colab/release-map.json","release-map.json"],["/home/qian-qi/.local/bin/hepta-compute","hepta-compute"]];
need(r.atomic_replacements.length===2,"exact two replacement records");
for(let k=0;k<2;k++){const[path,name]=changes[k],row=r.atomic_replacements[k],p=spec.new_files[name];need(row.path===path&&eq(row.before,spec.current[path])&&eq(row.expected_after,p)&&eq(row.after,p)&&row.complete_readback===true&&row.directory_fsynced===true,"ordered complete replacement "+name);}
const changed=new Set(changes.map(x=>x[0]));for(const[path,p]of Object.entries(spec.current))if(!changed.has(path))add(path,p);
add(spec.preflight_root+"/PREFLIGHT.py",spec.preflight_source);add(spec.preflight_root+"/INPUT.json",spec.preflight_input);add(spec.preflight_root+"/PREFLIGHT_RESULT.json",cfg.preflight.result);add(spec.preflight_root+"/PREFLIGHT_MANIFEST.json",cfg.preflight.manifest);
for(const[group,files]of Object.entries(inventory)){groups[group]=Object.keys(files).length;for(const[name,digest]of Object.entries(files)){const path=spec.preflight_root+"/staged/"+group+"/"+name,p=group==="compute"&&name==="runtime-files.json"?I.pinText(sources.files[name].content):prePost.get(path),destination=spec.prospective_roots[group]+"/"+name;need(p&&p.sha256===digest&&!created.has(destination),"whole staged source");created.set(destination,p);add(path,p);}}
for(const name of ["encoder_credit_shard.py","provider-preparation-component.py"])add(spec.preflight_root+"/fixtures/"+name,p3(before.compiled.find(x=>x.group==="fixture-source"&&x.relative===name)));
for(const plan of Object.values(spec.copy_plan))for(const[name,digest]of Object.entries(plan.files)){const path=plan.root+"/"+name,p=prePost.get(path);need(p&&p.sha256===digest,"original support");add(path,p);}
const actualCreated=new Set();for(const row of r.created_release_files){need(!actualCreated.has(row.path)&&eq(p3(row),created.get(row.path)),"whole actual installed file");actualCreated.add(row.path);}
need(actualCreated.size===created.size&&created.size===70,"all three namespaces");
const actualPost=new Set();for(const row of r.whole_unchanged_postimages){need(!actualPost.has(row.path)&&eq(p3(row),post.get(row.path)),"whole actual unchanged source");actualPost.add(row.path);}
need(actualPost.size===post.size&&post.size===131,"all original postimages");
return {schema:"hepta.owned-encoder.actual-installation-independent.v1",passed:true,checks,input_pins:pins,actual_job:job.id,actual_unique_request:prior.requestPin,actual_config:prior.configPin,normal_installation_qualified:true,installed_groups:groups,installed_files:created.size,unchanged_postimages:post.size,native_check_count:r.checks,atomic_replacements:r.atomic_replacements,cpu_seconds:r.cpu_seconds,wall_seconds:r.wall_seconds,provider_calls:0,science_executed:false,normal_CLI_observation_still_required:true,old_UNKNOWN_replayed:false,scope:"Whole original H and artifact verification, independent complete installed namespaces and unchanged source sets; no native run here and no provider environment/science claim."};
}

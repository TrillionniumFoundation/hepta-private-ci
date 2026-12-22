function verifyPrivate600NativePreflightActual(input,I,storedZip){
"use strict";
let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const norm=x=>Array.isArray(x)?x.map(norm):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,norm(x[k])])):x;
const canon=x=>JSON.stringify(norm(x)),eq=(a,b)=>canon(a)===canon(b);
const pinOf=r=>({bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob});
const frozen={source:"6b0c2ad09672597c8d361ae12f7b584975eb7ce9",config:"bfd4619db3d30ad2bfa12f371aea0cfb84b3654f",request:"8eebf5a086aa4edbc655e970f0670663c3ad1ea2",result:"44e72f0a582cf979e061c56160b3c10296f9a525",manifest:"03dc41b739f5fbaf05c9a82b3089c50f5c029036",launch:"2f4d4795a2a90172ccbe31e783d062c9012757a8",status:"dfd15db92da1902aafcbc3414ec8545cd3694e53",houtput:"125fb5a0ee584323ecdd98fa71a0e5f95e46b14a"};
for(const [k,p]of Object.entries(frozen))need(typeof input[k]==="string"&&I.pinText(input[k]).git_blob===p,"whole frozen original "+k);
const cfg=JSON.parse(input.config),req=JSON.parse(input.request),r=JSON.parse(input.result),mf=JSON.parse(input.manifest),launch=JSON.parse(input.launch),status=JSON.parse(input.status),hout=JSON.parse(input.houtput);
const spec=JSON.parse(JSON.parse(input.source.match(/^SPEC = json.loads\((.+)\)$/m)[1]));
const root=spec.root,job=launch.job;
need(req.stdin===input.config&&eq(cfg.source,I.pinText(input.source)),"full fixed stdin and executed source");
need(eq(req.args,["-I","-B","-c",input.source,I.pinText(input.config).sha256]),"complete immutable H code and stdin digest");
need(req.host==="rog"&&req.cwd==="/"&&req.executable===spec.python&&req.idempotency_key==="ndu-private600-native-preflight-v1-"+I.pinText(input.config).sha256.slice(0,24),"fixed native preflight identity");
need(req.timeout_seconds===90&&req.cpu_quota_percent===100&&req.memory_max_bytes===536870912&&req.nice===15,"unchanged requested H resource caps");
need(launch.audit_recorded===true&&launch.reused===false&&launch.local_record_pending===false&&launch.launch.ok===true,"original recorded single launch");
need(job.id==="1a29f7ae98f-d253-cbc6"&&job.launch_state==="launched"&&job.launch_error===null&&job.execution_mode==="operator","real local H execution");
for(const k of ["host","cwd","executable","idempotency_key","args"])need(eq(job[k],req[k]),"H launched fixed "+k);
need(eq(job.env_keys,[...Object.keys(req.env)].sort()),"H environment key set; values not independently echoed");
need(status.job_id===job.id&&hout.job_id===job.id&&status.audit_recorded===true&&hout.audit_recorded===true,"same actual H identity");
need(status.state==="succeeded"&&status.exit_code===0&&status.timed_out===false&&status.cancelled===false&&status.automatic_retry===false,"actual definite successful terminal");
for(const k of ["output_complete","output_durable","terminal_publication_confirmed"])need(status[k]===true,"complete durable H "+k);
for(const k of ["stdout","stderr"]){
 const log=hout[k],raw=I.utf8(log.text),hex=Array.from(raw,x=>x.toString(16).padStart(2,"0")).join("");
 need(log.offset===0&&log.eof===true&&log.next_offset===raw.length&&log.size===raw.length&&log.bytes_hex===hex,"complete exact "+k+" original");
 need(status.log_bytes[k].seen===raw.length&&status.log_bytes[k].stored===raw.length&&!status.log_truncated[k]&&status.log_synced[k]===true&&status.log_errors[k]===null,"whole durable "+k+" boundary");
}
need(hout.stderr.text===""&&hout.stdout.size===683,"zero actual stderr and whole small stdout");
const stdout=JSON.parse(hout.stdout.text);
need(stdout.schema==="hepta.private600.native-preflight-result.v1"&&stdout.passed===true&&stdout.exit_code===0&&stdout.complete_original_H_terminal_and_full_reception_required===true,"actual stdout success record");
need(eq(pinOf(stdout.result),I.pinText(input.result))&&stdout.result.path===root+"/PREFLIGHT_RESULT.json","stdout binds complete result");
need(eq(pinOf(stdout.manifest),I.pinText(input.manifest))&&stdout.manifest.path===root+"/PREFLIGHT_MANIFEST.json","stdout binds complete manifest");
need(mf.schema==="hepta.private600.native-preflight-manifest.v1"&&eq(mf.result,stdout.result)&&mf.passed===true&&mf.all_postimages_complete===true&&mf.normal_registration_changed===false&&mf.actual_cloud_execution===false,"complete manifest admission");
need(I.pinText(input.result).bytes<=1048576&&I.pinText(input.manifest).bytes<=65536,"original publication bounds");
need(r.schema===stdout.schema&&r.passed===true&&r.functional.passed===true&&eq(r.input,I.pinText(input.config)),"native result and actual input");
for(const k of ["error_type","error","traceback","postimage_error"])need(!Object.hasOwn(r,k),"no hidden native failure "+k);
for(const k of ["normal_registration_changed","actual_cloud_execution","science_executed"])need(r[k]===false,"native scope "+k);
need(eq(r.external_operations_denied,[]),"no attempted forbidden external operation");
need(eq(r.actual_child_limits,{CPU:[40,41],AS:[536870912,536870912],FSIZE:[4194304,4194304],NOFILE:[64,64],CORE:[0,0]}),"actual unchanged local process limits");
need(Number.isFinite(r.cpu_seconds)&&r.cpu_seconds>=0&&r.cpu_seconds<=34&&Number.isFinite(r.wall_seconds)&&r.wall_seconds>=0&&r.wall_seconds<=48,"actual work CPU and wall");
need(Number.isInteger(r.peak_rss_bytes)&&r.peak_rss_bytes>0&&r.peak_rss_bytes<=536870912,"observed RSS within H memory request");
const newMap=JSON.parse(cfg.files["release-map.json"].content),runtime=JSON.parse(cfg.files["runtime-files.json"].content);
const release=newMap.original_routing.job_registry.releases["private-cpu600-encoder-v1"];
need(r.interpreter.requested===spec.python&&r.interpreter.resolved==="/usr/bin/python3.14"&&r.interpreter.version.startsWith("3.14.4 "),"actual local compiler interpreter");
need(r.interpreter.whole_executable.sha256===release.python_sha256,"actual interpreter whole readback matches release admission");
const post=new Map(),expected=new Map(Object.entries(spec.current)),compiledExpected=[],createPaths=[root+"/INPUT.json",root+"/PREFLIGHT.py"],supportLinks=[];
for(const row of r.whole_postimages){
 need(eq(Object.keys(row).sort(),["bytes","git_blob","path","sha256"]),"postimage row fields");
 need(typeof row.path==="string"&&!post.has(row.path)&&Number.isInteger(row.bytes)&&row.bytes>0&&/^[a-f0-9]{64}$/.test(row.sha256)&&/^[a-f0-9]{40}$/.test(row.git_blob),"distinct full native postimage identity");
 post.set(row.path,pinOf(row));
}
const common=["colab_private_cpu600.py","resource_profiles.py","hepta_colab.py","remote_runner.py","stage_registered_runner.py"];
for(const group of ["job","control","compute"]){
 const plan=spec.copy_plan[group],directory=root+"/staged/"+group,entries={};
 for(const[n,sha256]of Object.entries(plan.files)){
  const original=plan.root+"/"+n,staged=directory+"/"+n;
  expected.set(original,{sha256});entries[n]={sha256};createPaths.push(staged);
  supportLinks.push({group,name:n,original,staged,sha256});
 }
 const additions=group==="compute"?["colab_private_cpu600.py","resource_profiles.py","hepta_compute_base.py","hepta_compute_adoption.py","bootstrap_fixed.py"]:common;
 for(const n of additions){
  const pin=I.pinText(cfg.files[n].content);
  need(eq(pin,spec.new_files[n]),"complete prospective source "+group+"/"+n);
  entries[n]=pin;createPaths.push(directory+"/"+n);
 }
 if(group==="compute")createPaths.push(directory+"/runtime-files.json");
 for(const n of Object.keys(entries).sort()){
  if(n.endsWith(".py")){
   expected.set(directory+"/"+n,entries[n]);compiledExpected.push({group,relative:n,expected:entries[n],path:directory+"/"+n});
  }else if(group==="compute"&&n==="cpu08_registered_target.json")expected.set(directory+"/"+n,entries[n]);
 }
}
for(const n of ["release-map.json","hepta-compute"])createPaths.push(root+"/prospective/"+n);
for(const n of ["hepta_compute_base.py","resource_profiles.py"]){
 expected.set(root+"/old_source/"+n,spec.current[spec.copy_plan.compute.root+"/"+n]);createPaths.push(root+"/old_source/"+n);
}
expected.set(r.interpreter.resolved,r.interpreter.whole_executable);
need(post.size===126&&eq([...post.keys()],[...expected.keys()].sort()),"exact full126 tracked postimage namespace and order");
for(const [path,pin]of expected)for(const [k,v]of Object.entries(pin))need(post.get(path)?.[k]===v,"whole postimage "+path+" "+k);
for(const row of supportLinks){
 const original=post.get(row.original),staged=post.get(row.staged);
 need(original?.sha256===row.sha256,"fixed unchanged support "+row.group+"/"+row.name);
 if(staged)need(eq(original,staged),"whole original-to-copy support identity "+row.group+"/"+row.name);
 else need(row.group==="compute"&&row.name==="cpu08_registered_target.json","only known noncompiled support exception");
}
need(r.compiled.length===65&&r.native_compiled_file_count===65&&compiledExpected.length===65,"exact native65 compiler result");
for(let i=0;i<compiledExpected.length;i++){
 const a=r.compiled[i],e=compiledExpected[i];
 need(eq(Object.keys(a).sort(),["bytes","git_blob","group","relative","sha256"])&&a.group===e.group&&a.relative===e.relative,"actual ordered compilation target "+i);
 need(eq(pinOf(a),post.get(e.path)),"compiled whole bytes equal final readback "+i);
}
need(eq(r.compiled.reduce((a,v)=>(a[v.group]=(a[v.group]||0)+1,a),{}),{job:19,control:24,compute:22}),"three independent directory compiler counts");
const freq={};for(const name of r.check_names){
 need(typeof name==="string","native check name type");
 freq[name]=(freq[name]||0)+1;
 const suffix=" exact rejection code",runtimePrefix="actual compute runtime manifest file ";
 const bound=input.source.includes(JSON.stringify(name))||input.source.includes("'"+name+"'")||
  (name.endsWith(suffix)&&input.source.includes(JSON.stringify(name.slice(0,-suffix.length))))||
  (["actual whole job source/interpreter verification on directory-remapped dry run","actual whole control source/interpreter verification on directory-remapped dry run"].includes(name))||
  (name.startsWith(runtimePrefix)&&Object.hasOwn(runtime.files,name.slice(runtimePrefix.length)));
 need(bound,"native check name bound to actual frozen source "+name);
}
need(r.checks===r.check_names.length&&r.checks===5349&&Object.keys(freq).length===115,"complete native check list and exact count");
for(const label of ["preflight-private60","preflight-private600"])for(const name of ["INPUT.txt","science.py","PRIVATE_INPUTS.json"])createPaths.push(root+"/fixtures/"+label+"/"+name);
const reads=[...Object.keys(spec.current),"/home/qian-qi/.config/hepta-colab/release-map.json",spec.copy_plan.compute.root+"/runtime-files.json",...supportLinks.map(x=>x.original),...createPaths,
 ...["hepta_compute_base.py","resource_profiles.py"].map(n=>spec.copy_plan.compute.root+"/"+n),
 ...compiledExpected.map(x=>x.path),...["hepta_compute_base.py","resource_profiles.py"].map(n=>root+"/old_source/"+n),
 r.interpreter.resolved,...Object.keys(runtime.files).map(n=>root+"/staged/compute/"+n),...[...expected.keys()].sort()];
const repeat=Object.keys(spec.current).length+2+supportLinks.length+2+compiledExpected.length+2+1+Object.keys(runtime.files).length;
const helperCounts={"bounded preflight work":reads.length+createPaths.length+2,"absolute fixed preflight input":reads.length,
"preflight no symlink source":reads.reduce((s,p)=>s+p.split("/").length,0),"safe whole preflight source":reads.length,
"full stable preflight source":reads.length,"complete original source identity":Object.keys(spec.current).length+supportLinks.length+createPaths.length+expected.size,
"same source repeated read":repeat,"prospective live release still absent":3,"private bounded preflight output":createPaths.length,
"private preflight ancestor":createPaths.reduce((s,p)=>s+p.split("/").length-1,0),"full created preflight readback":createPaths.length,
"fixed complete prospective source descriptor":11,"fixed complete prospective source bytes":11,"live prospective release remains absent after dry run":3};
for(const [name,n]of Object.entries(helperCounts))need(freq[name]===n,"source-derived native helper multiplicity "+name);
for(const[name,n]of Object.entries(freq))if(!Object.hasOwn(helperCounts,name))need(n===1,"once-only real fixture/check "+name);
const rejectNames=Array.from(input.source.matchAll(/^\s*reject\("([^"]+)"/gm),x=>x[1]);
for(const name of rejectNames)need(freq[name]===1,"required actual semantic rejection "+name);
const f=r.functional;
need(f.schema==="hepta.private600.native-functional-result.v1"&&f.test_scope==="real Python parser/functions/SQLite on explicit isolated fixtures","real function fixture scope");
for(const k of ["actual_cloud_observation","actual_cloud_dispatch","provider_environment_prepared","scientific_VJP_executed"])need(f[k]===false,"no false operational claim "+k);
need(eq(f.actual_fixture_ledger,{one_claim:true,submit_attempts:1,final_state:"unknown",real_provider_calls:0}),"actual SQLite claim/UNKNOWN boundary");
const baseProfile={name:"private-cpu-process-60-v1",wall_seconds:60,cpu_soft_seconds:45,cpu_hard_seconds:46,address_space_bytes:1073741824,file_bytes:4194304,nofile:64,core_bytes:0,nice:15,affinity_count:1,scope:"scientific-child-process",cgroup_enforced:false,aggregate_memory_or_CPU_quota_claimed:false};
const newProfile={...baseProfile,name:"private-cpu-process-600-as16g-v1",wall_seconds:600,cpu_soft_seconds:550,cpu_hard_seconds:560,address_space_bytes:17179869184};
const rc0={schema:"hepta-colab-resource-private-v1",name:"private-ml-cpu600-as16g-art96m-v1",limits:{max_wall_seconds:600,max_artifact_bytes:100663296,max_output_bytes:8388608,max_work_file_bytes:4194304}};
const resourceContract={...rc0,sha256:I.pinText(canon(rc0)).sha256};
need(eq(f.resource_contract,resourceContract),"full independently recomputed resource contract digest");
const fixtureInput="read-only synthetic preflight input\n",fixtureCode="print('preflight-only-not-executed')\n",bodyPin=I.pinText(fixtureInput),codePin=I.pinText(fixtureCode);
const intents={},archives={};
for(const [label,privateNew]of [["preflight-private60",false],["preflight-private600",true]]){
 const declared={schema:"hepta-private-input-manifest-v1",owning_task:label,is_private:true,license_name:"Proprietary",total_bytes:bodyPin.bytes,files:[{name:"INPUT.txt",path:root+"/fixtures/"+label+"/INPUT.txt",bytes:bodyPin.bytes,sha256:bodyPin.sha256}]};
 const raw=canon(declared)+"\n",archive=storedZip([["manifest.json",I.utf8(raw)],["INPUT.txt",I.utf8(fixtureInput)]],I),ap={bytes:archive.length,sha256:I.sha256(archive)};
 const intent={source_sha256:codePin.sha256,timeout:privateNew?600:60,accelerator:"cpu",requested_provider:"colab",requested_account:"qiqian",
 artifacts:["FIXTURE_RESULT.json","hepta-input-attestation.json","hepta-process-resources.json"],kaggle_internet:false,kaggle_private:true,
 private_input_manifest_sha256:I.pinText(raw).sha256,private_input_files:[{name:"INPUT.txt",bytes:bodyPin.bytes,sha256:bodyPin.sha256}],private_input_total_bytes:bodyPin.bytes,
 colab_private_input_protocol:{schema:privateNew?"hepta-colab-private-inputs-cpu600-v1":"hepta-colab-private-inputs-v1",archive:ap,process_profile:privateNew?newProfile:baseProfile,protocol_sha256:privateNew?spec.new_files["colab_private_cpu600.py"].sha256:spec.copy_plan.compute.files["colab_private_protocol.py"]}};
 if(privateNew)Object.assign(intent,{colab_resource_profile:rc0.name,colab_resource_contract:resourceContract});
 need(eq(intent,privateNew?f.new_private600_plan_intent:f.same_old_private60_intent),"whole actual Router.plan intent with exact reconstructed ZIP "+label);
 intents[label]=intent;archives[label]={manifest:I.pinText(raw),archive:ap};
}
const intent=intents["preflight-private600"],chunk={schema:"hepta-colab-private-archive-chunk-declaration-v1",scope:"source_bound_declared_transport_not_observed_transfer",
 adapter_source_sha256:spec.new_files["hepta_colab.py"].sha256,sink_source_sha256:spec.copy_plan.job.files["stage_phase_receipts.py"],
 private_protocol_sha256:spec.new_files["colab_private_cpu600.py"].sha256,manifest_sha256:intent.private_input_manifest_sha256,archive:intent.colab_private_input_protocol.archive,
 router_binding:{task_id:"preflight-private600",intent_sha256:I.pinText(canon(intent)).sha256,account_identity_sha256:"a".repeat(64)},
 transport:"authenticated_jupyter_contents",chunk_bytes:262144,maximum_put_attempts:1,expected_chunk_markers:[null],single_block_omits_chunk_field:true,automatic_chunk_retry:false,whole_archive_readback_required:true,observed_chunk_success_claimed:false};
need(eq(f.source_bound_chunk_declaration,chunk),"full source-bound adapter/chunk/router binding");
const ownedStates=[["REJECTED","COLAB_RUNTIME_NOT_TASK_OWNED",true],["RECONCILIATION_REQUIRED","COLAB_RUNTIME_OWNERSHIP_UNCONFIRMED",false],["RECONCILIATION_REQUIRED","COLAB_RUNTIME_OWNERSHIP_UNCONFIRMED",false]].map(([state,error_code,reservation_released])=>({state,event:{event:"colab_runtime_ownership_refused",error_code,reservation_released}}));
need(eq(f.ownership_fixture_states,ownedStates),"actual original ownership state effects");
need(eq(f.registration_dry_run,{old_current:"private-upload-chunk256-a467-v1",new_current:"private-cpu600-encoder-v1",retained_original_releases:14,live_configuration_changed:false,directory_remapped_staging_only:true}),"actual three-directory dry-run registration scope");
return{schema:"hepta.private600.native-preflight-independent-actual.v1",passed:true,checks,originals:Object.fromEntries(Object.entries(frozen).map(([k])=>[k,I.pinText(input[k])])),
actual_job_id:job.id,definite_terminal:"succeeded",exit_code:0,native_checks:r.checks,native_unique_check_names:Object.keys(freq).length,
native_compiled_sources:{job:19,control:24,compute:22,total:65},generated_child_bootstraps_compiled:2,generated_child_bootstraps_executed:0,
current_beforeimages:6,unchanged_support_rows:51,whole_tracked_postimages:126,actual_semantic_rejections:rejectNames,
independently_reconstructed_fixture_archives:archives,actual_limits:r.actual_child_limits,CPU_seconds:r.cpu_seconds,wall_seconds:r.wall_seconds,peak_RSS_bytes:r.peak_rss_bytes,
registration_installed:false,cloud_execution:false,model_environment_prepared:false,science_executed:false,
scope:["Whole H and result/manifest originals independently received and hashed; no unsafe large H request fingerprint is numerically used or reserialized.",
"All 126 tracked native source identities and 65 compile target identities match frozen inputs. Unchanged support-file bodies and interpreter executable retain the actual native full-readback qualification; this review did not reread host files through H.",
"Prospective release-map/launcher/runtime JSON copies have source-verified creation readback, not an invented separate final postimage row. Formal installation remains absent.",
"Function and SQLite tests are explicit fixtures, not provider authentication, private600 deployment, foundation assets, physical memory allocation or encoder/VJP qualification."],
no_H_or_native_rerun_or_ref_mutation:true};
}
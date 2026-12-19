
const H=eval(load("data_hash_helpers_source"));
const check_rows=[];
function ck(name,ok,detail=null){check_rows.push({name,passed:ok===true,detail});if(ok!==true)throw Error(name);}
const raw=load("floor_lp_runner_wrapper_raw"),desk=load("floor_lp_runner_desktop_raw");
const lines=raw.split("\n"), mods=JSON.parse(lines[14].slice("MODULES = ".length));
const mids=JSON.parse(lines[15].slice("MODULE_IDENTITIES = ".length));
const manifest=JSON.parse(load("floor_lp_runner_manifest_raw"));
ck("six embedded modules",mods.length===6&&mids.length===6);
const direct={"empirical_entropic_interval":"floor_lp_interval_raw","public_history_floor":"floor_lp_core_raw","bounded_rational_lp":"floor_lp_lp_raw","public_history_flow":"floor_lp_flow_raw","public_floor_lp":"floor_lp_driver_raw","public_flow_lp_checks":"floor_lp_runner_tests_raw"};
for(let i=0;i<mods.length;i++){
 const [name,text,sha]=mods[i],id=H.identity(text),decl=mids[i];
 ck(name+": declared name",name===decl.name);
 for(const k of ["bytes","sha256","git_blob","lines"])ck(name+": "+k,id[k]===decl[k]);
 ck(name+": constant sha",sha===id.sha256);
 ck(name+": independently fetched exact bytes",text===load(direct[name]));
}
for(const [row,prefix,key,shaRow]of[[16,"FIXTURES_RAW = ","original_fixtures",17],[18,"EXPECTATIONS_RAW = ","original_expectations",19],[20,"EXTRA_RAW = ",null,21]]){
 const decoded=JSON.parse(lines[row].slice(prefix.length)),original=key?load("floor_lp_runner_"+key+"_raw"):load("floor_lp_fixture51_raw");
 ck(prefix+"raw exact",decoded===original);
 const hex=JSON.parse(lines[shaRow].slice(lines[shaRow].indexOf(" = ")+3));
 ck(prefix+"sha",H.identity(decoded).sha256===hex);
}
const frozen=lines.slice(14,22).join("\n");
const template=load("floor_lp_runner_template_raw");
ck("template unique marker",template.split("__FROZEN_TRANSPORT_CONSTANTS__").length===2);
ck("template forward exact",template.replace("__FROZEN_TRANSPORT_CONSTANTS__",frozen)===raw);
ck("template inverse exact",raw.replace(frozen,"__FROZEN_TRANSPORT_CONSTANTS__")===template);
const delta=JSON.parse(load("floor_lp_runner_desktop_delta_raw"));
ck("exactly four environment changes",delta.changes.length===4);
let forward=raw;
for(let i=0;i<delta.changes.length;i++){const[a,b]=delta.changes[i];ck("environment old occurrence "+i,forward.split(a).length===2);forward=forward.replace(a,b);}
ck("desktop forward exact",forward===desk);
let reverse=desk;
for(let i=delta.changes.length-1;i>=0;i--){const[a,b]=delta.changes[i];ck("environment new occurrence "+i,reverse.split(b).length===2);reverse=reverse.replace(b,a);}
ck("desktop reverse exact",reverse===raw);
const dl=desk.split("\n");
for(let i=14;i<22;i++)ck("desktop embedded original line "+(i+1),dl[i]===lines[i]);
const create=JSON.parse(load("floor_lp_runner_create_raw"));
ck("create exactly four supported fields",JSON.stringify(Object.keys(create).sort())===JSON.stringify(["data_base64","expected_version","host","path"]));
ck("create absent",create.expected_version==="absent");
ck("create ordinary rog host",create.host==="rog");
ck("create exact source base64",create.data_base64===H.base64(H.utf8(raw)));
ck("create path",create.path===manifest.source_path);
const requests={};for(const k of ["plan","execute","inspect","collect"])requests[k]=JSON.parse(load("floor_lp_runner_"+k+"_raw"));
for(const[k,r]of Object.entries(requests)){
 ck(k+" ordinary router",r.host==="rog"&&r.executable==="/home/qian-qi/.local/bin/hepta-compute");
 ck(k+" same request id",r.args[r.args.indexOf("--request-id")+1]===manifest.request_id);
 ck(k+" management bounds",r.memory_max_bytes===268435456&&r.cpu_quota_percent===100&&r.nice===5);
}
const p=requests.plan,flags=p.args,arts=flags.flatMap((s,i)=>s==="--artifact"?[flags[i+1]]:[]);
ck("plan sixteen exact artifacts",JSON.stringify(arts)===JSON.stringify(manifest.artifacts)&&arts.length===16);
ck("plan source matches create",flags[flags.indexOf("--source")+1]===create.path);
ck("plan scientific timeout60",flags[flags.indexOf("--timeout")+1]==="60");
ck("plan cpu colab qiqian",flags[flags.indexOf("--accelerator")+1]==="cpu"&&flags[flags.indexOf("--provider")+1]==="colab"&&flags[flags.indexOf("--account")+1]==="qiqian");
for(const[k,v]of Object.entries({plan:90,execute:600,inspect:90,collect:300}))ck(k+" management timeout",requests[k].timeout_seconds===v);
ck("collect aggregate/log bound",requests.collect.args[requests.collect.args.indexOf("--max-bytes")+1]==="1114112");
const dp=JSON.parse(load("floor_lp_runner_desktop_process_raw"));
ck("desktop normal process",dp.host==="desktop"&&dp.executable==="/usr/bin/python3");
ck("desktop exact args",JSON.stringify(dp.args)===JSON.stringify(["-I","-B","-u","/home/qian-qi/HeptaRuntimeTasks/ndu-public-history-flow-lp-desktop-20261218-v1.py"]));
ck("desktop outer budgets",dp.timeout_seconds===60&&dp.memory_max_bytes===268435456&&dp.cpu_quota_percent===100&&dp.nice===5);
ck("desktop cwd/key",dp.cwd==="/home/qian-qi/HeptaRuntimeTasks"&&dp.idempotency_key==="ndu-public-history-flow-lp-desktop-root-20261218-v1");
const ex=JSON.parse(load("floor_lp_runner_original_expectations_raw"));
ck("old nine expectation count",ex.length===9);
ck("old table count2101",ex.reduce((n,x)=>n+x.policies,0)===2101);
ck("old six feasible three infeasible",ex.filter(x=>x.feasible>0).length===6&&ex.filter(x=>x.feasible===0).length===3);
ck("unique optimizer comparisons only0,3,7",JSON.stringify(ex.flatMap((r,i)=>r.counts?[i]:[]))==="[0,3,7]");
ck("ten analytic cases total2116",ex.reduce((n,x)=>n+x.policies,0)+15===2116);
ck("full output static capacity",14*65536+2*16384===950272&&950272<1048576);
ck("source bounded self read",H.identity(raw).bytes<262144&&H.identity(desk).bytes<262144);
for(const text of ["budget.deadline = min(budget.deadline, START + 45)","MAX_TOTAL_OUTPUT = 1024**2","FINAL_RESERVE = 32768",'resource.setrlimit(resource.RLIMIT_CPU, (55, 56))','signal.alarm(max(1, int(55 - (time.monotonic() - START))))','need(time.monotonic() < START + 58, "publication/read deadline")']){
 ck("shared source guard: "+text,raw.includes(text)&&desk.includes(text));
}
const inputs=["wrapper","tests","manifest","contract","template","original_fixtures","original_expectations","create","plan","execute","inspect","collect","desktop","desktop_delta","desktop_process"];
const result={schema:"hepta.public-history-flow-lp.runner-static-review-checks.v1",scope:"Only byte/text/JSON checks; no downloaded source execution/import/AST/model/H/ref. Mathematical checks manually reviewed separately.",inputs:inputs.map(key=>({role:key,...H.identity(load("floor_lp_runner_"+key+"_raw"))})),module_identities:mids,checks:check_rows,total:check_rows.length,all_passed:check_rows.every(x=>x.passed),manual_math:{old_policies:2101,new_policies:15,strict_gap_coefficient:"21/400",hamilton_TV_K2:"1/32",hamilton_TV_K5:"3/40",check_calls_expected_complete_path:211,finite_completed_run_guaranteed:false},actual:null};
store("floor_lp_runner_independent_checks",result);store("floor_lp_runner_independent_checks_raw",JSON.stringify(result,null,2)+"\n");
text({total:result.total,all_passed:result.all_passed,inputs:result.inputs});

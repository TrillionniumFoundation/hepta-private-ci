
const H=eval(load("data_hash_helpers_source")), checks=[];
function check(name,ok){checks.push({name,passed:!!ok});if(!ok)throw Error(name);}
function id(raw,pin,label){const q=H.identity(raw);check(label+" bytes",q.bytes===pin.bytes);check(label+" SHA256",q.sha256===pin.sha256);check(label+" Git",q.git_blob===(pin.git_blob||pin.git));return q;}
function replay(old,now,changes,label){let a=old;for(let i=0;i<changes.length;i++){const p=changes[i];check(label+" forward unique "+i,a.split(p.before).length===2);a=a.replace(p.before,p.after);}check(label+" forward bytes",a===now);a=now;for(let i=changes.length-1;i>=0;i--){const p=changes[i];check(label+" reverse unique "+i,a.split(p.after).length===2);a=a.replace(p.after,p.before);}check(label+" reverse bytes",a===old);}
for(const pin of load("lp_v2_expected_files"))id(load("lp_v2_file_"+pin.path),pin,pin.path);
const sd=JSON.parse(load("lp_v2_file_EXACT_SOURCE_DELTA.json"));
for(const d of sd.patches){const old=load("lp_v2_old_"+d.before.git_blob),now=load("lp_v2_file_"+(d.name==="flow"?"public_history_flow_terminal_v2.py":"public_floor_lp_terminal_v2.py"));id(old,d.before,d.name+" old");id(now,d.after,d.name+" new");replay(old,now,d.replacements,d.name);}
const rd=JSON.parse(load("lp_v2_file_EXACT_RUNNER_DELTA.json")),before=[load("floor_lp_runner_tests_raw"),load("floor_lp_runner_wrapper_raw"),load("lp_v2_file_run_terminal_flow_lp_colab_v2.py")],after=[load("lp_v2_file_public_flow_lp_terminal_checks.py"),load("lp_v2_file_run_terminal_flow_lp_colab_v2.py"),load("lp_v2_file_run_terminal_flow_lp_desktop_v2.py")];
rd.files.forEach((d,i)=>{id(before[i],d.before,d.role+" old");id(after[i],d.after,d.role+" new");replay(before[i],after[i],d.changes,d.role);});
function func(raw,name){const start=raw.indexOf("def "+name+"(");check("definition "+name,start>=0);const end=raw.indexOf("\ndef ",start+1);return raw.slice(start,end<0?raw.length:end).trimEnd();}
for(const name of ["_row","matrix_data","_mix","evaluate_probabilities","check_counts","hamilton"])check("unchanged flow "+name,func(load("lp_v2_old_54473a519f35d7b29ead5baf358cbe7ab083e8e1"),name)===func(load("lp_v2_file_public_history_flow_terminal_v2.py"),name));
const wrap=after[1],lines=wrap.split("\n"),moduleLines=lines.slice(lines.indexOf("MODULES = [")+1,lines.indexOf("]"));
const modules=moduleLines.map(l=>{const t=l.trim().replace(/,$/,"");return JSON.parse("["+t.slice(1,-1)+"]");});
const identities=JSON.parse(lines.find(l=>l.startsWith("MODULE_IDENTITIES = ")).slice("MODULE_IDENTITIES = ".length));
check("eight modules",modules.length===8&&identities.length===8);
for(let i=0;i<modules.length;i++){const [name,raw,sha]=modules[i];check("module order "+name,name===identities[i].name);id(raw,identities[i],"embed "+name);check("embedded declared SHA "+name,sha===identities[i].sha256);}
const mf=JSON.parse(load("lp_v2_file_RUNNER_MANIFEST.json"));
check("module manifest identity bytes",JSON.stringify(identities)===JSON.stringify(mf.embedded_modules));
for(const [name,role] of [["FIXTURES_RAW","original_nine_cases"],["EXPECTATIONS_RAW","original_analytic_expectations"],["EXTRA_RAW","separate_strict_51_100"]]){const raw=JSON.parse(lines.find(l=>l.startsWith(name+" = ")).slice(name.length+3));id(raw,mf.embedded_data.find(x=>x.name===role),"embedded data "+name);}
check("original fixture exact",JSON.parse(lines.find(l=>l.startsWith("FIXTURES_RAW = ")).slice(15))===load("floor_lp_runner_original_fixtures_raw"));
for(const [path,source] of [["CREATE_COLAB.json",after[1]],["CREATE_DESKTOP.json",after[2]]]){const r=JSON.parse(load("lp_v2_file_"+path));check(path+" four supported fields",JSON.stringify(Object.keys(r).sort())===JSON.stringify(["data_base64","expected_version","host","path"]));check(path+" absent",r.expected_version==="absent");check(path+" base64 exact",r.data_base64===H.base64(H.utf8(source)));}
const plan=JSON.parse(load("lp_v2_file_PLAN_COLAB.json")), artifacts=plan.args.flatMap((v,i)=>v==="--artifact"?[plan.args[i+1]]:[]);
check("sixteen exact artifact list",JSON.stringify(artifacts)===JSON.stringify(mf.artifacts)&&new Set(artifacts).size===16);
check("remote science 60",plan.args[plan.args.indexOf("--timeout")+1]==="60");
check("create/plan path",JSON.parse(load("lp_v2_file_CREATE_COLAB.json")).path===plan.args[plan.args.indexOf("--source")+1]);
const request=plan.args[plan.args.indexOf("--request-id")+1];
for(const path of ["EXECUTE_COLAB.json","INSPECT_COLAB.json","COLLECT_COLAB.json"]){const r=JSON.parse(load("lp_v2_file_"+path));check("request identity "+path,r.args[r.args.indexOf("--request-id")+1]===request&&r.executable===plan.executable);}
const desk=JSON.parse(load("lp_v2_file_PROCESS_DESKTOP.json"));check("desktop budget",desk.timeout_seconds===60&&desk.memory_max_bytes===268435456&&desk.cpu_quota_percent===100);check("desktop path",desk.args[3]===JSON.parse(load("lp_v2_file_CREATE_DESKTOP.json")).path);
const cap=JSON.parse(load("lp_v2_file_STATIC_OUTPUT_CAPACITY.json"));
check("hard output sum",14*65536+2*16384===950272&&cap.total_output_hard_shape_bytes===950272&&950272<1048576);
check("generic static projection",H.utf8(JSON.stringify(cap.generic_new_component_upper_json)+"\n").length===cap.new_component_serialized_bytes&&cap.generic_upper_bytes===cap.new_component_serialized_bytes+8192+1024&&cap.generic_upper_bytes===43595&&cap.margin_bytes===21941);
check("H2 structural arithmetic",(1+8)+(9*5)===54&&18+45+4===67&&67*(54+49+2*67+1)===15946);
check("shared clock text",wrap.includes("budget.deadline = min(budget.deadline, START + 45)")&&wrap.includes('need(time.monotonic() < START + 58'));
check("full Farkas precedes claim",load("lp_v2_file_public_floor_lp_terminal_v2.py").indexOf('report["full_farkas"] = flow.lift_and_verify_dual')<load("lp_v2_file_public_floor_lp_terminal_v2.py").indexOf("infeasible = True"));
const result={schema:"hepta.terminal-flow-v2-independent-text-data-peer-checks",scope:"pure source bytes, JSON and fixed capacity arithmetic; no candidate parsing/import/AST/solver",source_stage1:"ac5506c32b7d9dd8ca2608659ae0ed3699c17244",source_stage2:"88bf5eb9bd3b7ecd501d4765718b71724be0dcf2",candidate_execution:false,H_actions:0,ref_changes:0,checks,all_passed:checks.every(x=>x.passed),count:checks.length};
store("lp_v2_peer_checks_raw",JSON.stringify(result,null,2)+"\n");text({checks:checks.length,all_passed:result.all_passed});

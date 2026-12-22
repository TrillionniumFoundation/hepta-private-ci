function checkOwnedEncoderNativePreflight(input,I){
"use strict";let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
const fixed={donor:"6b0c2ad09672597c8d361ae12f7b584975eb7ce9",donorRequest:"8eebf5a086aa4edbc655e970f0670663c3ad1ea2",source:"c6f303324128cf686b0fe09945ac46e1f458932c",envelope:"bec65a0b6c279ba1ad3e8ccb991c9fcadc6b1bc4",request:"dbcc153ba688db9e8b0f3b3bd5705f8503caeae8",delta:"dcc45980957a7efb679bb41a020f7babdfad0074",closure:"3277391c60d6e762596e4fb0dfa59ed2295316a2",registration:"fc639633d1a989c85efe9aa3ffb8512f8e4f986a"};
const pins={};for(const[k,sha]of Object.entries(fixed)){pins[k]=I.pinText(input[k]);need(pins[k].git_blob===sha,"complete actual source "+k);}
const obj=s=>JSON.parse(s),canon=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(canon).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}";
const delta=obj(input.delta),env=obj(input.envelope),req=obj(input.request),oldreq=obj(input.donorRequest),closure=obj(input.closure),reg=obj(input.registration);
let s=input.donor;need(delta.edits.length===15,"exact finite change list");
for(const e of delta.edits){need(s.slice(e.offset,e.offset+e.before.length)===e.before,"full forward delta span");s=s.slice(0,e.offset)+e.after+s.slice(e.offset+e.before.length);}
need(s===input.source,"whole after source equal");
for(const e of delta.edits.slice().reverse()){need(s.slice(e.offset,e.offset+e.after.length)===e.after,"full reverse delta span");s=s.slice(0,e.offset)+e.before+s.slice(e.offset+e.after.length);}
need(s===input.donor,"whole donor source recovered");
const line=input.source.split("\n").find(x=>x.startsWith("SPEC = json.loads("));
const spec=JSON.parse(JSON.parse(line.slice("SPEC = json.loads(".length,-1)));
need(spec.schema===env.schema&&env.schema==="hepta.owned-encoder.native-preflight.v1","schema");
need(canon(env.source)===canon(pins.source),"full actual entry pinned");
need(canon(Object.keys(env.files).sort())===canon(Object.keys(spec.new_files).sort())&&Object.keys(env.files).length===13,"complete 13 sources");
for(const[name,row]of Object.entries(env.files)){
 const p=I.pinText(row.content);need(canon(p)===canon(spec.new_files[name]),"full SOURCE declared "+name);
 need(row.bytes===p.bytes&&row.sha256===p.sha256&&row.git_blob===p.git_blob,"full envelope source identity "+name);
 if(closure.sources[name])need(canon(p)===canon(closure.sources[name]),"current closure source "+name);
}
need(env.files["encoder_credit_shard.py"].git_blob==="942b2db68fa698ecd809e2251f349feabe3ab948","frozen driver only compiled");
need(env.files["colab_private_cpu600.py"].git_blob===closure.unchanged_private600.git_blob,"600 module unchanged");
need(canon(spec.copy_plan)===canon(reg.original_sources_to_copy_exactly)&&canon(spec.prospective_roots)===canon(reg.prospective_roots),"three exact new directories and copy originals");
need(spec.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-owned-encoder-native-preflight-v1","fresh isolated preflight root");
const removed=new Set(["args","stdin","idempotency_key"]);
const project=r=>Object.fromEntries(Object.entries(r).filter(([k])=>!removed.has(k)));
need(canon(project(req))===canon(project(oldreq)),"all actual H control limits and interpreter exactly retained");
need(req.args.length===5&&req.args[0]==="-I"&&req.args[1]==="-B"&&req.args[2]==="-c"&&req.args[3]===input.source&&req.args[4]===pins.envelope.sha256,"exact H argv source and complete input hash");
need(req.stdin===input.envelope&&pins.envelope.bytes<=1<<20&&pins.request.bytes<=1<<20,"complete bounded envelope not partial source");
need(req.idempotency_key==="ndu-owned-encoder-native-preflight-v1-"+pins.envelope.sha256.slice(0,24),"single deterministic new key");
need(req.host==="rog"&&req.timeout_seconds===90&&req.memory_max_bytes===512*1024*1024&&req.cpu_quota_percent===100&&req.nice===15,"unchanged actual H finite profile");
function body(source,name){const a=source.indexOf("def "+name+"(");need(a>=0,"function present "+name);const b=source.indexOf("\ndef ",a+1);return source.slice(a,b<0?source.length:b);}
for(const name of ["need","check","pin","canonical","token","read_whole","create","reject","import_path","fixture_evaluation","make_router","make_fixture","postimages"])
 need(body(input.source,name)===body(input.donor,name),"old exact helper "+name);
let oldFunctional=body(input.donor,"run_functional");
oldFunctional=oldFunctional.replace("def run_functional(","def run_existing_functional(").replace('need(base.VERSION == "0.1.10-private-cpu600-v1",','need(base.VERSION == "0.1.11-private-owned-encoder-v1",').replace('and new_resolved[1] == "private-cpu600-encoder-v1",','and new_resolved[1] == "private-owned-encoder-v1",').replace('["releases"]["private-cpu600-encoder-v1"]["runner_sha256"]','["releases"]["private-owned-encoder-v1"]["runner_sha256"]');
need(oldFunctional===body(input.source,"run_existing_functional"),"all former actual old60/private600 tests kept except expected registration metadata");
const production=env.files["remote_runner.py"].content;const ownedMain=production.slice(production.indexOf("def _hepta_owned_main("),production.lastIndexOf('if "_HEPTA_PAYLOAD"'));
need(!ownedMain.includes(".poll(")&&!ownedMain.includes(".wait(")&&ownedMain.includes("os.WEXITED | os.WNOWAIT | os.WNOHANG")&&ownedMain.includes("pid, status = os.waitpid(held.pid, 0)"),"new actual runner sole nonreaping wait design");
need(input.source.includes('for case in ("success", "prep_failure", "handoff_failure", "cancel", "ownership_lost")')&&input.source.includes('os.waitid, os.waitpid, os.killpg = fake_waitid, fake_waitpid, fake_killpg')&&input.source.includes('subprocess.Popen = FakePopen'),"explicit safe synthetic process fixtures not real PID experiment");
need(input.source.includes('subprocess.Popen = original_popen')&&input.source.includes('for name, value in original_os.items(): setattr(os, name, value)'),"fake process primitives always restored");
need(input.source.includes('prep.urllib.request.build_opener = lambda *args: Opener()')&&input.source.includes('prep.urllib.request.build_opener = saved_build'),"actual tiny downloader code with no network");
need(input.source.includes('raw = sys.stdin.buffer.read((1 << 20) + 1)')&&input.source.includes('resource.RLIMIT_CPU, (40, 41)')&&input.source.includes('resource.RLIMIT_AS, (512 << 20, 512 << 20)'),"new metadata cap and original hard scientific-free preflight caps");
need(input.source.includes('os.fsdecode(args[0]) != "lib" or link.name != "lib64"')&&input.source.includes('or ".." in link.parts or not local(link) or not local(link.parent / "lib")'),"only known internal lib64 link fixture admitted");
return{schema:"hepta.owned-encoder.native-preflight-sourcecheck.v1",checks,passed:true,input_pins:pins,source_files:13,new_directory_Python_compiles_expected:68,additional_compile_only_fixture_sources:2,expected_COMPILED_total:70,metadata_bytes:pins.envelope.bytes,request_bytes:pins.request.bytes,source_bytes:pins.source.bytes,original_functional_suite_preserved:true,H_controls_retained:true,source_scope_only:true,actual_native_result:null,formal_registration_changed:false,provider_downloads:0,scientific_calls:0};
}

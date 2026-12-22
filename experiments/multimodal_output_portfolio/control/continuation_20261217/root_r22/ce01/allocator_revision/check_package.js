function checkCe01NativePackage(cfg,request,carrier,pinText){
 let checks=0;const need=(v,m)=>{checks++;if(!v)throw Error(m);};
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const identity=row=>({bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob});
 need(pinText(carrier).git_blob===cfg.carrier_source.git_blob,"carrier pin");
 need(cfg.root==="/home/qian-qi/HeptaRuntimeTasks/ndu-r21-ce01-native-v3"&&carrier.includes('ROOT = Path("'+cfg.root+'")')&&cfg.worker.content.includes('ROOT = Path("'+cfg.root+'")'),"fresh source-fixed root");
 need(carrier.split('"link-arg=-Wl,--threads=1"').length===2&&carrier.includes('"-C", "link-arg=-Wl,--threads=1",'),"one exact lld thread option");
 need(request.args[3]===carrier&&request.args[4]===pinText(request.stdin).sha256,"actual argv/input binding");
 need(same(JSON.parse(request.stdin),cfg),"request full input");
 const match=/"shifts":\s*\[([^\]]*)\]/.exec(request.stdin);
 need(!!match,"raw JSON final shift array");
 const tokens=match[1].split(",").map(x=>x.trim());
 need(tokens.length===4&&tokens.every(x=>/^-?\d+$/.test(x)),"raw JSON integer shift tokens");
 const exact=[1n<<30n,1n<<54n,1n<<55n,-(1n<<55n)];
 need(tokens.every((x,i)=>BigInt(x)===exact[i]),"raw JSON exact shift integers");
 need(pinText(request.stdin).bytes<1048576,"H stdin1MiB cap");
 need(request.host==="rog"&&request.executable==="/usr/bin/python3"&&request.timeout_seconds===210&&request.cpu_quota_percent===100&&request.memory_max_bytes===536870912&&request.nice===15,"fixed H resources");
 need(request.idempotency_key.startsWith("ndu-r21-ce01-native-v4-"),"new stable request identity");
 for(const row of [...cfg.baseline_sources,...cfg.support,...cfg.payloads,cfg.control_test_hook]){
  need(same(pinText(row.content),identity(row)),"source pin "+row.path);
  need(!row.path.startsWith("/")&&!row.path.includes("\\")&&!row.path.split("/").some(x=>x===".."||x===""||x==="."),"relative source path");
 }
 need(same(pinText(cfg.worker.content),identity(cfg.worker)),"worker pin");
 need(cfg.baseline_sources.length===19&&cfg.support.length===5&&cfg.payloads.length===8,"fixed counts");
 const views={};
 for(const arm of ["control","after"]){
  const map=new Map(cfg.baseline_sources.map(x=>[x.path,x]));
  for(const row of cfg.payloads)if(arm==="after"||row.new){
   need(row.new?!map.has(row.path):map.get(row.path).git_blob===row.before.git_blob,"payload preimage "+arm+row.path);
   map.set(row.path,row);
  }
  if(arm==="control")map.set(cfg.control_test_hook.path,cfg.control_test_hook);
  need(map.size===23&&cfg.expected_sources[arm].length===23,"complete source view");
  for(const row of cfg.expected_sources[arm])need(same(identity(row),identity(map.get(row.path))),"expected arm source pin");
  views[arm]=map;
 }
 const hook=cfg.control_test_hook,before=cfg.baseline_sources.find(x=>x.path===hook.path);
 need(hook.content===before.content+cfg.test_hook_suffix,"only test wiring on actual old private module");
 function norm(base,relative){const parts=base.split("/").slice(0,-1);for(const p of relative.split("/")){if(p==="..")parts.pop();else if(p!==".")parts.push(p);}return parts.join("/");}
 const closures={};
 for(const arm of ["control","after"])for(const suite of cfg.rust_suites){
  const seen=new Set(),queue=[suite.source];
  while(queue.length){
   const path=queue.shift();if(seen.has(path))continue;seen.add(path);const row=views[arm].get(path);
   need(!!row,"actual Rust module available "+path);
   need(!/\b(include|include_str|include_bytes|env|option_env)!\s*\(/.test(row.content),"no omitted compile-time file macro");
   let attribute=null;
   for(const line of row.content.split("\n")){
    const a=/^\s*#\[path\s*=\s*"([^"]+)"\]/.exec(line);if(a)attribute=a[1];
    const m=/^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_]\w*)\s*;/.exec(line);
    if(m){queue.push(norm(path,attribute??m[1]+".rs"));attribute=null;}
   }
  }
  closures[arm+"_"+suite.name]=[...seen].sort();
  need(seen.size===(suite.name==="data"?2:18),"exact actual crate closure size");
 }
 need(cfg.rust_tests.length===5&&cfg.rust_tests.filter(x=>x.negative).length===3,"Rust2 positive3 negative");
 need(cfg.python_all_ids.length===5&&new Set(cfg.python_all_ids).size===5,"five exact Python IDs");
 need(cfg.python_plans.old_positive.tests.length===2&&cfg.python_plans.old_negative.tests.length===3&&cfg.python_plans.after.tests.length===5,"Python2 positive3 negative5 after");
 need(same(cfg.shifts,[2**30,2**54,2**55,-(2**55)]),"four finite saved-metric subtests");
 const changedRust=cfg.payloads.filter(x=>x.path.endsWith(".rs")).map(x=>x.path).sort();
 need(changedRust.length===4,"actual just fmt Rust selection");
 need(carrier.indexOf('run_python("after")')<carrier.indexOf('"required_fmt"'),"tests before required fmt");
 need(carrier.includes("os.WNOWAIT")&&carrier.includes('signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL')&&carrier.includes("os.killpg(process.pid, signal.SIGKILL)"),"retained-owned-leader capture");
 need(carrier.includes('report["errors"] == 4')&&carrier.includes('event["exception_message"] == "saved CE mismatch"'),"old feedback errors strictly scoped");
 need(!carrier.includes('"pip"')&&!carrier.includes('"cargo"')&&!carrier.includes('"rustup"'),"no install/Cargo/rustup command tokens");
 return {schema:"hepta.R21.CE01.native-static-check.v4",checks,source_counts:{baseline:19,support:5,payloads:8,control:23,after:23},
  rust_closures:closures,changed_Rust_formatter_paths:changedRust,old_positive_test_methods:4,old_negative_semantic_methods:6,after_test_methods:10,
  expected_old_feedback_subtest_errors:4,H_request_dispatched:false,Python_or_Rust_native_executions:0,
  scope:"Pure JS identity, graph, plan, and source-text consistency checks. Not Python syntax compilation or native execution."};
}

function checkSchema3StageCompatibility(input,I){
 const checks=[];const need=(ok,label)=>{if(!ok)throw Error(label);checks.push(label);};
 const clone=x=>JSON.parse(JSON.stringify(x));
 const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 const sorted=x=>Array.isArray(x)?x.map(sorted):x&&typeof x==="object"?Object.fromEntries(Object.keys(x).sort().map(k=>[k,sorted(x[k])])):x;
 const canonical=x=>JSON.stringify(sorted(x));
 const hash=(domain,x)=>{const s=canonical(x);need([...s].every(c=>c.charCodeAt(0)<128),"ASCII canonical identity "+domain);return I.sha256(I.utf8(domain+"\0"+s));};
 const pin=(name,t,bytes,sha)=>{const p=I.pinText(t);need(p.bytes===bytes&&p.sha256===sha,"whole source "+name);return p;};
 const pins={};
 pins.old_dispatcher=pin("old dispatcher",input.old_dispatcher,25699,"e9b28803bd7a83dcbc9524fb98dbdc5c586c0d9c7f84a8ff9bffe1f3f471dbba");
 pins.current_dispatcher=pin("current dispatcher",input.current_dispatcher,31582,"17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264");
 pins.old_resolver=pin("old resolver",input.old_resolver,9887,"5d9a33d367e2eab7f7bc9f4b448e33c6a7ede04d6a4247f67eabd834f75b97db");
 pins.proposed_resolver=pin("proposed resolver",input.proposed_resolver,10131,"81d0def27e2c95ecf083c17880dd92a4a9b2c817acdf16e7c042adf7967dcba4");
 function body(s,name){const lines=s.split("\n"),a=lines.findIndex(l=>l.startsWith("def "+name+"("));need(a>=0,"function exists "+name);let b=a+1;for(;b<lines.length;b++){const l=lines[b];if(l&&!l.startsWith(" ")&&!l.startsWith("#"))break;}return lines.slice(a,b).join("\n").trimEnd();}
 for(const f of ["_parent","_regular","_read_file","_unique_object","_json_file","_parse","_account","_ledger_runner","_release_map","_routing_map","_identity_digest","_interpreter_target","_verify_release"])
  need(body(input.old_dispatcher,f)===body(input.current_dispatcher,f),"unchanged existing guard "+f);
 let replay=input.old_resolver;
 for(const p of input.substitutions){need(replay.split(p.old).length===2,"unique resolver substitution");replay=replay.replace(p.old,p.new);}
 need(replay===input.proposed_resolver,"only two declared resolver substitutions");
 need(input.proposed_resolver.includes("router._routing_envelope(registry)")&&!input.proposed_resolver.includes("router._routing_map(registry)"),"complete envelope used, no bare unwrap fallback");
 const review=JSON.parse(input.map_review),map=review.map;
 need(review.representation==="Parsed observed native map serialized for review; this wrapper is not the original on-disk byte stream","semantic map provenance boundary");
 const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
 const hex=s=>typeof s==="string"&&/^[0-9a-f]{64}$/.test(s);
 const label=s=>typeof s==="string"&&/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(s);
 const path=s=>typeof s==="string"&&s.startsWith("/")&&s.length<=4096&&!s.includes("\0")&&s.slice(1).split("/").every(p=>p!==""&&p!=="."&&p!=="..");
 const keys=(o,names)=>o&&typeof o==="object"&&!Array.isArray(o)&&same(Object.keys(o).sort(),names.slice().sort());
 const req=["account_launcher.py","hepta_colab.py","remote_runner.py","manage_colab.py","authorize_colab.py","launch_authorization.py"];
 const common=req.filter(x=>x!=="manage_colab.py").concat("resource_profiles.py");
 const fileOK=s=>typeof s==="string"&&!s.startsWith("/")&&!s.includes("\\")&&s.endsWith(".py")&&s.split("/").every(p=>p!==""&&p!=="."&&p!==".."&&p!=="__pycache__")&&s.split("/").at(-1)!==".py";
 const unsigned=o=>Object.fromEntries(Object.entries(o).filter(([k])=>k!=="sha256"));
 const id=(domain,o)=>{const s=canonical(o);assert([...s].every(c=>c.charCodeAt(0)<128),"fixture ASCII identity");return I.sha256(I.utf8(domain+"\0"+s));};
 function validate(m){
  assert(keys(m,["schema","original_routing","observation"])&&m.schema===3,"schema3 envelope");
  const r=m.original_routing,o=m.observation;
  assert(keys(r,["schema","job_registry","control"])&&r.schema===2,"actual retained schema2");
  const jr=r.job_registry,c=r.control;
  assert(keys(jr,["schema","current","releases"])&&jr.schema===1&&typeof jr.current==="string","retained registry shape");
  const releases=jr.releases,names=Object.keys(releases);assert(names.length>=1&&names.length<=16&&names.includes(jr.current),"retained releases");
  const runners={},dirs=new Set();
  for(const name of names){
   const v=releases[name];assert(label(name)&&keys(v,["directory","python","python_sha256","runner_sha256","files"]),"retained release fields");
   assert(path(v.directory)&&path(v.python)&&hex(v.python_sha256),"retained paths");
   const fs=Object.keys(v.files);assert(fs.length>=6&&fs.length<=128&&req.every(x=>fs.includes(x))&&fs.every(x=>fileOK(x)&&hex(v.files[x])),"retained complete file identities");
   assert(v.runner_sha256===v.files["remote_runner.py"]&&!Object.hasOwn(runners,v.runner_sha256)&&!dirs.has(v.directory),"retained runner uniqueness");
   runners[v.runner_sha256]=name;dirs.add(v.directory);
  }
  assert(keys(c,["schema","label","base_job_release","base_job_release_sha256","directory","python","python_sha256","runner_sha256","files","sha256"])&&c.schema==="hepta-colab-control-release-v1","control fields");
  assert(label(c.label)&&!names.includes(c.label)&&c.base_job_release===jr.current,"control base");
  const b=releases[jr.current];
  assert(c.base_job_release_sha256===id("hepta.colab.job-release.v1",b)&&c.python===b.python&&c.python_sha256===b.python_sha256&&c.runner_sha256===b.runner_sha256,"control original identity");
  assert(path(c.directory)&&[...dirs].every(d=>d!==c.directory&&!d.startsWith(c.directory+"/")&&!c.directory.startsWith(d+"/")),"control independent directory");
  const cf=Object.keys(c.files);assert(cf.length>=7&&cf.length<=128&&common.every(x=>cf.includes(x))&&req.every(x=>cf.includes(x))&&cf.every(x=>fileOK(x)&&hex(c.files[x])),"control file inventory");
  assert(common.every(x=>c.files[x]===b.files[x])&&c.sha256===id("hepta.colab.control-closure.v1",unsigned(c)),"control closure identity");
  assert(keys(o,["schema","label","base_job_release","base_job_release_sha256","base_routing_sha256","directory","python","python_sha256","runner_sha256","files","account","job_ids","commands","sha256"])&&o.schema==="hepta-colab-observation-release-v1","observation fields");
  assert(label(o.label)&&!names.includes(o.label)&&o.label!==c.label&&typeof o.base_job_release==="string"&&names.includes(o.base_job_release),"observation base selection");
  const ob=releases[o.base_job_release];
  assert(o.base_routing_sha256===id("hepta.colab.original-routing.v1",r)&&o.base_job_release_sha256===id("hepta.colab.job-release.v1",ob)&&o.python===ob.python&&o.python_sha256===ob.python_sha256&&o.runner_sha256===ob.runner_sha256,"observation retained identity");
  assert(path(o.directory)&&[...dirs,c.directory].every(d=>d!==o.directory&&!d.startsWith(o.directory+"/")&&!o.directory.startsWith(d+"/")),"observation independent directory");
  const of=Object.keys(o.files),bf=Object.keys(ob.files);
  assert(same(of.slice().sort(),bf.slice().sort())&&["hepta_colab.py","remote_runner.py","account_launcher.py","colab_private_protocol.py","stage_phase_receipts.py","resource_profiles.py","stage_upload_diagnostics.py"].every(x=>of.includes(x))&&of.every(x=>hex(o.files[x])),"observation complete inventory");
  assert(o.files["hepta_colab.py"]!==ob.files["hepta_colab.py"]&&of.filter(x=>x!=="hepta_colab.py").every(x=>o.files[x]===ob.files[x]),"only observation adapter may differ");
  assert(label(o.account)&&Array.isArray(o.job_ids)&&o.job_ids.length>=1&&o.job_ids.length<=16&&o.job_ids.every(x=>typeof x==="string"&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/.test(x))&&same(o.job_ids,[...new Set(o.job_ids)].sort())&&same(o.commands,["fetch","read","status"]),"observation fixed scope shape");
  assert(hex(o.sha256)&&o.sha256===id("hepta.colab.observation-closure.v1",unsigned(o)),"observation complete identity");
  return {releases,current:jr.current,runners,control:c,observation:o};
 }
 const v=validate(map);need(true,"actual parsed schema3 all semantic bindings");
 need(v.current==="private-upload-diagnostics-v1","retained current release");
 need(v.control.files["release_dispatcher.py"]===pins.old_dispatcher.sha256,"current control still old schema2 dispatcher");
 need(v.control.files["stage_registered_runner.py"]===pins.old_resolver.sha256,"current control still exact old resolver");
 need(map.original_routing.schema===2&&map.schema===3&&input.old_dispatcher.includes('config.get("schema") != 2'),"old resolver handed incompatible schema3 envelope");
 need(input.current_dispatcher.includes('if args.action == "manage" and control is not None:')&&input.current_dispatcher.includes('selected, reason, release = control["label"], "current_manage_control", control'),"current dispatcher keeps manage on retained control");
 const request=JSON.parse(input.request),out=JSON.parse(input.response);
 const job=request.args[request.args.indexOf("--job-id")+1],account=request.args[0];
 need(job==="58791d8a-55ca-4bbc-b6ae-93944afde691"&&account==="tomas"&&request.args[1]==="manage"&&request.args[2]==="stage-inspect","original unchanged N12 observation request");
 need(JSON.parse(out.stdout.text).error_code==="STAGE_DISPATCH_ROUTING_ENVELOPE_INVALID","actual returned error code matches first guard");
 need(v.observation.account!==account&&!v.observation.job_ids.includes(job)&&!v.observation.commands.includes("stage-inspect"),"N12 cannot consume unrelated observation closure");
 need(v.runners[v.releases["private-upload-diagnostics-v1"].runner_sha256]==="private-upload-diagnostics-v1","N12 retained original runner route preserved");
 need(v.control.files["release_dispatcher.py"]!==pins.current_dispatcher.sha256&&v.control.files["stage_registered_runner.py"]!==pins.proposed_resolver.sha256,"proposed new sources intentionally fail unchanged current closure pins");
 pins.map_review=pin("parsed map review",input.map_review,28808,"a3e2bb434b6b506b637c3152c72da35ff470c76e743b4522164decc5bc129ae9");
 pins.request=pin("actual stage request",input.request,510,"0e2f295b3e9406021980d87d7574391618434970d2bbdabead6fdc10bebd7ceb");
 pins.response=pin("actual stage response",input.response,557,"4279fe857d1bad6894e5f2b2acea99d6a4f8a6c62747435e01e580905c264e85");
 const negative=[];
 const cases=[
 ["unknown wrapper schema",x=>{x.schema=4;}],
 ["extra wrapper field",x=>{x.extra=true;}],
 ["missing observation",x=>{delete x.observation;}],
 ["nested schema3",x=>{x.original_routing.schema=3;}],
 ["execute command inserted",x=>{x.observation.commands.push("run");}],
 ["duplicate observation jobs",x=>{x.observation.job_ids.push(x.observation.job_ids[0]);}],
 ["empty observation account",x=>{x.observation.account="";}],
 ["nonadapter source altered",x=>{x.observation.files["remote_runner.py"]="0".repeat(64);}],
 ["interpreter identity altered",x=>{x.observation.python_sha256="0".repeat(64);}],
 ["retained routing identity altered",x=>{x.observation.base_routing_sha256="0".repeat(64);}],
 ["observation directory aliases control",x=>{x.observation.directory=x.original_routing.control.directory;}],
 ["observation label aliases original",x=>{x.observation.label=x.observation.base_job_release;}],
 ["observation adapter unchanged",x=>{x.observation.files["hepta_colab.py"]=x.original_routing.job_registry.releases[x.observation.base_job_release].files["hepta_colab.py"];}],
 ["unregistered observation source",x=>{x.observation.files["extra.py"]="0".repeat(64);}]
 ];
 for(const [name,mutate]of cases){const m=clone(map);mutate(m);if(m.observation)m.observation.sha256=id("hepta.colab.observation-closure.v1",unsigned(m.observation));let reason=null;try{validate(m);}catch(e){reason=String(e.message);}need(reason!==null,"synthetic malformed map rejects: "+name);negative.push({case:name,static_JS_rejection:reason});}
 return {schema:"hepta.schema3.stage-compatibility.static-check.v1",passed:true,checks:checks.length,check_labels:checks,pins,
 root_cause:"Current outer dispatcher validates schema3 and routes manage to retained control. Its exact old resolver passes the full schema3 map to the old schema2-only _routing_map. The first rejection matches actual stage output.",
 original_job_id:job,current_control_label:v.control.label,observation_account:v.observation.account,observation_job_ids:v.observation.job_ids,observation_commands:v.observation.commands,
 current_map_accepts_proposed_sources:false,
 proposed_pair:{resolver:pins.proposed_resolver,dispatcher:pins.current_dispatcher},
 negative_cases:negative,scope:"Pure JS source identity and actual parsed-map semantic checks; no Python,filesystem,ledger,provider verification or activation. Semantic wrapper is not original disk bytes. Original N12 remains UNKNOWN.",
 H_calls:0,native_runs:0,registry_writes:0,provider_calls:0,old_job_replays:0};
}

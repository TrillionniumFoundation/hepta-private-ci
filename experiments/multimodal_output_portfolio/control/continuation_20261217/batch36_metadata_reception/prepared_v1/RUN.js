/* ROOT-only functions.exec body. Static preparation; author has not executed it.
 * New B36 metadata receiver, not a replay of B35/B34 or the original author JS.
 */
const REPO="TrillionniumFoundation/hepta-private-ci",KEY="b36-git-js-independent-reception-v1";
const INPUT_PIN={"bytes":13413,"sha256":"671fe6ddf1dec7cf016b242012e8ae3e1badb69f55b9e7c21d9b8af8e9075ac2","git_blob":"675204bf15ff54c43c8f712834c3cf7dd4316a41"}; // Concrete B35 v2 normal result and ROOT formal acceptance bound.
if(INPUT_PIN===null)throw Error("B36 template is not dispatchable");
if(load(KEY+":state")!==undefined)throw Error("Existing B36 attempt: reconcile retained state; do not replay");
store(KEY+":state",{phase:"control-admission",receiver_calls:0});
async function get(sha){
 const r=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:REPO,blob_sha:sha});
 if(r.isError===true||typeof r.structuredContent?.content!=="string")throw Error("Complete normal Git text required "+sha);
 return r.structuredContent.content;
}
const inputText=await get(INPUT_PIN.git_blob);
const helper=await get("1fbd35d69d8e24fd9fa5d09de2212a68bf77990a");
const H=new Function(helper+"\nreturn {pinText};")();
function checkPin(text,pin){
 const p=H.pinText(text);
 for(const k of ["bytes","sha256","git_blob"])if(p[k]!==pin[k])throw Error("Complete body pin mismatch "+k);
 return p;
}
checkPin(inputText,INPUT_PIN);
const control=JSON.parse(inputText);
checkPin(helper,control.hash_helper);
const controls=await Promise.allSettled([get(control.adapter_source.git_blob),get(control.dependency_plan.git_blob)]);
for(let i=0;i<controls.length;i++)if(controls[i].status!=="fulfilled")throw Error("Control fetch failed "+i+": "+String(controls[i].reason));
const source=controls[0].value,planText=controls[1].value;
checkPin(source,control.adapter_source);checkPin(planText,control.dependency_plan);
const plan=JSON.parse(planText);
if(control.execution_authority!=="ROOT-only"||control.source_execution_authorized!==false||control.binding_state!=="CONCRETE_B35_FORMAL_ACCEPTANCE_BOUND"||plan.binding_state!==control.binding_state||plan.rows.length!==98||!Number.isSafeInteger(plan.unique_git_objects)||plan.unique_git_objects<=0||plan.unique_git_objects>98||control.transport.dependency_unique_git_objects!==plan.unique_git_objects)throw Error("B36 concrete fixed control contract");
const wanted=new Map(),byPath=new Map();
for(const row of plan.rows){
 if(typeof row.path!=="string"||byPath.has(row.path))throw Error("Unique98 logical dependency paths");
 byPath.set(row.path,row);
 if(wanted.has(row.git_blob)){
  const prior=wanted.get(row.git_blob);
  for(const k of ["bytes","sha256","git_blob"])if(prior[k]!==row[k])throw Error("One immutable object one full pin");
 }else wanted.set(row.git_blob,row);
}
if(wanted.size!==plan.unique_git_objects)throw Error("Exact concrete unique Git objects");
function samePin(a,b){return a&&b&&["bytes","sha256","git_blob"].every(k=>a[k]===b[k]);}
const pairs=new Map(),origins=new Map(),cacheKeys=control.transport.accepted_cache_store_keys;
for(const key of cacheKeys){
 const retained=load(key);
 if(retained===undefined)continue;
 if(!Array.isArray(retained))throw Error("Malformed retained normal transport "+key);
 for(const row of retained){
  const expected=wanted.get(row.pin?.git_blob);
  if(!expected)continue;
  if(!samePin(row.pin,expected)||row.normal_original_full_fetch!==true||row.normal_postimage_full_fetch!==true||typeof row.original_text!=="string"||typeof row.postimage_text!=="string")throw Error("Incomplete retained immutable pair");
  if(pairs.has(expected.git_blob)){
   const previous=pairs.get(expected.git_blob);
   if(previous.original_text!==row.original_text||previous.postimage_text!==row.postimage_text)throw Error("Different complete texts under identical immutable cache pin");
  }else{
   pairs.set(expected.git_blob,{pin:{bytes:expected.bytes,sha256:expected.sha256,git_blob:expected.git_blob},original_text:row.original_text,postimage_text:row.postimage_text,normal_original_full_fetch:true,normal_postimage_full_fetch:true});
   origins.set(expected.git_blob,{kind:"existing",store_key:key});
  }
 }
}
store(KEY+":retained_unique_objects",pairs.size);
const missing=[...wanted.values()].filter(r=>!pairs.has(r.git_blob)),newPairs=[];
let dependencyFetchAttempts=0;
store(KEY+":transport_progress",{phase:"fetch-missing",receiver_calls:0,missing_unique_objects:missing.length,complete_new_unique_objects:0,dependency_fetch_attempts:0});
async function fetchPart(row,label){
 dependencyFetchAttempts++;
 store(KEY+":dependency_fetch_attempts",dependencyFetchAttempts);
 const r=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:REPO,blob_sha:row.git_blob});
 store(KEY+":dependency_fetch:"+row.git_blob+":"+label,r);
 if(r.isError===true||typeof r.structuredContent?.content!=="string")throw Error("Incomplete dependency "+label+" "+row.git_blob);
 return r.structuredContent.content;
}
async function newPair(row){
 const result=await Promise.allSettled([fetchPart(row,"original"),fetchPart(row,"postimage")]);
 const errors=result.flatMap((r,i)=>r.status==="rejected"?[{part:i,reason:String(r.reason)}]:[]);
 if(errors.length)throw Error(JSON.stringify({git_blob:row.git_blob,errors}));
 return {pin:{bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob},original_text:result[0].value,postimage_text:result[1].value,normal_original_full_fetch:true,normal_postimage_full_fetch:true};
}
for(let offset=0;offset<missing.length;offset+=4){
 const batch=missing.slice(offset,offset+4),results=await Promise.allSettled(batch.map(newPair));
 const errors=[];
 for(let i=0;i<results.length;i++){
  const r=results[i];
  if(r.status==="fulfilled"){pairs.set(batch[i].git_blob,r.value);origins.set(batch[i].git_blob,{kind:"new"});newPairs.push(r.value);}
  else errors.push({git_blob:batch[i].git_blob,reason:String(r.reason)});
 }
 store(KEY+":new_complete_pairs",newPairs);
 store(KEY+":transport_progress",{phase:errors.length?"stopped":"fetch-missing",receiver_calls:0,missing_unique_objects:missing.length,complete_new_unique_objects:newPairs.length,dependency_fetch_attempts:dependencyFetchAttempts,errors});
 if(errors.length){store(KEY+":state",{phase:"transport-incomplete",receiver_calls:0,errors,no_automatic_retry:true});throw Error("New transport incomplete; retained partials; receiver not called");}
}
if(pairs.size!==plan.unique_git_objects||newPairs.length!==missing.length||dependencyFetchAttempts!==2*newPairs.length||dependencyFetchAttempts>196)throw Error("Complete fixed transport required");
const files=[],stats={logical_paths:98,unique_git_objects:plan.unique_git_objects,new_complete_git_objects:newPairs.length,new_dependency_Git_fetches:dependencyFetchAttempts,logical_paths_from_existing_cache:0,logical_paths_from_new_transport:0};
for(const row of plan.rows){
 const pair=pairs.get(row.git_blob),origin=origins.get(row.git_blob);
 if(!pair||!origin||!samePin(pair.pin,row))throw Error("Complete object for every logical path");
 files.push({path:row.path,pin:pair.pin,original_text:pair.original_text,postimage_text:pair.postimage_text,normal_original_full_fetch:true,normal_postimage_full_fetch:true});
 stats[origin.kind==="existing"?"logical_paths_from_existing_cache":"logical_paths_from_new_transport"]++;
}
store(KEY+":transport_files",files);store(KEY+":transport_statistics",stats);
async function save(name,text){
 const pin=H.pinText(text),r=await tools.mcp__codex_apps__github_create_blob({repository_full_name:REPO,content:text,encoding:"utf-8"});
 store(KEY+":create:"+name,r);
 if(r.isError===true||r.structuredContent?.sha!==pin.git_blob)throw Error("Normal create failed "+name);
 if(await get(pin.git_blob)!==text)throw Error("Complete normal fullfetch differs "+name);
 const row={name,...pin,normal_create:true,normal_fullfetch_equal:true};
 store(KEY+":saved:"+name,row);return row;
}
const attempt={schema:"hepta.batch36.git-js-ROOT-attempt.v1",execution_attempt_id:control.execution_attempt_id,input:H.pinText(inputText),source:control.adapter_source,
 started_UTC:new Date().toISOString(),receiver_calls_before_start:0,no_automatic_retry:true,ROOT_unique_execution_required:true,
 process_or_H_job:false,original_author_JS_not_replayed:true,prior_formally_accepted:control.prior_formally_accepted,
 transport_statistics:stats,independent_full_original_and_postimage_hashes_required_in_core:true};
const attemptPin=await save("ROOT_ATTEMPT.json",JSON.stringify(attempt,null,2)+"\n");
const pack={schema:"hepta.batch36.git-js-transport.v1",input_text:inputText,input_sha256:INPUT_PIN.sha256,
 adapter_source_text:source,hash_helper_text:helper,dependency_plan_text:planText,files,transport_statistics:stats};
store(KEY+":state",{phase:"receiver_entered",receiver_calls:1,attempt:attemptPin});
const result=new Function("pack",helper+"\n"+source+"\nreturn receiveMetadata(pack);")(pack);
store(KEY+":receiver_result",result);
const saved=[];
for(const output of result.outputs){
 checkPin(output.text,output);
 saved.push(await save(output.name,output.text));store(KEY+":published_prefix",saved);
}
const receipt={schema:"hepta.batch36.git-js-ROOT-original-receipt.v1",normal:result.normal===true,publication_complete:result.publication_complete===true,
 attempt:attemptPin,input:H.pinText(inputText),source:control.adapter_source,prior_formally_accepted:control.prior_formally_accepted,
 independent_checks:result.checks??null,publication_checks:result.publication_checks??null,failure_publication_checks:result.failure_publication_checks??null,
 phase:result.phase??null,last_work_check:result.last_work_check??null,last_read_path:result.last_read_path??null,reason:result.reason??null,publication_error:result.publication_error??null,cache_statistics:result.cache_statistics??null,
 files:saved,receiver_calls:1,source_project_science_H_ref_calls:0,transport_statistics:stats,
 this_receiver_Python_executed:false,original_author_verifier_reexecuted:false,Python_CPU_RLIMIT_observed:false,
 local_materialization_claimed:false,ROOT_final_acceptance_pending:true,B37_executed:false};
const receiptPin=await save("ROOT_RECEIVER_ORIGINAL.json",JSON.stringify(receipt,null,2)+"\n");
store(KEY+":state",{phase:"complete",normal:receipt.normal,receiver_calls:1,receipt:receiptPin});
text({normal:receipt.normal,publication_complete:receipt.publication_complete,receipt:receiptPin,checks:receipt.independent_checks,phase:receipt.phase,reason:receipt.reason,files:saved.length,transport_statistics:stats,ROOT_final_acceptance_pending:true});

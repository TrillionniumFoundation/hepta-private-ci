/* ROOT-only functions.exec body, v3. Prepared, not executed by author.
 * Reuses completed original transport; v3 independently hashes both full strings.
 * Never invokes v1/Python, audited source, project, H, or a ref operation.
 */
const REPO="TrillionniumFoundation/hepta-private-ci",KEY="b34-git-js-independent-reception-v3";
if(load(KEY+":state")!==undefined)throw Error("Existing v3 attempt; reconcile, do not replay");
store(KEY+":state",{phase:"control-admission",receiver_calls:0});
async function get(sha){
 const r=await tools.mcp__codex_apps__github_fetch_blob({repository_full_name:REPO,blob_sha:sha});
 if(r.isError===true||typeof r.structuredContent?.content!=="string")throw Error("No complete normal Git body "+sha);
 return r.structuredContent.content;
}
const inputText=await get("f616904b827d6672ef78133127c227f8fdc2fef6");
const control=JSON.parse(inputText);
const helper=await get("1fbd35d69d8e24fd9fa5d09de2212a68bf77990a");
const H=new Function(helper+"\nreturn {pinText};")();
function checkPin(text,pin){const p=H.pinText(text);for(const k of ["bytes","sha256","git_blob"])if(p[k]!==pin[k])throw Error("Complete body pin mismatch "+k);return p;}
checkPin(inputText,{"bytes":8404,"sha256":"48c0b470b47f15ca4958c7a637c374ca469fabb985ac651e9d6a92b48bfdc96c","git_blob":"f616904b827d6672ef78133127c227f8fdc2fef6"});
checkPin(helper,control.hash_helper);
const source=await get(control.adapter_source.git_blob),planText=await get(control.dependency_plan.git_blob),priorFailureText=await get(control.prior_failure.git_blob);
checkPin(source,control.adapter_source);checkPin(planText,control.dependency_plan);checkPin(priorFailureText,control.prior_failure);
const priorV2ReceiptText=await get(control.prior_v2_receipt.git_blob),priorV2FailureText=await get(control.prior_v2_failure.git_blob);
checkPin(priorV2ReceiptText,control.prior_v2_receipt);checkPin(priorV2FailureText,control.prior_v2_failure);
const priorV2Receipt=JSON.parse(priorV2ReceiptText);
if(priorV2Receipt.normal!==false||priorV2Receipt.publication_complete!==true||priorV2Receipt.receiver_calls!==1||priorV2Receipt.old_Python_receiver_executed!==false||priorV2Receipt.files.length!==1)throw Error("Preserved actual v2 failed receipt");
for(const k of ["bytes","sha256","git_blob"])if(priorV2Receipt.files[0][k]!==control.prior_v2_failure[k])throw Error("Preserved v2 failure-detail binding");
const priorFailure=JSON.parse(priorFailureText);
if(priorFailure.normal!==false||priorFailure.receiver_calls!==1||priorFailure.old_Python_receiver_executed!==false)throw Error("Preserved v1 failed receipt");
const plan=JSON.parse(planText),retained=load(control.transport.source_store_key);
if(plan.rows.length!==101||!Array.isArray(retained)||retained.length!==101)throw Error("Completed original101 transport cache required; no implicit fetch or replay");
const byPath=new Map(),files=[];
for(const row of retained){
 if(typeof row.path!=="string"||byPath.has(row.path))throw Error("Exact unique retained paths");
 byPath.set(row.path,row);
}
for(const row of plan.rows){
 const cached=byPath.get(row.path);
 if(!cached||typeof cached.original_text!=="string"||typeof cached.postimage_text!=="string"||cached.normal_original_full_fetch!==true||cached.normal_postimage_full_fetch!==true)throw Error("Two complete retained normal Git reads required");
 for(const k of ["bytes","sha256","git_blob"])if(cached.pin?.[k]!==row[k])throw Error("Retained expected identity mismatch "+row.path);
 files.push({path:row.path,pin:{bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob},original_text:cached.original_text,postimage_text:cached.postimage_text,normal_original_full_fetch:true,normal_postimage_full_fetch:true});
}
if(byPath.size!==101)throw Error("Exact retained closure");
store(KEY+":transport_files",files);
async function save(name,text){
 const pin=H.pinText(text);
 const r=await tools.mcp__codex_apps__github_create_blob({repository_full_name:REPO,content:text,encoding:"utf-8"});
 if(r.isError===true||r.structuredContent?.sha!==pin.git_blob)throw Error("Normal create failed "+name);
 if(await get(pin.git_blob)!==text)throw Error("Normal fullfetch differs "+name);
 const row={name,...pin,normal_create:true,normal_fullfetch_equal:true};
 store(KEY+":saved:"+name,row);return row;
}
const attempt={schema:"hepta.batch34.git-js-ROOT-attempt.v3",execution_attempt_id:control.execution_attempt_id,input:H.pinText(inputText),source:control.adapter_source,
 started_UTC:new Date().toISOString(),receiver_calls_before_start:0,no_automatic_retry:true,ROOT_unique_execution_required:true,process_or_H_job:false,old_Python_not_replayed:true,
 prior_failed_receipt:control.prior_failure,prior_v2_failed_receipt:control.prior_v2_receipt,prior_v2_failure_detail:control.prior_v2_failure,prior_attempt:priorFailure.attempt,retained_transport_source_key:control.transport.source_store_key,retained_paths:files.length,new_dependency_Git_fetches:0,
 independent_full_original_and_postimage_hashes_required_in_core:true};
const attemptPin=await save("ROOT_ATTEMPT.json",JSON.stringify(attempt,null,2)+"\n");
const pack={schema:"hepta.batch34.git-js-transport.v3",input_text:inputText,input_sha256:"48c0b470b47f15ca4958c7a637c374ca469fabb985ac651e9d6a92b48bfdc96c",
 adapter_source_text:source,hash_helper_text:helper,dependency_plan_text:planText,prior_failure_text:priorFailureText,prior_v2_receipt_text:priorV2ReceiptText,prior_v2_failure_text:priorV2FailureText,files};
store(KEY+":state",{phase:"receiver_entered",receiver_calls:1,attempt:attemptPin});
const result=new Function("pack",helper+"\n"+source+"\nreturn receiveMetadata(pack);")(pack);
store(KEY+":receiver_result",result);
const saved=[];
for(const output of result.outputs){
 checkPin(output.text,output);
 saved.push(await save(output.name,output.text));
 store(KEY+":published_prefix",saved);
}
const receipt={schema:"hepta.batch34.git-js-ROOT-original-receipt.v3",normal:result.normal===true,publication_complete:result.publication_complete===true,
 attempt:attemptPin,input:H.pinText(inputText),source:control.adapter_source,prior_failed_receipt:control.prior_failure,prior_v2_failed_receipt:control.prior_v2_receipt,prior_v2_failure_detail:control.prior_v2_failure,
 independent_checks:result.checks??null,publication_checks:result.publication_checks??null,failure_publication_checks:result.failure_publication_checks??null,
 phase:result.phase??null,last_work_check:result.last_work_check??null,last_read_path:result.last_read_path??null,reason:result.reason??null,publication_error:result.publication_error??null,cache_statistics:result.cache_statistics??null,
 files:saved,receiver_calls:1,source_project_science_H_ref_calls:0,new_dependency_Git_fetches:0,retained_complete_dependency_Git_fetches:202,
 old_Python_receiver_executed:false,old_Python_CPU_RLIMIT_observed:false,local_materialization_claimed:false,ROOT_final_acceptance_pending:true};
const receiptPin=await save("ROOT_RECEIVER_ORIGINAL.json",JSON.stringify(receipt,null,2)+"\n");
store(KEY+":state",{phase:"complete",normal:receipt.normal,receiver_calls:1,receipt:receiptPin});
text({normal:receipt.normal,publication_complete:receipt.publication_complete,receipt:receiptPin,checks:receipt.independent_checks,phase:receipt.phase,reason:receipt.reason,files:saved.length,ROOT_final_acceptance_pending:true});

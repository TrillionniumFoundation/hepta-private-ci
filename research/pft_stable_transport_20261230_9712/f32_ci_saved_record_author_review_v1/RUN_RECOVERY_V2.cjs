"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const root=__dirname,out=path.join(root,"attempt_2");
fs.mkdirSync(out,{recursive:true});
function writeNew(name,text){const fd=fs.openSync(path.join(out,name),"wx",0o600);try{fs.writeFileSync(fd,text);fs.fsyncSync(fd);}finally{fs.closeSync(fd);}}
function digest(s){return crypto.createHash("sha256").update(s).digest("hex");}
writeNew("ENTERED_V2.json",JSON.stringify({attempt:2,kind:"saved-record-metadata-recovery",calls_planned:1,original_scientific_code_invocations:0})+"\n");
const started=process.hrtime.bigint();let result,invoked=0;
try{
  const source=fs.readFileSync(path.join(root,"review_saved_records_v1.js"),"utf8");
  const manifestText=fs.readFileSync(path.join(root,"REVIEW_INPUTS_V1.json"),"utf8");
  if(digest(source)!=="9e9cbac08dc3a91f56f8d31488a768407efe6b1138a6109cbbd5e8f314879a6f"||
     digest(manifestText)!=="9d429c9662c7f90ebf5101d7fe8db85438f8b5dad4b6d79704e07859bae4f8d4")throw Error("FROZEN_REVIEW_SOURCE_IDENTITY");
  const text=fs.readFileSync(path.join(root,"RECOVERY_INPUT_TEXTS_V2.json"),"utf8");
  if(Buffer.byteLength(text)>4194304)throw Error("SERIALIZED_INPUT_CAP");
  const inputs=JSON.parse(text),manifest=JSON.parse(manifestText);
  const fn=Function(source+"\nreturn reviewSavedF32CIRecordsV1;")();
  invoked=1;result=fn(inputs,manifest);
}catch(e){result={schema:"pft.f32-ci.saved-record-author-review.v1",status:"not_established",boundary_exception:{name:String(e.name).slice(0,64),message:String(e.message).slice(0,256)}};}
const resultText=JSON.stringify(result,null,2)+"\n";
writeNew("REVIEW_RESULT_V2.json",resultText);
const usage=process.resourceUsage();
const receipt={schema:"pft.f32-ci.saved-review-recovery-execution.v2",attempt:2,original_attempt:"PARTIAL_RECORD; full 81,619 B JSON lost in functions reset",reviewer_calls:invoked,status:result.status,result:{bytes:Buffer.byteLength(resultText),sha256:digest(resultText)},checks:result.checks?.length??null,passed:result.checks_passed??null,failed:result.checks_failed??null,source_sha256:"9e9cbac08dc3a91f56f8d31488a768407efe6b1138a6109cbbd5e8f314879a6f",node:process.version,elapsed_seconds_to_receipt:Number(process.hrtime.bigint()-started)/1e9,process_user_cpu_microseconds_to_receipt:usage.userCPUTime,process_system_cpu_microseconds_to_receipt:usage.systemCPUTime,max_rss_kib_to_receipt:usage.maxRSS,cost_cutoff:"after fsync of complete result, before receipt serialization/write, stdout and Node exit; not whole-workflow cost",new_rust_cargo_ci_model_or_original_test_invocations:0};
writeNew("REVIEW_EXECUTION_V2.json",JSON.stringify(receipt,null,2)+"\n");
process.stdout.write(JSON.stringify(receipt)+"\n");
process.exitCode=result.status==="completed_passed"?0:2;

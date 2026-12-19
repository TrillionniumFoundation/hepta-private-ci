const checks=[];
const need=(name,ok)=>{checks.push({check:name,passed:!!ok});if(!ok)throw Error(name);};
const phase=JSON.parse(load("phase6_stdout").structuredContent.content);
const terminal=JSON.parse(load("phase6_status").structuredContent.content);
const plan=load("extent_plan"), selected=plan.phases.find(x=>x.phase_index===6);
need("normal H phase6 terminal",terminal.job_id==="1a28aaf3e9a-774e-63c3"&&terminal.state==="succeeded"&&terminal.exit_code===0&&terminal.output_complete&&terminal.output_durable&&terminal.terminal_publication_confirmed&&!terminal.timed_out&&!terminal.cancelled);
need("stdout full declared bytes",terminal.log_bytes.stdout.stored===40708&&terminal.log_bytes.stdout.seen===40708&&!terminal.log_truncated.stdout);
need("phase6 exact planned IDs",JSON.stringify(phase.requested_extent_ids)===JSON.stringify(selected.extent_ids)&&JSON.stringify(phase.successful_extent_ids)===JSON.stringify(selected.extent_ids));
need("phase6 actual totals",phase.complete&&phase.exit_code===0&&phase.phase_index===6&&phase.transfers.length===16&&phase.written_payload_bytes===134217728&&phase.requested_body_bytes===selected.body_bytes);
need("phase6 source and unchanged metadata",phase.source.sha256==="ab33cbccf1e908490afb08ef9d9ecf2b65c9ab50a39bf13a777bfbbaf8768bec"&&phase.plan.sha256==="652f73071d5ccbef7c25dfeb73d7b272796e3e37f4c48a56163f2c3fb1c59a92"&&phase.prefix_receipt.sha256==="985d09aa489dcc983d0dffb9381b0a10300efd736878f00bd3e78fe91d0d6fe9"&&phase.source_helper_prefix_receipt_unchanged);
for(const row of phase.transfers){
 const spec=plan.extents.find(x=>x.id===row.id),response=row.responses[row.responses.length-1];
 need(row.id+" exact canonical spec",Object.keys(spec).every(k=>JSON.stringify(row[k])===JSON.stringify(spec[k])));
 need(row.id+" complete length",row.complete&&row.attempted&&row.response_admitted&&row.partial_identity_verified&&row.written_bytes===8388608&&row.response_read_bytes===8388608);
 need(row.id+" HTTP206 range",response.status===206&&JSON.stringify(response.headers["Content-Range"])===JSON.stringify(["bytes "+spec.first+"-"+spec.last+"/"+row.total_bytes]));
 need(row.id+" exact strong validator",row.request_headers["If-Match"]==='"47a68c5b4bb3b43eb611ba512b8a0830e80ce08dfddedd5ba391a4835cbb9abd"'&&JSON.stringify(response.headers.ETag)===JSON.stringify([row.request_headers["If-Match"]]));
 need(row.id+" actual disk identity link",row.disk_identity.bytes===8388608&&row.disk_identity.sha256===row.written_prefix_sha256&&row.retained_path==="extents/"+row.id+".extent");
}
const req=JSON.parse(load("e052_PROCESS.json").structuredContent.content);
need("recovery exact frozen stdin",req.stdin===load("e052_BINDING.json").structuredContent.content);
const b=JSON.parse(req.stdin);
need("recovery old failed raw preserved",b.failed_status_original===load("phase4_status").structuredContent.content);
need("recovery limits and unique stable key",req.idempotency_key==="ndu-fixed-input-e052-recovery-root-20261218-v1"&&req.timeout_seconds===900&&req.memory_max_bytes===1073741824&&req.cpu_quota_percent===100&&req.nice===5);
const staged=JSON.parse(load("e052_binary_write_reconciled").content[0].text);
need("normal create-only source actual placement",staged.sha256==="d609a9a90348012d403f1e64dc832f6085949845c7f98ccb2bb29102a4c5be70"&&staged.written===10491&&staged.size===10491);
store("e052_root_dispatch_checks",{schema:"hepta.fixed-inputs.root-dispatch-original-text-check.v1",checks,checks_count:checks.length,passed:true,cryptographic_rehash_by_this_reader:false,remote_payload_reread_by_this_reader:false,large_stat_and_request_fingerprint_values_not_compared_as_JS_numbers:true,raw_originals_retained:true,candidate_execution_by_this_reader:false});

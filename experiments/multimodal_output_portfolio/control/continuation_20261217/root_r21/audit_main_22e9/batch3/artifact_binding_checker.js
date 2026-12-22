function checkAuditBatch3(read, pinText, parseLiteral, applyPatch, rows, bodyDiffs) {
 let checks=0;const need=(yes,label)=>{checks++;if(!yes)throw Error(label);};
 const canon=x=>x===null||typeof x!=="object"?JSON.stringify(x):Array.isArray(x)?"["+x.map(canon).join(",")+"]":"{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canon(x[k])).join(",")+"}";
 const same=(a,b)=>canon(a)===canon(b), pins={};
 const sourceText=sha=>{const s=read(sha),p=pinText(s);need(p.git_blob===sha,"normal blob identity "+sha);pins[sha]=p;return s;};
 need(rows.length===44&&new Set(rows.map(x=>x.path)).size===44,"44 unique reviewed paths");
 for(const row of rows){const s=sourceText(row.git_blob);need(pinText(s).bytes===row.bytes,"reviewed bytes "+row.path);}
 const manifest=JSON.parse(sourceText("bc54a7e6ec341323578d206a5a545d19ecfc9ca5"));
 need(manifest.commit==="297c24db4b63c09a78d3552ac5f90865eaf95c9a"&&manifest.files.length===558,"fixed full source manifest");
 const paths=new Set();
 for(const f of manifest.files){
  need(typeof f.path==="string"&&!f.path.startsWith("/")&&!f.path.includes("\\")&&!f.path.split("/").some(x=>x===".."||x===""||x==="."),"source path");
  need(!paths.has(f.path),"source manifest unique path");paths.add(f.path);
  need(/^[0-9a-f]{40}$/.test(f.sha)&&Number.isSafeInteger(f.size)&&f.size>=0,"source leaf identity");
 }
 const records=[
  ["cuda","f0ff6a716272b65b69496127e9291442961229d9","51144107d861e9f915a226ddb2d943ab87afdf1b","30367e8b6dd793bd93a36930da96aaa1e450ee54"],
  ["cpu","c24637c3f164d1d6ab9d58b2c49a06a441ffa0f8","84956df001310f3e88718b7b41a3fa161624e3cd","88b63a2f9ebe92c01e6f589d6866b7de8209d0c3"],
  ["reduced","e7582e97b738672cb58b6570e1f0fcac1423f4b2","c4954354fcc63b1741dc6b88e1573189a078e64b","82749b50c8f0a18b293a196a66ed01a56aa9f92d"]
 ];
 let wsp=null;const generated=[];
 for(const [label,scriptSha,bodySha,protocolSha] of records){
  const script=sourceText(scriptSha),body=sourceText(bodySha),protocol=JSON.parse(sourceText(protocolSha));
  need(script.endsWith(body),"whole generated body "+label);
  const lines=script.slice(0,script.length-body.length).split("\n").filter(x=>x.trim()&&!x.startsWith("#"));
  need(lines.length===3,"only three data assignments before body "+label);
  const vals={};for(const line of lines){const m=/^(FROZEN|SOURCE_MANIFEST|WSP_PATCH) = (.*)$/.exec(line);need(!!m&&!Object.hasOwn(vals,m[1]),"literal-only prefix");vals[m[1]]=parseLiteral(m[2]);}
  need(same(vals.SOURCE_MANIFEST,manifest),"full 558-source embed "+label);
  need(same(vals.FROZEN,protocol),"entire actual protocol "+label);
  if(wsp===null)wsp=vals.WSP_PATCH;else need(same(vals.WSP_PATCH,wsp),"same original WSP edit "+label);
  need(vals.FROZEN.families.length===4&&vals.FROZEN.optimizer.full_batch_rows===65,"fixed actual four-family scope");
  generated.push({label,script:scriptSha,body:bodySha,protocol:protocolSha,protocol_exact:true,manifest_exact:true});
 }
 need(wsp.n_changed===257&&wsp.changed_tensors.length===3,"fixed three-tensor support");
 let total=0;for(const t of wsp.changed_tensors){
  need(t.dtype==="float32"&&t.indices.length===t.before_values.length&&t.indices.length===t.after_values.length,"sparse actual values");
  need(t.before_hex.length===t.indices.length*8&&t.after_hex.length===t.indices.length*8,"float32 hex length");
  need(/^[0-9a-f]*$/.test(t.before_hex)&&/^[0-9a-f]*$/.test(t.after_hex),"raw word hex");
  const size=t.shape.reduce((a,b)=>a*b,1);let previous=-1;
  for(const i of t.indices){need(Number.isSafeInteger(i)&&i>previous&&i<size,"ordered support index");previous=i;}
  total+=t.indices.length;
 }need(total===257,"support total");
 const prefix="research/wsp_scan_backprop_comparison_20261221_a467/upstream/";
 for(const row of rows.filter(x=>x.path.startsWith(prefix))){const f=manifest.files.find(x=>x.path===row.path.slice(prefix.length));need(!!f&&f.sha===row.git_blob&&f.size===row.bytes,"actual vendored source matches full manifest");}
 need(bodyDiffs.length===2,"two complete body diffs");
 need(applyPatch(read(records[0][2]),bodyDiffs[0].s)===read(records[1][2]),"CUDA to CPU exact diff");
 need(applyPatch(read(records[1][2]),bodyDiffs[1].s)===read(records[2][2]),"CPU to reduced exact diff");
 const corePairs=[
  ["2de85745b270bcd551fba84bd5223b747fe0a4a1","40969ce46faacd63d32bf55a5b4c69d0b23d62e5",38],
  ["bd1b5f30540f9519375053ba02ba3ccb82d80b03","08bfee7a527e8e4ff548ab1e71b5e9a3693ceb0d",33],
  ["1b47d452c48e7304b43af4ccae45bd2d6e859597","6ff10cd13c8e1fe6a76aafc0b80f960ee7ae3da2",28]
 ],coreBindings=[];
 for(const [coreSha,receiptSha,ops] of corePairs){
  const raw=sourceText(coreSha),core=JSON.parse(raw),receipt=JSON.parse(sourceText(receiptSha));
  need(core.functions[0].blocks.reduce((n,b)=>n+b.ops.length,0)===ops,"actual Core operation count");
  need(receipt.proof_binding.subject.base_program.sha256===pinText(raw).sha256,"submitted exact source bytes");
  need(receipt.outcome==="unknown"&&receipt.proof_binding.status==="unknown"&&receipt.validation.complete===false,"UNKNOWN preserved");
  need(receipt.validation.obligations.length===5&&same(receipt.validation.obligations.map(x=>x.result),["sat","unsat","unsat","unsat","unknown"]),"all required proof outcomes");
  coreBindings.push({core:coreSha,receipt:receiptSha,source_bytes_bound:true,final_proof:"unknown",runtime_qualified:false});
 }
 const train=JSON.parse(sourceText("e1ab7117a7921f94380866a0c613e2e8aca3891f")),score=JSON.parse(sourceText("70bbe1140486425698b5bcbda1283be1d2a9a1be"));
 need(train.completed===false&&train.exception_type==="TimeoutError"&&train.last_phase==="final_score/base","actual incomplete training event");
 for(const k of ["backward_started","backward_completed","optimizer_steps_started","optimizer_steps_completed"])need(train.counts[k]===80,"actual eighty "+k);
 need(Object.values(train.counts.torch_forwards).reduce((n,x)=>n+x.calls,0)===90,"actual ninety complete Torch forwards");
 need(!Object.hasOwn(train.counts.numpy_forwards,"final_score/base")&&train.counts.numpy_forward_attempts["final_score/base"].calls===1,"incomplete base scoring retained");
 need(score.completed===true&&score.counts.forward_completed===15&&score.counts.rows_completed===3568&&score.counts.base_forward_calls===0&&score.counts.optimizer_steps===0,"actual once-only child scoring");
 need(score.readout.new.n===2568&&score.readout.old.n===1000&&score.readout.joint_points===0,"finite zero exact-match gain");
 return {schema:"hepta.R21.audit-batch3-artifact-check.v1",checks,artifact_pins:pins,generated_source_bindings:generated,core_input_bindings:coreBindings,reviewed_paths:44,new_source_semantic_credit:35,templates_semantically_reviewed:2,CoreJSON_semantically_reviewed:4,saved_status_or_result_artifacts_reviewed:3,native_executions_by_this_checker:0,scope:"Identity/structure/configuration/saved-evidence consistency in pure JavaScript. No Python/Rust/model/VM/solver execution; not a substitute for independent native qualification."};
}

function reviewStageFailure(raw,errorRaw,callerPin,pinText) {
  const checks=[],need=(name,value)=>{checks.push({name,pass:!!value});if(!value)throw Error(name);};
  const stable=v=>v===null||typeof v!=="object"?JSON.stringify(v):
    Array.isArray(v)?"["+v.map(stable).join(",")+"]":
      "{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+stable(v[k])).join(",")+"}";
  function lossless(line) {
    let replacement=line;
    for(const field of ["observed_wall_ns","observed_monotonic_ns"]) {
      const re=new RegExp('"'+field+'":([0-9]+)',"g"), m=[...replacement.matchAll(re)];
      need("one exact integer "+field,m.length===1);
      replacement=replacement.replace(re,'"'+field+'":"$1"');
    }
    const obj=JSON.parse(replacement);
    const restore=x=>{
      let text=stable(x);
      for(const field of ["observed_wall_ns","observed_monotonic_ns"])
        text=text.replace(new RegExp('"'+field+'":"([0-9]+)"'),'"'+field+'":$1');
      return text;
    };
    need("canonical whole record without Number-rounded timestamps",restore(obj)===line);
    return {obj,restore};
  }
  need("whole phase bound and LF",pinText(raw).bytes<=262144&&raw.endsWith("\n"));
  const lines=raw.slice(0,-1).split("\n"),rows=[],entered=new Map(),finished=new Set();
  need("32 original complete rows",lines.length===32&&lines.length<=128);
  let previous="0".repeat(64),binding=null;
  const rowKeys=["schema","binding","sequence","phase","transition","enter_sha256","details",
    "observed_wall_ns","observed_monotonic_ns","previous_sha256","record_sha256"].sort();
  for(let i=0;i<lines.length;i++) {
    const {obj:r,restore}=lossless(lines[i]);
    need("record "+(i+1)+" exact fields",stable(Object.keys(r).sort())===stable(rowKeys));
    need("record "+(i+1)+" source schema",r.schema==="hepta-colab-stage-receipts-v1");
    need("record "+(i+1)+" sequence and chain",r.sequence===i+1&&r.previous_sha256===previous);
    if(i===0)binding=r.binding;
    need("record "+(i+1)+" unchanged complete binding",stable(r.binding)===stable(binding));
    const unsigned={...r};delete unsigned.record_sha256;
    need("record "+(i+1)+" exact functional digest",pinText(restore(unsigned)).sha256===r.record_sha256);
    if(r.transition==="ENTER") {
      need("record "+(i+1)+" fresh enter",r.enter_sha256===null&&!entered.has(r.record_sha256));
      entered.set(r.record_sha256,r.phase);
    } else if(r.transition==="RETURN"||r.transition==="RAISE") {
      need("record "+(i+1)+" one matching finish",
        entered.get(r.enter_sha256)===r.phase&&!finished.has(r.enter_sha256));
      finished.add(r.enter_sha256);
    } else need("record "+(i+1)+" explicit observation",r.transition==="OBSERVED"&&r.enter_sha256===null);
    if(r.transition==="RAISE"||r.phase==="refresh_error_observed") {
      need("record "+(i+1)+" typed error only",
        stable(Object.keys(r.details))===stable(["error"])&&
        stable(Object.keys(r.details.error).sort())===stable(["class","module"])&&
        Object.values(r.details.error).every(x=>typeof x==="string"&&/^[A-Za-z_][A-Za-z0-9_.]{0,127}$/.test(x)));
    } else if(r.phase==="local_dispatch_claimed")
      need("record "+(i+1)+" one original submit",stable(r.details)==='{"submit_attempts":1}');
    else need("record "+(i+1)+" empty call details",stable(r.details)==="{}");
    previous=r.record_sha256;rows.push(r);
  }
  need("all entered calls closed exactly once",entered.size===finished.size&&[...entered.keys()].every(k=>finished.has(k)));
  const prefix=[["provider_open","ENTER"],["provider_open","RETURN"],["local_dispatch_claimed","OBSERVED"],
    ["claim_absence_check","ENTER"],["claim_absence_check","RETURN"],["prepare_execute","ENTER"],
    ["prepare_execute","RETURN"],["prepare_disconnect","ENTER"],["prepare_disconnect","RETURN"],
    ["claim_verify","ENTER"],["claim_verify","RETURN"],["local_archive_verify","ENTER"],
    ["local_archive_verify","RETURN"],["archive_upload","ENTER"],["upload_claim_verify","ENTER"],
    ["upload_claim_verify","RETURN"],["archive_absence_check","ENTER"],["archive_absence_check","RETURN"],
    ["archive_put","ENTER"],["archive_put","RAISE"],["archive_upload","RAISE"],
    ["refresh_error_observed","OBSERVED"],["provider_disconnect","ENTER"],["provider_disconnect","RETURN"]];
  const suffix=[["provider_open","ENTER"],["provider_open","RETURN"],
    ["provider_disconnect","ENTER"],["provider_disconnect","RETURN"]];
  const expected=prefix.concat(suffix,suffix);
  need("complete exact supported failure prefix and two observation-only tails",
    stable(rows.map(r=>[r.phase,r.transition]))===stable(expected));
  need("nested upload same actual failure",stable(rows[19].details)===stable(rows[20].details));
  need("source-bound N12 caller",binding.code_sha256===callerPin.sha256);
  need("supported whole diagnostics ABI",
    binding.capture_policy.adapter_source_sha256==="ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d"&&
    binding.capture_policy.sink_source_sha256==="0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4"&&
    binding.runner_sha256==="e4d0b7b95735c95ee621e5ff6f69918199dd24bb688cc7f939734fe5efb1d34f"&&
    binding.private_protocol_sha256==="c0b0e80b5441697b507425872ba8c7ca3fc1e0751b1f682f13ffc44458a38aae");
  const er=lossless(errorRaw.trimEnd()).obj;
  need("typed upload diagnostic same whole binding",stable(er.binding)===stable(binding));
  need("typed original first1MiB PUT",er.operation==="archive_put"&&er.method==="PUT"&&
    er.chunk.offset===0&&er.chunk.marker===1&&er.chunk.bytes===1048576);
  need("typed unconfirmed effect is not retry authority",er.remote_effect_outcome==="unknown"&&
    er.retry_authorized===false&&er.scientific_dispatch_authorized===false);
  need("typed exact three exception nodes",stable(er.error.nodes.map(x=>[x.module,x.class]))===
    stable([["requests.exceptions","ConnectionError"],["urllib3.exceptions","ProtocolError"],["builtins","TimeoutError"]]));
  need("no actual science-wrapper event",rows.every(r=>r.phase!=="science_wrapper_execute"&&
    r.phase!=="child_process_created_observed"&&r.phase!=="terminal_receipt_verified"));
  return {schema:"N12.independent-original-upload-failure-chain-check.v1",
    scope:"Pure JS functional byte/JSON/hash/phase verification; no provider, Python, H, replay, dispatch or ledger mutation",
    phase_pin:pinText(raw),typed_error_pin:pinText(errorRaw),caller:callerPin,
    checks:checks.length,all_passed:true,rows:rows.length,entered:entered.size,finished:finished.size,
    job_id:binding.identity.job_id,code_sha256:binding.code_sha256,
    payload_sha256:binding.payload_sha256,private_contract_sha256:binding.private_contract_sha256,
    profile_sha256:binding.profile_sha256,last_record_sha256:previous,
    first_put_error:rows[19].details.error,refresh_error:rows[21].details.error,
    archive:er.archive,chunk:er.chunk,first_row_wall_ns:rows[0].observed_wall_ns,
    final_row_wall_ns:rows[rows.length-1].observed_wall_ns,
    complete_original_ledger_payload_reconstruction_performed:false,
    original_worker_proc_observed_by_reviewer:false,
    original_supported_failure_prefix_matches:true,
    remote_partial_upload_or_endpoint_absence_proven:false,
    continuation_or_release_authorized:false,rows_review:checks};
}
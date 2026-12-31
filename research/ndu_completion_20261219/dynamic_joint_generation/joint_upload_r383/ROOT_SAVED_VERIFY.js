function verifySavedJointUpload(files,sha256){
  const by=new Map(files.map(f=>[f.name||f.path,f]));
  let checks=0;
  function need(ok,label){checks++;if(!ok)throw new Error(label);}
  function canonical(x){
    if(x===null)return "null";
    if(typeof x==="bigint")return x.toString();
    if(typeof x==="number"){need(Number.isSafeInteger(x),"safe non-clock number");return String(x);}
    if(typeof x==="boolean"||typeof x==="string")return JSON.stringify(x);
    if(Array.isArray(x))return "["+x.map(canonical).join(",")+"]";
    return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}";
  }
  function parseExact(line){
    const row=JSON.parse(line);
    for(const key of ["observed_monotonic_ns","observed_wall_ns"]){
      const match=[...line.matchAll(new RegExp('"'+key+'":([0-9]+)',"g"))];
      need(match.length===1,"one exact clock "+key);row[key]=BigInt(match[0][1]);
    }
    need(canonical(row)===line,"canonical exact JSON");
    return row;
  }
  function read(name,expectedSha){
    const f=by.get(name);need(Boolean(f),"member "+name);
    need(sha256(f.text)===f.sha256,"whole member digest "+name);
    if(expectedSha)need(f.sha256===expectedSha,"fixed member "+name);
    return f.text;
  }
  const raw=read("originals/STAGE_JOURNAL.original.jsonl","662c1452402650a2d938e7c517efec1517169d08a8aa172abcda2e284337de68");
  need(raw.endsWith("\n"),"terminated journal");
  const lines=raw.slice(0,-1).split("\n");need(lines.length===56,"fixed 56 records");
  const rows=lines.map(parseExact);const binding=canonical(rows[0].binding);
  const entered=new Map(),finished=new Set();let previous="0".repeat(64),previousMono=-1n;
  for(let i=0;i<rows.length;i++){
    const row=rows[i];need(row.sequence===i+1,"sequence");
    need(row.schema==="hepta-colab-stage-receipts-v1","schema");
    need(canonical(row.binding)===binding,"same original binding");
    need(row.previous_sha256===previous,"previous digest");
    need(row.observed_monotonic_ns>previousMono,"strict exact monotonic clock");
    need(row.observed_wall_ns>=0n,"nonnegative wall clock");
    const unsigned={...row};delete unsigned.record_sha256;
    need(sha256(canonical(unsigned))===row.record_sha256,"exact row digest");
    if(row.transition==="ENTER"){
      need(row.enter_sha256===null,"enter has no predecessor");
      need(!entered.has(row.record_sha256),"unique enter");entered.set(row.record_sha256,row.phase);
    }else if(row.transition==="RETURN"||row.transition==="RAISE"){
      need(entered.get(row.enter_sha256)===row.phase,"finished matching phase");
      need(!finished.has(row.enter_sha256),"finished once");finished.add(row.enter_sha256);
    }else{need(row.transition==="OBSERVED"&&row.enter_sha256===null,"typed standalone observation");}
    previous=row.record_sha256;previousMono=row.observed_monotonic_ns;
  }
  need(entered.size===27&&finished.size===27,"27 closed calls");
  const pair=phase=>[[phase,"ENTER"],[phase,"RETURN"]];
  const expected=[...pair("provider_open"),["local_dispatch_claimed","OBSERVED"],
    ...pair("claim_absence_check"),...pair("prepare_execute"),...pair("prepare_disconnect"),
    ...pair("claim_verify"),...pair("local_archive_verify"),["archive_upload","ENTER"],
    ...pair("upload_claim_verify"),...pair("archive_absence_check")];
  for(let i=0;i<10;i++)expected.push(...pair("archive_put"));
  expected.push(["archive_put","ENTER"],["archive_put","RAISE"],["archive_upload","RAISE"],
    ["refresh_error_observed","OBSERVED"],...pair("provider_disconnect"));
  for(let i=0;i<3;i++)expected.push(...pair("provider_open"),...pair("provider_disconnect"));
  need(expected.length===rows.length,"fixed phase count");
  rows.forEach((row,i)=>need(row.phase===expected[i][0]&&row.transition===expected[i][1],"phase sequence "+(i+1)));
  need(rows[2].details.submit_attempts===1,"one submit attempt");
  for(const i of [39,40])need(canonical(rows[i].details)==='{"error":{"class":"ReadTimeout","module":"requests.exceptions"}}',"typed upload exception");
  need(canonical(rows[41].details)==='{"error":{"class":"FileNotFoundError","module":"builtins"}}',"typed refresh exception");
  const dRaw=read("originals/UPLOAD_ERROR.original.json","0256c12b1b9c52ae6cbbdcec3625e9ddf589996dd70b337bd07a5e2c393ae2ec");
  const d=parseExact(dRaw.trim());
  need(canonical(d.binding)===binding,"diagnostic joins original binding");
  need(d.observed_monotonic_ns>=rows[38].observed_monotonic_ns&&d.observed_monotonic_ns<=rows[39].observed_monotonic_ns,"diagnostic inside failed call");
  need(d.chunk.offset===2621440&&d.chunk.bytes===262144&&d.chunk.marker===11,"exact failed chunk");
  need(d.archive.bytes===6852007&&d.archive.sha256==="98aa74a14f2dcee2ff80ad509c9c4e259bc64526379d2db1191157834d6619c5","exact archive");
  need(d.method==="PUT"&&d.remote_effect_outcome==="unknown"&&d.retry_authorized===false&&d.scientific_dispatch_authorized===false,"diagnostic effect boundaries");
  const b=rows[0].binding;
  const bindings=[
    ["source/hepta_colab.py",b.capture_policy.adapter_source_sha256],
    ["source/stage_phase_receipts.py",b.capture_policy.sink_source_sha256],
    ["source/colab_private_cpu600.py",b.private_protocol_sha256],
    ["source/remote_runner.py",b.runner_sha256],
    ["originals/PRIVATE_CONTEXT.original.json",b.private_contract_sha256],
    ["source/stage_upload_diagnostics.py",d.diagnostic_source_sha256]];
  bindings.forEach(([name,pin])=>read(name,pin));
  need(b.code_sha256==="ddaffe22c52e35145a381caa55317d3909de4c39a41e9549a022f55812364105","fixed scientific owner");
  need(b.identity.job_id==="37ee64ab-a0e4-4269-945b-6591b93921e8","fixed adapter job");
  read("originals/IOPUB.original.jsonl","48fb3b36fa1a81002359f71701f1696ec02138a80b1a17dc0a5c64e232731f38");
  return {schema:"root-saved-joint-upload-phase-check-v1",status:"PASS",checks,
    journal_sha256:sha256(raw),records:56,closed_calls:27,successful_archive_puts:10,failed_archive_puts:1,
    exact_integer_clock_comparison:true,canonical_hash_chain:true,fixed_phase_order:true,
    diagnostic_bound_to_failed_call:true,failed_chunk:d.chunk,failed_chunk_effect:"UNKNOWN",
    source_binding_members:bindings.map(([name,pin])=>({name,sha256:pin})),
    last_row_sha256:previous,extra_provider_calls:0,extra_scientific_runs:0,
    scope:"Saved records and source identities only. Zero original scientific dispatch additionally requires the separately reviewed Engine.run exception path; current endpoint/resource state is not established by this verifier."};
}

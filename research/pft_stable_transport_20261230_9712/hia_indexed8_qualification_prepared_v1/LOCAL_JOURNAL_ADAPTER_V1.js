// Source-only adapter for the existing local executor. No HIA call is made here.
// Root supplies the ordinary tools object and invokes the reviewed coordinator once.
function makeIndexed8JournalV1(tools) {
  "use strict";
  const KEY="q16_indexed8_r4_v1_actual_state";
  const ROOT="/workspace/scratch/debb7f791085/durable_live/hia_plan_r4/indexed_qualification_v1";
  const ACTUAL=ROOT+"/actual_v1";
  let reserved=false,sequence=0,totalBytes=0,localToolCalls=0;
  const byteLength=s=>unescape(encodeURIComponent(s)).length;
  const toHex=s=>Array.from(unescape(encodeURIComponent(s)),c=>c.charCodeAt(0).toString(16).padStart(2,"0")).join("");
  const require=(condition,message)=>{if(!condition)throw new Error(message);};
  const execute=async cmd=>{
    localToolCalls++;
    return await tools.exec_command({cmd,max_output_tokens:512,yield_time_ms:10000});
  };
  return {
    async reserve(key,record) {
      require(key===KEY&&!reserved,"JOURNAL_KEY_OR_REENTRY");
      const payload=JSON.stringify(record,null,2)+"\n",digest=sha256Utf8(payload);
      require(byteLength(payload)<16384,"JOURNAL_RESERVATION_SIZE");
      const cmd="python - <<'PY'\nimport os,pathlib\n"+
        "root=pathlib.Path('"+ROOT+"')\n"+
        "assert root.resolve()==root and root.is_dir()\n"+
        "actual=root/'actual_v1'\nactual.mkdir(mode=0o700)\n"+
        "(actual/'journal').mkdir(mode=0o700)\n"+
        "data=bytes.fromhex('"+toHex(payload)+"')\n"+
        "fd=os.open(actual/'STARTED.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)\n"+
        "with os.fdopen(fd,'wb') as f:\n f.write(data)\n f.flush()\n os.fsync(f.fileno())\n"+
        "dfd=os.open(actual,os.O_RDONLY)\nos.fsync(dfd)\nos.close(dfd)\n"+
        "print('JOURNAL_RESERVED "+digest+"')\nPY";
      const r=await execute(cmd);
      require(r.exit_code===0&&r.output.trim()==="JOURNAL_RESERVED "+digest,"EXCLUSIVE_JOURNAL_RESERVATION_FAILED");
      reserved=true;totalBytes=byteLength(payload);return true;
    },
    async persist(key,state,phase) {
      require(reserved&&key===KEY&&/^[a-z0-9_]{1,64}$/.test(phase),"JOURNAL_NOT_RESERVED_OR_PHASE");
      require(sequence<192,"JOURNAL_FILE_LIMIT");
      const index=sequence++;
      const envelope={schema:"pft.q16-indexed8.local-rpc-journal.v1",key,index,phase,state};
      const payload=JSON.stringify(envelope,null,2)+"\n",bytes=byteLength(payload),digest=sha256Utf8(payload);
      require(bytes<=2097152&&totalBytes+bytes<=33554432,"JOURNAL_BYTE_LIMIT");
      const path=ACTUAL+"/journal/"+String(index).padStart(3,"0")+"_"+phase+".json";
      // Exclusive run directory and monotone in-memory sequence prevent reuse.
      // The adapter never reads a prior journal and never resumes a lost invocation.
      const patch="*** Begin Patch\n*** Add File: "+path+"\n"+
        payload.slice(0,-1).split("\n").map(line=>"+"+line).join("\n")+"\n*** End Patch";
      localToolCalls++;
      await tools.apply_patch(patch);
      const cmd="python - <<'PY'\nimport hashlib,os,pathlib\n"+
        "p=pathlib.Path('"+path+"')\nassert p.resolve()==p\n"+
        "b=p.read_bytes()\nassert len(b)=="+bytes+"\n"+
        "assert hashlib.sha256(b).hexdigest()=='"+digest+"'\n"+
        "os.chmod(p,0o600)\nfd=os.open(p,os.O_RDONLY)\nos.fsync(fd)\nos.close(fd)\n"+
        "dfd=os.open(p.parent,os.O_RDONLY)\nos.fsync(dfd)\nos.close(dfd)\n"+
        "print('JOURNAL_OK "+digest+"')\nPY";
      const r=await execute(cmd);
      require(r.exit_code===0&&r.output.trim()==="JOURNAL_OK "+digest,"JOURNAL_READBACK_FAILED");
      totalBytes+=bytes;return true;
    },
    accounting() {
      return {reserved,journal_files:sequence,journal_bytes:totalBytes,local_tool_calls:localToolCalls,
        server_cpu_seconds:null,server_peak_rss_bytes:null,local_cpu_seconds:null,local_peak_rss_bytes:null};
    }
  };
}

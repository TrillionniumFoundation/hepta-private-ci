// Tools orchestration runtime only. Read retained artifacts; never emit or execute.
const base = "/workspace/scratch/0a2cda146d50/hepta-private-ci/research/cell_system_review_20261230/continuation/hia_q56";
const kind = load("hiaQ56SelectedKind");
if (!["mul", "ready", "boundary"].includes(kind)) throw Error("invalid module");
const catalog = "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9";
function sh(s) { return "'" + s.replaceAll("'", "'\\''") + "'"; }
function unpack(raw) {
  if (raw.structuredContent) return raw.structuredContent;
  try { return JSON.parse(raw.content.find(x=>x.type==="text").text); }
  catch (_) { return {transport_error:true, raw}; }
}
async function local(name) {
  const r = await tools.exec_command({cmd:"cat " + sh(base + "/" + kind + "/" + name),max_output_tokens:20000});
  if (r.exit_code !== 0) throw Error("missing local input " + name);
  return JSON.parse(r.output);
}
async function save(name,value) {
  await tools.apply_patch("*** Begin Patch\n*** Add File: " + base + "/" + kind + "/" + name + "\n+" + JSON.stringify(value,null,2).split("\n").join("\n+") + "\n*** End Patch");
}
async function fetch(name,artifact) {
  const probeCode = "from pathlib import Path; import sys,json,hashlib; p=Path(sys.argv[1]); r=Path(sys.argv[2]); done=p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==sys.argv[3]; print(json.dumps({'materialized':done,'response':None if done or not r.exists() else json.loads(r.read_text())}))";
  const probe = await tools.exec_command({cmd:"python3 -c " + sh(probeCode) + " " + sh(base + "/" + kind + "/" + name) + " " + sh(base + "/" + kind + "/FETCH_" + name + "_RESPONSE.json") + " " + sh(artifact.sha256),max_output_tokens:20000});
  if (probe.exit_code !== 0) throw Error("existing artifact probe failed");
  const existing = JSON.parse(probe.output);
  if (existing.materialized) return;
  const request = {catalog_sha256:catalog,artifact,max_bytes:65536};
  await save("FETCH_" + name + "_REQUEST.json",request);
  let result = existing.response;
  if (!result || result.transport_error) result = unpack(await tools.mcp__codex_apps__h_hia_read(request));
  await save("FETCH_" + name + "_RESPONSE.json",result);
  if (result.operation && result.status !== "completed") {
    const accepted = result, op = result.operation;
    const status = unpack(await tools.mcp__codex_apps__h_process_status({host:op.host,job_id:op.job_id}));
    if (status.state !== "succeeded") {
      await save("FETCH_" + name + "_OPERATION.json",{accepted,status});
      throw Error("retained artifact read remains pending: " + name);
    }
    let stdout = "", offset = 0, eof = false;
    for (let page=0;page<32;page++) {
      const r = unpack(await tools.mcp__codex_apps__h_process_read({host:op.host,job_id:op.job_id,limit:16384,stdout_offset:offset}));
      stdout += r.stdout.text; offset = r.stdout.next_offset; eof = r.stdout.eof;
      if (eof) break;
    }
    if (!eof) throw Error("bounded report pagination exceeded");
    const report = JSON.parse(stdout);
    if (!report.complete || report.request_sha256 !== op.request_sha256 || status.exit_code !== 0)
      throw Error("artifact recovery binding");
    await save("FETCH_" + name + "_OPERATION.json",{accepted,status,report});
    result = report.response; await save("FETCH_" + name + "_RESPONSE.json",result);
  }
  if (result.status !== "completed" || result.result.next_cursor !== null)
    throw Error("artifact not completely returned: " + name);
  const body = result.result;
  if (JSON.stringify(body.artifact) !== JSON.stringify(artifact)) throw Error("read identity changed");
  if (!["utf8","base64"].includes(body.encoding)) throw Error("unsupported retained encoding");
  const code = "from pathlib import Path; import sys,hashlib,base64; raw=sys.argv[2].encode() if sys.argv[3]=='utf8' else base64.b64decode(sys.argv[2],validate=True); actual=hashlib.sha256(raw).hexdigest(); assert actual==sys.argv[4],(actual,sys.argv[4]); Path(sys.argv[1]).write_bytes(raw); print(actual)";
  const written = await tools.exec_command({cmd:"python3 -c " + sh(code) + " " + sh(base + "/" + kind + "/" + name) + " " + sh(body.content) + " " + sh(body.encoding) + " " + sh(artifact.sha256),max_output_tokens:300});
  if (written.exit_code !== 0) throw Error("retained bytes mismatch: " + name);
  notify({kind,name,sha256:artifact.sha256,materialized:true});
}
const [ctx,cand,core,emit,native] = await Promise.all(["CONTEXT.json","CANDIDATE.json","CORE_VERIFY.json","EMIT.json","NATIVE_VERIFY.json"].map(local));
const refs = {
  "canonical.core.json":cand.result.candidate,
  "CONTEXT_MANIFEST.json":ctx.result.manifest,
  "CORE_VERIFICATION_RECEIPT.json":core.result.verification_receipt,
  "NATIVE_VERIFICATION_RECEIPT.json":native.result.verification_receipt,
  "BUILD_RECEIPT.json":emit.result.build_receipt,
  "ENCODING_EVIDENCE.json":native.result.checks.find(x=>x.claim==="encoding_check").evidence_artifact,
  "LOWERING_EVIDENCE.json":native.result.checks.find(x=>x.claim==="lowering_refinement").evidence_artifact,
  "native.so":emit.result.native_artifact,
};
await save("RETAINED_REFERENCES.json",refs);
const entries=Object.entries(refs);
for (let i=0;i<entries.length;i+=4) {
  const r = await Promise.allSettled(entries.slice(i,i+4).map(([name,ref])=>fetch(name,ref)));
  const failed = r.filter(x=>x.status!=="fulfilled");
  if (failed.length) throw Error(failed.map(x=>x.reason.message).join("; "));
}
const build = await local("BUILD_RECEIPT.json");
await fetch("native.o",build.object_artifact);
text({kind,all_nine_artifacts_materialized:true});

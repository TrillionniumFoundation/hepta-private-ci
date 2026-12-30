// Tools orchestration runtime only. No adoption or execution is performed.
// Select kind with store("hiaQ56SelectedKind", "mul"|"ready"|"boundary").
const base = "/workspace/scratch/0a2cda146d50/hepta-private-ci/research/cell_system_review_20261230/continuation/hia_q56";
const kind = load("hiaQ56SelectedKind") ?? "ready";
if (!["mul", "ready", "boundary"].includes(kind)) throw Error("invalid module");
const cat = "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9";
const profiles = {
  artifact: {id:"hia-artifact-v1",sha256:"446331ac5e87a161a49a3df0330aabf3d38273b481c4637ebc15ff28635c1d1a"},
  compiler: {id:"hia-compiler-v1",sha256:"d182764194579f7a23cb78f88c245dfe15dd5f3fe993ff237dc5cc95b23ff31f"},
  target: {id:"hia-target-v1",sha256:"1b899b87637db6848c49d31e6df0b66cde994ee3d2a5a426141bc2468d080dd7"},
  backend: {id:"hia-backend-v1",sha256:"18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76"},
  validation: {id:"hia-validation-v1",sha256:"df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b"},
  lowering: {id:"hia-lowering-v1",sha256:"863aec21c079762f40f6d77bf4bda1b05a7e4b5c0a90893b82044f7cc5a8723a"},
};
function sh(s) { return "'" + s.replaceAll("'", "'\\''") + "'"; }
function unpack(raw) {
  if (raw.structuredContent) return raw.structuredContent;
  try { return JSON.parse(raw.content.find(x => x.type === "text").text); }
  catch (_) { return {transport_error:true, raw}; }
}
async function read(name) {
  const code = "from pathlib import Path; import sys; p=Path(sys.argv[1]); print(p.read_text() if p.exists() else 'null',end='')";
  const r = await tools.exec_command({cmd:"python3 -c " + sh(code) + " " + sh(base + "/" + name),max_output_tokens:40000});
  if (r.exit_code !== 0) throw Error("read failed: " + name);
  return r.output;
}
async function save(name, value) {
  await tools.apply_patch("*** Begin Patch\n*** Add File: " + base + "/" + name + "\n+" + JSON.stringify(value,null,2).split("\n").join("\n+") + "\n*** End Patch");
}
async function invoke(tool, label, request, previous = null) {
  let response = previous;
  if (!response || response.transport_error) response = unpack(await tools[tool](request));
  await save(kind + "/" + label + ".json", response);
  if (response.operation && response.status !== "completed") {
    const op = response.operation;
    const status = unpack(await tools.mcp__codex_apps__h_process_status({host:op.host,job_id:op.job_id}));
    if (status.state !== "succeeded") {
      await save(kind + "/" + label + "_OPERATION.json",{stage:kind + "/" + label,accepted:response,status});
      text({kind,label,status,operation:op}); exit();
    }
    let stdout = "", offset = 0, eof = false;
    for (let page = 0; page < 32; page++) {
      const rd = unpack(await tools.mcp__codex_apps__h_process_read({host:op.host,job_id:op.job_id,limit:16384,stdout_offset:offset}));
      stdout += rd.stdout.text; offset = rd.stdout.next_offset; eof = rd.stdout.eof;
      if (eof) break;
    }
    if (!eof) throw Error("worker report exceeds bounded recovery");
    const report = JSON.parse(stdout);
    if (!report.complete || report.request_sha256 !== op.request_sha256 || status.exit_code !== 0)
      throw Error("worker recovery binding mismatch");
    await save(kind + "/" + label + "_OPERATION.json",{stage:kind + "/" + label,accepted:response,status,report});
    response = report.response; await save(kind + "/" + label + ".json",response);
  }
  text({kind,label,status:response.status,transport_error:response.transport_error,
        checks:response.result?.checks?.map(x=>({claim:x.claim,status:x.status})),
        context:response.result?.context,candidate:response.result?.candidate,native_artifact:response.result?.native_artifact});
  if (response.status !== "completed") exit();
  return response;
}
function request(label) {
  return {catalog_sha256:cat,request_key:"cell-0a2c-hcsn-q56-20261230-" + kind + "-" + label + "-v1"};
}
const artifacts = JSON.parse(await read(kind + "/ARTIFACTS.json")) ?? {};
const artifactRequests = JSON.parse(await read(kind + "/ARTIFACT_REQUESTS.json")) ?? {};
const shared = JSON.parse(await read("mul/ARTIFACTS.json"));
const sharedRequests = JSON.parse(await read("mul/ARTIFACT_REQUESTS.json"));
for (const name of ["source.core.json","WORKLOAD.json","OBJECTIVE.json","COST_POLICY.json"]) {
  if (artifacts[name]?.status === "completed") continue;
  if (kind !== "mul" && ["OBJECTIVE.json","COST_POLICY.json"].includes(name)) {
    if (await read(kind + "/" + name) !== await read("mul/" + name)) throw Error("shared artifact byte mismatch");
    artifacts[name] = shared[name]; artifactRequests[name] = sharedRequests[name];
  } else {
    const label = name.replaceAll(".","-").toLowerCase();
    const req = {...request(label),artifact_profile:profiles.artifact,source:{kind:"utf8",text:await read(kind + "/" + name)}};
    artifactRequests[name] = {...req,source:{kind:"utf8",file:name}};
    await save(kind + "/ARTIFACT_REQUESTS.json",artifactRequests);
    const previous = artifacts[name] ?? JSON.parse(await read(kind + "/ARTIFACT_" + label + ".json"));
    artifacts[name] = await invoke("mcp__codex_apps__h_hia_artifact","ARTIFACT_" + label,req,previous);
  }
  await save(kind + "/ARTIFACTS.json",artifacts);
  await save(kind + "/ARTIFACT_REQUESTS.json",artifactRequests);
}
async function stage(tool,label,req) {
  const priorRequest = JSON.parse(await read(kind + "/" + label + "_REQUEST.json"));
  if (priorRequest && JSON.stringify(priorRequest) !== JSON.stringify(req)) throw Error("request changed: " + label);
  await save(kind + "/" + label + "_REQUEST.json",req);
  return (await invoke(tool,label,req,JSON.parse(await read(kind + "/" + label + ".json")))).result;
}
const ctx = await stage("mcp__codex_apps__h_hia_context","CONTEXT",{
  ...request("context"),compiler_profile:profiles.compiler,target_profile:profiles.target,
  objective:artifacts["OBJECTIVE.json"].result.artifact,workload:artifacts["WORKLOAD.json"].result.artifact,baseline_program:null,
  budget:{cost_policy:artifacts["COST_POLICY.json"].result.artifact,max_candidates:1,max_memory_bytes:"134217728",max_model_tokens:0,max_native_wall_ms:120000,max_total_wall_ms:900000}});
const cand = await stage("mcp__codex_apps__h_hia_candidate","CANDIDATE",{
  ...request("candidate"),context:ctx.context,change:{kind:"import",format:"core-json",source:artifacts["source.core.json"].result.artifact}});
const core = await stage("mcp__codex_apps__h_hia_verify","CORE_VERIFY",{
  ...request("core-proof"),context:ctx.context,candidate:cand.candidate,base_program:null,claims:["core_admission"],subject:{kind:"core"},validation_profile:profiles.validation});
if (core.checks.some(x=>x.status !== "proved")) throw Error("Core admission not proved");
const emitted = await stage("mcp__codex_apps__h_hia_emit","EMIT",{
  ...request("emit"),context:ctx.context,candidate:cand.candidate,backend_profile:profiles.backend,
  codegen:{kind:"canonical",lowering_profile:profiles.lowering},output_kind:"shared",verification_receipts:[core.verification_receipt]});
await stage("mcp__codex_apps__h_hia_verify","NATIVE_VERIFY",{
  ...request("native-proof"),context:ctx.context,candidate:cand.candidate,base_program:null,claims:["encoding_check","lowering_refinement"],
  subject:{kind:"native_artifact",backend_profile:profiles.backend,build_receipt:emitted.build_receipt,native_artifact:emitted.native_artifact},validation_profile:profiles.validation});

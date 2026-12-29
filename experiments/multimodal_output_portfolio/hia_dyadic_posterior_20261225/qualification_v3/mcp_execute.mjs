// functions.exec module. Source-only until the published first-run authorization.
const config = load("hia_posterior_execution");
if (!config || config.authorized_first_qualification !== true) {
  throw new Error("missing explicit first-qualification configuration");
}
store("hia_posterior_active_store_key", null);
// BEGIN_PAIRED_IDENTITY_GUARD
const stages = {
  source: "hia_artifact", workload: "hia_artifact", objective: "hia_artifact",
  cost: "hia_artifact", context: "hia_context", candidate: "hia_candidate",
  core_verify: "hia_verify", emit: "hia_emit", encoding: "hia_verify",
  lowering: "hia_verify", evaluate: "hia_evaluate"
};
function validIdentityPrefix(prefix) {
  return typeof prefix === "string" &&
    /^ndu-hia-posterior16-29c21622-20261225-v[1-9][0-9]*(?![\s\S])/.test(prefix) &&
    prefix.length + 1 + Math.max(...Object.keys(stages).map(s => s.length)) <= 192;
}
function checkedRequestIdentity(stage, request, expected) {
  if (!Object.hasOwn(stages, stage) || !expected || !validIdentityPrefix(expected.prefix) ||
      typeof expected.catalog_sha256 !== "string" || !/^[0-9a-f]{64}(?![\s\S])/.test(expected.catalog_sha256)) {
    throw new Error("invalid frozen stage or expected identity");
  }
  const toolName = "mcp__codex_apps__h_" + stages[stage];
  if (expected.tool !== toolName || expected.request_key !== expected.prefix + "/" + stage ||
      !request || request.tool !== toolName || !request.arguments ||
      request.arguments.request_key !== expected.request_key ||
      request.arguments.catalog_sha256 !== expected.catalog_sha256) {
    throw new Error("request differs from frozen tool/key/catalog");
  }
  return toolName;
}
function requestStoreKey(prefix, manifest, stage, index) {
  if (!validIdentityPrefix(prefix) || typeof manifest !== "string" ||
      !/^[0-9a-f]{64}(?![\s\S])/.test(manifest) || !Object.hasOwn(stages, stage) ||
      !Number.isInteger(index) || index < 0 || index >= 100) {
    throw new Error("invalid qualification store namespace");
  }
  return "hia_posterior_original/" + prefix + "/" + manifest + "/" + stage + "/" + index;
}
// END_PAIRED_IDENTITY_GUARD
if (!Object.hasOwn(stages, config.stage) || !["submit", "observe"].includes(config.mode)) {
  throw new Error("unsupported frozen stage/mode");
}
const shellQuote = value => "'" + String(value).replaceAll("'", "'\\''") + "'";
const admission = String.raw`
import hashlib,json,pathlib,sys
sys.dont_write_bytecode=True
c=json.loads(sys.argv[1])
p=pathlib.Path(c["request_path"]); raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()==c["request_sha256"]
request=json.loads(raw)
prepared=pathlib.Path(c["prepared_directory"])
manifest_raw=(prepared/"PREPARED_MANIFEST.json").read_bytes()
assert hashlib.sha256(manifest_raw).hexdigest()==request["prepared_manifest_sha256"]
for row in json.loads(manifest_raw)["files"]:
    name=row["path"]
    assert not pathlib.Path(name).is_absolute() and ".." not in pathlib.Path(name).parts
    q=prepared/name
    assert q.is_file() and not q.is_symlink()
    value=q.read_bytes()
    assert len(value)==row["bytes"] and hashlib.sha256(value).hexdigest()==row["sha256"]
publication=json.loads((prepared/"PUBLICATION_RECEIPT.json").read_bytes())
assert publication["publication_verified"] is True
assert publication["commit"]==c["published_commit"]
assert publication["source_manifest_sha256"]==c["source_manifest_sha256"]
prep=json.loads((prepared/"PREPARATION.json").read_bytes())
assert prep["status"]=="passed"
assert not (prepared/"PREPARATION_FAILED.json").exists()
source=prepared/"source_snapshot"
source_manifest_raw=(source/"SOURCE_MANIFEST.json").read_bytes()
assert hashlib.sha256(source_manifest_raw).hexdigest()==c["source_manifest_sha256"]
assert publication["repository"]=="TrillionniumFoundation/hepta-private-ci"
for row in json.loads(source_manifest_raw)["files"]:
    name=row["path"]
    assert not pathlib.Path(name).is_absolute() and ".." not in pathlib.Path(name).parts
    q=source/name
    assert q.is_file() and not q.is_symlink()
    value=q.read_bytes()
    assert len(value)==row["bytes"] and hashlib.sha256(value).hexdigest()==row["sha256"]
sys.path.insert(0,str(source.resolve()))
from identity_contract import expected_identity
expected=expected_identity(c["stage"],source)
print(json.dumps({"request":request,"expected_identity":expected},separators=(",",":")))
`;
const loaded = await tools.exec_command({
  cmd: "python3 -I -c " + shellQuote(admission) + " " + shellQuote(JSON.stringify(config)),
  max_output_tokens: 30000
});
if (loaded.exit_code !== 0) throw new Error("local request/source admission failed");
const admitted = JSON.parse(loaded.output);
const request = admitted.request;
const expected = admitted.expected_identity;
const toolName = checkedRequestIdentity(config.stage, request, expected);
const bookkeeping = String.raw`
import hashlib,json,os,pathlib,sys
c=json.loads(sys.argv[1])
root=pathlib.Path(c["execution_directory"])/c["stage"]
raw=pathlib.Path(c["request_path"]).read_bytes()
assert hashlib.sha256(raw).hexdigest()==c["request_sha256"]
def write(path,data):
    with path.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())
if c["mode"]=="submit":
    root.mkdir(parents=True,exist_ok=False)
    write(root/"REQUEST.original.json",raw)
    write(root/"INTENT.json",(json.dumps(c,sort_keys=True)+"\n").encode())
else:
    assert (root/"INTENT.json").is_file()
    assert (root/"REQUEST.original.json").read_bytes()==raw
    prior=json.loads((root/"INTENT.json").read_bytes())
    for key in ("published_commit","source_manifest_sha256","request_sha256","stage","request_identity_prefix"):
        assert prior[key]==c[key]
    for path in root.glob("*.response.json"):
        response=json.loads(path.read_bytes()).get("structuredContent",{})
        assert response.get("status") not in ("completed","rejected")
indices=[int(p.name.split(".")[0]) for p in root.glob("*.started.json")]
index=max(indices,default=-1)+1
assert index<100
started=root/(str(index).zfill(3)+".started.json")
write(started,(json.dumps({"mode":c["mode"],"request_sha256":hashlib.sha256(raw).hexdigest(),
                          "started_utc":c["started_utc"]},sort_keys=True)+"\n").encode())
print(json.dumps({"index":index,"root":str(root)}))
`;
const clocked = {...config, request_identity_prefix: expected.prefix, started_utc: new Date().toISOString()};
const started = await tools.exec_command({
  cmd: "python3 -I -c " + shellQuote(bookkeeping) + " " + shellQuote(JSON.stringify(clocked)),
  max_output_tokens: 2000
});
if (started.exit_code !== 0) throw new Error("durable intent/recovery admission failed");
const record = JSON.parse(started.output);
const key = requestStoreKey(expected.prefix, config.source_manifest_sha256, config.stage, record.index);
store("hia_posterior_active_store_key", key);
store(key + "/request", request);
store(key + "/started", clocked);
let response;
try {
  // observe repeats the identical original key/arguments, using service idempotence.
  response = await tools[toolName](request.arguments);
} catch (error) {
  response = {transport_exception: String(error), effect_status: "unknown"};
}
store(key + "/response", response);
store(key + "/returned_utc", new Date().toISOString());
const save = String.raw`
import json,os,pathlib,sys
root=pathlib.Path(sys.argv[1]);index=int(sys.argv[2]);raw=sys.argv[3].encode()
p=root/(str(index).zfill(3)+".response.json")
with p.open("xb") as f:
    f.write(raw);f.write(b"\n");f.flush();os.fsync(f.fileno())
print(json.dumps({"saved":True}))
`;
const saved = await tools.exec_command({
  cmd: "python3 -I -c " + shellQuote(save) + " " + shellQuote(record.root) + " " +
       shellQuote(record.index) + " " + shellQuote(JSON.stringify(response)),
  max_output_tokens: 1000
});
if (saved.exit_code !== 0) {
  text({stage:config.stage,status:"unknown",response_retained_in_store:true,
        response_store_key:key+"/response",automatic_retry:false});
  exit();
}
const status = response.structuredContent?.status || "unknown";
text({stage:config.stage,mode:config.mode,status,original_request_key:request.arguments.request_key,
      original_response_saved:true,response_store_key:key+"/response",automatic_retry:false,adoption_requested:false});

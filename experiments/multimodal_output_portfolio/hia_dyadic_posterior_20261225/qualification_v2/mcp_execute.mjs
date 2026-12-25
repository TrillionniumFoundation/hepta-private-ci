// functions.exec module. Source-only until the published first-run authorization.
const config = load("hia_posterior_execution");
if (!config || config.authorized_first_qualification !== true) {
  throw new Error("missing explicit first-qualification configuration");
}
const stages = {
  source: "hia_artifact", workload: "hia_artifact", objective: "hia_artifact",
  cost: "hia_artifact", context: "hia_context", candidate: "hia_candidate",
  core_verify: "hia_verify", emit: "hia_emit", encoding: "hia_verify",
  lowering: "hia_verify", evaluate: "hia_evaluate"
};
if (!(config.stage in stages) || !["submit", "observe"].includes(config.mode)) {
  throw new Error("unsupported frozen stage/mode");
}
const shellQuote = value => "'" + String(value).replaceAll("'", "'\\''") + "'";
const admission = String.raw`
import hashlib,json,pathlib,sys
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
print(json.dumps(request,separators=(",",":")))
`;
const loaded = await tools.exec_command({
  cmd: "python3 -I -c " + shellQuote(admission) + " " + shellQuote(JSON.stringify(config)),
  max_output_tokens: 30000
});
if (loaded.exit_code !== 0) throw new Error("local request/source admission failed");
const request = JSON.parse(loaded.output);
const toolName = "mcp__codex_apps__h_" + stages[config.stage];
if (request.tool !== toolName ||
    request.arguments.request_key !== "ndu-hia-posterior16-29c21622-20261225-v1/" + config.stage ||
    request.arguments.catalog_sha256 !== "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8") {
  throw new Error("request differs from frozen tool/key/catalog");
}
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
    for key in ("published_commit","source_manifest_sha256","request_sha256","stage"):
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
const clocked = {...config, started_utc: new Date().toISOString()};
const started = await tools.exec_command({
  cmd: "python3 -I -c " + shellQuote(bookkeeping) + " " + shellQuote(JSON.stringify(clocked)),
  max_output_tokens: 2000
});
if (started.exit_code !== 0) throw new Error("durable intent/recovery admission failed");
const record = JSON.parse(started.output);
const key = "hia_posterior_original/" + config.stage + "/" + record.index;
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
      original_response_saved:true,automatic_retry:false,adoption_requested:false});

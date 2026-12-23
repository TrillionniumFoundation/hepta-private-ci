import ast,base64,hashlib,json,os,stat,sys,zlib
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin)
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def stamp(s):return s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns
observed={}
def read(p,cap):
    p=Path(p);s=p.lstat()
    assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap
    with p.open("rb") as f:
        assert stamp(os.fstat(f.fileno()))==stamp(s);b=f.read()
        assert stamp(os.fstat(f.fileno()))==stamp(s)
    assert stamp(p.lstat())==stamp(s) and len(b)==s.st_size
    observed[str(p)]={**ident(b),"stat":stamp(s)}
    return b
def pinned(p,pin,cap):
    b=read(p,cap);assert ident(b)==pin;return b
root=Path(spec["build"]);source_root=Path(spec["runtime_sources"]);input_root=Path(spec["private_inputs"])
entry=pinned(root/"private600_fixed_eval_entry.py",dict(bytes=116067,sha256="576b642b89d86bcf01c21e88956031e07f69025a4bdf7a6827e097c68db0514d"),262144)
config_raw=pinned(root/"EXECUTION_CONFIG.private.json",spec["config"],16384);config=json.loads(config_raw)
receipt_raw=pinned(root/"BUILD_RECEIPT.json",spec["receipt"],65536);receipt=json.loads(receipt_raw)
ids=json.loads(pinned(root/"SOURCE_IDENTITIES.json",spec["source_ids"],65536))
manifest_raw=pinned(spec["manifest_path"],spec["manifest"],131072);manifest=json.loads(manifest_raw)
template=pinned(spec["template_path"],dict(bytes=2031,sha256="f49c15ee4151642b8d969d117973c3db2cb75d6759c65f482a9a904ffed5f620"),65536)
tree=ast.parse(entry);values={}
for node in tree.body:
    if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ("BLOB","BLOB_SHA"):
        name=node.targets[0].id;assert name not in values and isinstance(node.value,ast.Constant) and type(node.value.value) is str
        values[name]=node.value.value;node.value=ast.Constant(value="")
assert set(values)=={"BLOB","BLOB_SHA"} and ast.dump(tree,include_attributes=False)==ast.dump(ast.parse(template),include_attributes=False)
compressed=base64.b64decode(values["BLOB"],validate=True)
assert base64.b64encode(compressed).decode()==values["BLOB"] and hashlib.sha256(compressed).hexdigest()==values["BLOB_SHA"]
d=zlib.decompressobj();body=d.decompress(compressed,524289)
assert len(body)<=524288 and d.eof and not d.unconsumed_tail and not d.unused_data
def unique(pairs):
    ans={}
    for k,v in pairs:assert k not in ans;ans[k]=v
    return ans
payload=json.loads(body,object_pairs_hook=unique)
assert set(payload)=={"schema","config","files"} and payload["schema"]=="fixed-pair-eval-private600-source-payload-v1"
assert payload["config"]==config and set(payload["files"])==set(ids)==set(receipt["sources"]) and len(ids)==35
for name,row in payload["files"].items():
    assert set(row)=={"bytes","sha256","text"} and not name.startswith("/") and all(x not in ("",".","..") for x in name.split("/"))
    b=row["text"].encode();assert ident(b)==ids[name]==receipt["sources"][name]
    assert pinned(source_root/name,ids[name],262144)==b
assert sum(v["bytes"] for v in ids.values())==291717
assert config["mode"]=="fixed-checkpoint-eval" and config["owning_task"]=="hcsn-natural-fixed-pair-eval-54bd-v1"
assert config["independent_reader_manifest_sha256"]=="6889067cb2c85862f1f6f6be2eb8bb713132d0e3314ec42950242dd74910d0e3"
assert config["source_manifest_sha256"]=="8560d4259860911970862e7c71d3d2feb3fcafa49b1e290ad9d9f45e81a55bf7"
assert config["protocol_sha256"]=="e2f97a3828790577a0582b01dd86794a4ffcadc3ad99e41c5ec70c4ff1ffd75f"
assert config["resource_contract_sha256"]=="5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625"
assert config["resource_profile"]=="private-ml-cpu600-as16g-art96m-v1" and config["cooperative_seconds"]==576
assert hashlib.sha256(manifest_raw).hexdigest()==config["input_manifest_sha256"]
assert manifest["owning_task"]==config["owning_task"] and len(manifest["files"])==6
inputs={}
for row,c in zip(manifest["files"],config["private_input_files"]):
    assert {k:row[k] for k in ("name","bytes","sha256")}==c
    assert Path(row["path"])==input_root/row["name"]
    inputs[row["name"]]=pinned(row["path"],{k:row[k] for k in ("bytes","sha256")},8388608)
assert sum(map(len,inputs.values()))==manifest["total_bytes"]==7242024<8388608
descriptor=json.loads(inputs["checkpoint-reconstruction.json"])
initial=inputs["initial.f32le"];span=inputs["head8-head0-span.f32le"]
assert len(initial)==3308588 and len(span)==1118464
head8=initial[:57548]+span+initial[1176012:]
assert ident(head8)==dict(bytes=3308588,sha256="90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654")
assert descriptor["head8"]==ident(head8) and descriptor["initial"]==ident(initial)
assert receipt["entry"]==ident(entry) and receipt["config_sha256"]==hashlib.sha256(config_raw).hexdigest()
before=dict(observed)
for path,v in list(before.items()):
    b=read(path,8388608);assert observed[path]==v
result=dict(schema="fixed-pair-eval-concrete-build-root-admission-v1",passed=True,entry=ident(entry),config=ident(config_raw),build_receipt=ident(receipt_raw),manifest=ident(manifest_raw),complete_ENTRY_AST_equal=True,all35_embedded_source_bytes_equal_originals=True,complete_head8_reconstructed_without_float_decode=True,all_private_input_identities_checked=True,source_and_inputs_stable_during_read=True,input_bytes=7242024,source_bytes=291717,all_source_input_files_read=len(observed),ENTRY_or_model_or_eval_executed=False,python_model_environment_imported=False,provider_plan_or_request_created=False,observations=observed)
out=Path(spec["output"]);assert out.resolve()==out and not out.exists();out.mkdir(mode=0o700)
for name,b in {"ROOT_ADMISSION.json":(json.dumps(result,sort_keys=True,indent=2)+"\n").encode(),"ROOT_ADMISSION_SOURCE.py":spec["source"].encode()}.items():
    with (out/name).open("xb") as f:
        assert f.write(b)==len(b);f.flush();os.fsync(f.fileno())
    assert (out/name).read_bytes()==b
print(json.dumps(dict(passed=True,input_bytes=7242024,source_files=35,entry=ident(entry),report=ident((out/"ROOT_ADMISSION.json").read_bytes())),sort_keys=True))

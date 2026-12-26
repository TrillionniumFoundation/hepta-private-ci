"""Resume public cache preparation after a rejected AST-only constants read."""
import ast,hashlib,importlib.util,json,pathlib,sys,time,urllib.request,zipfile
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/cell-r18-f14e5a18275d/weightcode_offline_v4")
began=time.perf_counter_ns();cpu=time.process_time_ns()
assert not (root/"INPUTS.json").exists() and not (root/"weightcode_inputs.zip").exists()
manifest=json.loads((root/"UPSTREAM_SOURCE_MANIFEST.json").read_text());source=root/"source"
def digest(b):return hashlib.sha256(b).hexdigest()
def read(url,cap=64*2**20):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"hepta-weightcode-reproduction"}),timeout=60) as r:b=r.read(cap+1)
    if len(b)>cap:raise ValueError("input bound")
    return b
for item in manifest["files"]:
    b=(source/item["path"]).read_bytes()
    assert len(b)==item["bytes"] and hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==item["git_sha"]
spec=importlib.util.spec_from_file_location("weightcode_public_fetch",source/"weightcode/examples/fetch.py")
fetch=importlib.util.module_from_spec(spec);spec.loader.exec_module(fetch)
downloads=root/"downloads"
hf=fetch.hf_files(["weights/instances/ncc5c260f/","records/sessions/s9be29c2c302e4daa/run.json","records/sessions/s9be29c2c302e4daa/session.json","records/sessions/s9be29c2c302e4daa/final/"],downloads/"hf")
constants={}
for node in ast.parse((source/"weightcode/data/scan.py").read_text()).body:
    targets=node.targets if isinstance(node,ast.Assign) else [node.target] if isinstance(node,ast.AnnAssign) else []
    for target in targets:
        if isinstance(target,ast.Name) and target.id in ("SCAN_COMMIT","RAW_SHA256"):
            value=node.value
            if isinstance(value,ast.Call):
                assert target.id=="RAW_SHA256" and isinstance(value.func,ast.Name) and value.func.id=="MappingProxyType" and len(value.args)==1 and not value.keywords
                value=value.args[0]
            constants[target.id]=ast.literal_eval(value)
assert set(constants)=={"SCAN_COMMIT","RAW_SHA256"}
scan=fetch.checked_files({name:"https://raw.githubusercontent.com/brendenlake/SCAN/"+constants["SCAN_COMMIT"]+"/"+name for name in constants["RAW_SHA256"]},constants["RAW_SHA256"],downloads/"scan")
license_bytes=read("https://raw.githubusercontent.com/brendenlake/SCAN/"+constants["SCAN_COMMIT"]+"/LICENSE")
assert hashlib.sha1(b"blob "+str(len(license_bytes)).encode()+b"\0"+license_bytes).hexdigest()=="e911e49d5ecdc36c55ea3ef51e7fa82b2f874e33"
(root/"licenses").mkdir();(root/"licenses/SCAN_LICENSE.txt").write_bytes(license_bytes)
meta=json.loads(read("https://pypi.org/pypi/numpy/2.3.5/json"))
matches=[x for x in meta["urls"] if x["filename"].startswith("numpy-2.3.5-cp313-cp313-") and "manylinux" in x["filename"] and "x86_64" in x["filename"] and "musllinux" not in x["filename"]]
assert len(matches)==1
wheel=matches[0];b=read(wheel["url"]);assert digest(b)==wheel["digests"]["sha256"]
(root/"wheels").mkdir();(root/"wheels"/wheel["filename"]).write_bytes(b)
files={}
for base in ("source","downloads","wheels","licenses"):
    for p in sorted((root/base).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            b=p.read_bytes();files[str(p.relative_to(root))]={"bytes":len(b),"sha256":digest(b)}
record={"schema":"r18-weightcode-offline-inputs-v1","complete":True,"model_executed":False,"source_commit":manifest["commit"],"source_files":len(manifest["files"]),"hf_revision":fetch.HF_REVISION,"hf_sha256sums":fetch.HF_SHA256SUMS_SHA256,"hf_selected_files":len(hf),"scan_commit":constants["SCAN_COMMIT"],"scan_files":len(scan),"wheel":wheel,"files":files,"resume_wall_ns_before_archive":time.perf_counter_ns()-began,"resume_parent_cpu_ns_before_archive":time.process_time_ns()-cpu,"prior_preparation":"1a273e0bf57-10ced-17bbb: source/HF downloads complete; AST MappingProxyType read rejected; no model execution"}
(root/"INPUTS.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
out=root/"weightcode_inputs.zip"
with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name in ["INPUTS.json",*files]:
        zi=zipfile.ZipInfo(name,date_time=(2000,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;zi.external_attr=0o100644<<16
        z.writestr(zi,(root/name).read_bytes())
receipt={"root":str(root),"input_archive":str(out),"bytes":out.stat().st_size,"sha256":digest(out.read_bytes()),"files":len(files),"hf_files":len(hf),"scan_files":len(scan),"source_files":len(manifest["files"]),"inputs_sha256":digest((root/"INPUTS.json").read_bytes()),"resume_wall_ns_total":time.perf_counter_ns()-began,"resume_parent_cpu_ns_total":time.process_time_ns()-cpu,"model_executed":False}
(root/"PREPARATION_RESUME.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps(receipt))

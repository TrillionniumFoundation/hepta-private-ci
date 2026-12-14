"""Read-only public input preparation; no model or array execution."""
import ast, hashlib, importlib.util, io, json, pathlib, resource, sys, time, urllib.request, zipfile
root=pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/cell-r18-f14e5a18275d/weightcode_offline_v4")
root.mkdir(exist_ok=False)
began=time.perf_counter_ns();cpu=time.process_time_ns()
manifest=json.load(sys.stdin)
(root/"UPSTREAM_SOURCE_MANIFEST.json").write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
def read(url,cap=64*2**20):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"hepta-weightcode-reproduction"}),timeout=60) as response:
        b=response.read(cap+1)
    if len(b)>cap:raise ValueError("input bound "+url)
    return b
def digest(b):return hashlib.sha256(b).hexdigest()
def safe(p):
    if p.startswith("/") or any(x in ("",".","..") for x in p.split("/")):raise ValueError(p)
    return p
source=root/"source";source.mkdir()
raw=read("https://codeload.github.com/Gen-Verse/WeightCode/zip/297c24db4b63c09a78d3552ac5f90865eaf95c9a")
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    for item in manifest["files"]:
        name=safe(item["path"]);b=z.read("WeightCode-297c24db4b63c09a78d3552ac5f90865eaf95c9a/"+name)
        assert len(b)==item["bytes"]
        assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==item["git_sha"]
        p=source/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
spec=importlib.util.spec_from_file_location("weightcode_public_fetch",source/"weightcode/examples/fetch.py")
fetch=importlib.util.module_from_spec(spec);spec.loader.exec_module(fetch)
downloads=root/"downloads"
prefixes=["weights/instances/ncc5c260f/","records/sessions/s9be29c2c302e4daa/run.json","records/sessions/s9be29c2c302e4daa/session.json","records/sessions/s9be29c2c302e4daa/final/"]
hf=fetch.hf_files(prefixes,downloads/"hf")
constants={}
for node in ast.parse((source/"weightcode/data/scan.py").read_text()).body:
    targets=node.targets if isinstance(node,ast.Assign) else [node.target] if isinstance(node,ast.AnnAssign) else []
    for target in targets:
        if isinstance(target,ast.Name) and target.id in ("SCAN_COMMIT","RAW_SHA256"):constants[target.id]=ast.literal_eval(node.value)
assert set(constants)=={"SCAN_COMMIT","RAW_SHA256"}
scan=fetch.checked_files({name:"https://raw.githubusercontent.com/brendenlake/SCAN/"+constants["SCAN_COMMIT"]+"/"+name for name in constants["RAW_SHA256"]},constants["RAW_SHA256"],downloads/"scan")
meta=json.loads(read("https://pypi.org/pypi/numpy/2.3.5/json"))
candidates=[x for x in meta["urls"] if x["filename"].startswith("numpy-2.3.5-cp313-cp313-") and "manylinux" in x["filename"] and "x86_64" in x["filename"] and "musllinux" not in x["filename"]]
assert len(candidates)==1,[x["filename"] for x in candidates]
wheel=candidates[0];b=read(wheel["url"]);assert digest(b)==wheel["digests"]["sha256"]
w=root/"wheels"/wheel["filename"];w.parent.mkdir();w.write_bytes(b)
files={}
for base in ("source","downloads","wheels"):
    for p in sorted((root/base).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            b=p.read_bytes();files[str(p.relative_to(root))]={"bytes":len(b),"sha256":digest(b)}
record={"schema":"r18-weightcode-offline-inputs-v1","complete":True,"model_executed":False,"source_commit":manifest["commit"],"source_files":len(manifest["files"]),"hf_revision":fetch.HF_REVISION,"hf_sha256sums":fetch.HF_SHA256SUMS_SHA256,"hf_selected_files":len(hf),"scan_commit":constants["SCAN_COMMIT"],"scan_files":len(scan),"wheel":wheel,"files":files,"wall_ns_before_archive":time.perf_counter_ns()-began,"parent_cpu_ns_before_archive":time.process_time_ns()-cpu}
(root/"INPUTS.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n")
out=root/"weightcode_inputs.zip"
with zipfile.ZipFile(out,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name in ["INPUTS.json",*files]:
        zi=zipfile.ZipInfo(name,date_time=(2000,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;zi.external_attr=0o100644<<16
        z.writestr(zi,(root/name).read_bytes())
receipt={"root":str(root),"input_archive":str(out),"bytes":out.stat().st_size,"sha256":digest(out.read_bytes()),"files":len(files),"hf_files":len(hf),"scan_files":len(scan),"source_files":len(manifest["files"]),"inputs_sha256":digest((root/"INPUTS.json").read_bytes()),"wall_ns_total":time.perf_counter_ns()-began,"parent_cpu_ns_total":time.process_time_ns()-cpu,"model_executed":False}
(root/"PREPARATION.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
print(json.dumps(receipt))

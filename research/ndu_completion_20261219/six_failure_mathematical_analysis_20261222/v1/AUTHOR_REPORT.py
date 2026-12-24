import ast,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
START=time.monotonic()
CPU=time.process_time_ns()
ROOT=Path("/home/qian-qi/.cache/ndu-six-failure-mathematical-analysis-282018167c22-v1")
BASE=ROOT/"source_v1"
def need(ok,code):
    if not ok:raise ValueError(code)
def check():need(time.monotonic()-START<45,"SOURCE_WALL_LIMIT")
def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def pin(x):return dict(bytes=len(x),sha256=hashlib.sha256(x).hexdigest())
def same(x,y):return encode(x)==encode(y)
def read(path,cap=1048576):
    check();p=Path(path);s=p.lstat()
    need(p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap,"BOUNDED_REGULAR_INPUT")
    with p.open("rb") as f:r=f.read(cap+1)
    need(len(r)==s.st_size and len(r)<=cap,"COMPLETE_BYTE_READ")
    return r
def put(name,raw):
    check();need(Path(name).name==name and name not in (".",".."),"FLAT_NEW_FILENAME")
    with (BASE/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(BASE/name)==raw,"FULL_OUTPUT_BYTE_READBACK")
r=sys.stdin.buffer.read(1048577);need(len(r)<=1048576,"PAYLOAD_CAP")
payload=json.loads(r);need(payload["schema"]=="hepta.six-failure.analysis-authoring.v1","PAYLOAD_SCHEMA")
files={k:v.encode() for k,v in payload["files"].items()}
need(len(files)==13 and sum(map(len,files.values()))<524288,"FIXED_ANALYSIS_FILES")
bindings=json.loads(files["SOURCE_BINDINGS.json"])
inputs=bindings["data"]+[bindings["source_freeze"]]+bindings["implementation"]
original={}
for item in inputs:
    path=item["path"];raw=read(path)
    need(pin(raw)==dict(bytes=item["bytes"],sha256=item["sha256"]),"ORIGINAL_INPUT_PIN")
    original[path]=raw
need(files["DATA_RESULT_ORIGINAL.json"]==original[bindings["data"][0]["path"]],"ORIGINAL_RESULT_COPY")
reference=next(x for x in bindings["data"] if x["label"]=="D8")
need(files["REFERENCE_REDUCTION_ORIGINAL.json"]==original[reference["path"]],"ORIGINAL_REFERENCE_COPY")
copy_fields=("seed","k","rows","complete","original_accepted","original_actual_gates","original_root_gain","means","saved_reference_products","nominal_scale","actual_step_norm_inf","pixel_route_mean","normalized_actor2_hybrid_MAC_mean","actor2_projection_mean","actor2_projection_mean_abs_bound","pure_projection_uniform_bounds","MAC_delta_exceeds_pure_projection_bound","pixel_delta_exceeds_pure_projection_bound","hybrid_minus_linear_cost_prediction","pixel_actual_minus_linear_prediction","t_square_normalized_hybrid_cost_residual","t_square_normalized_pixel_residual","baseline_reference_bridge_mean","original_negative_counts","sign_matrix_convention","no_curvature_or_F64_gradient_bridge_claim")
for label in range(2,8):
    item=next(x for x in bindings["data"] if x["label"]=="D"+str(label));p=json.loads(original[item["path"]])
    o=json.loads(files["OBSERVATIONS_"+str(p["seed"])+"_"+str(p["k"])+".json"])
    need(all(same(o[k],p[k]) for k in copy_fields),"UNMODIFIED_SAVED_FIELDS")
    need(o["source"]==dict(name=Path(item["path"]).name,bytes=item["bytes"],sha256=item["sha256"]),"EXCERPT_SOURCE_IDENTITY")
    need(o["groups_without_IDs"]=={k:{a:b for a,b in v.items() if a!="ids"} for k,v in p["groups"].items()},"ALL_GROUP_SUM_FIELDS")
    need(o["sign_matrix_counts"]=={k:{a:len(b) for a,b in v.items()} for k,v in p["sign_matrices"].items()},"ALL_SIGN_MATRIX_LIST_LENGTHS")
    expected={k:{**{a:b for a,b in v.items() if a!="absolute_count_changes"},"absolute_count_changes_decimal":str(v["absolute_count_changes"])} for k,v in p["changed_count_families"].items()}
    need(o["changed_count_families"]==expected,"LOSSLESS_LARGE_INTEGER_RENDERING")
    need(o["new_scientific_calls"]==dict(model=p["new_model_calls"],gradient=p["new_gradient_calls"],LP=p["new_LP_solves"],exp_log=p["new_exp_log_calls"]),"NO_NEW_SCIENCE_FIELDS")
files["AUTHOR_REPORT.py"]=payload["writer"].encode()
tree=ast.parse(files["AUTHOR_REPORT.py"].decode())
need(not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree)),"NO_FUTURE_IMPORT")
for name,raw in files.items():
    if name.endswith(".json"):json.loads(raw)
ROOT.mkdir(mode=0o700,parents=False,exist_ok=False)
BASE.mkdir(mode=0o700)
for name,raw in files.items():put(name,raw)
after=[]
for path,raw in original.items():
    need(read(path)==raw,"ORIGINAL_BYTES_UNCHANGED")
    after.append(dict(path=path,**pin(raw)))
files["ORIGINALS_UNCHANGED.json"]=encode(dict(schema="hepta.six-failure-analysis.input-identity.v1",scope="Full byte equality only; no original scientific module execution.",inputs=after))
put("ORIGINALS_UNCHANGED.json",files["ORIGINALS_UNCHANGED.json"])
static=dict(schema="hepta.six-failure-analysis.static-review.v1",authoring_only=True,original_JSON_files=9,original_source_files=6,exact_excerpt_fields=True,large_JSON_integers_preserved=True,full_original_negative_ID_lists_bound=True,authored_science_modules_imported=0,new_model_calls=0,new_gradient_calls=0,new_LP_solves=0,new_diagnostic_runs=0,new_examples_executed=0,new_exp_log_calls=0,AST_files=1)
files["STATIC_REVIEW.json"]=encode(static);put("STATIC_REVIEW.json",files["STATIC_REVIEW.json"])
g1=["ATTRIBUTION_ZH.md","METHOD_CORRECTION_ZH.md","SOURCE_BINDINGS.json","INPUT_READBACK.json","PEER_SCOPE.json"]
g2=sorted(set(files)-set(g1))+["GROUPS.json","SOURCE_MANIFEST.json"]
groups=[]
for i,names in enumerate((g1,g2),1):
    count=sum((files[n].count(b"\n") if n in files else 1) for n in names)
    need(count<500,"PUBLICATION_GROUP_LINE_CAP")
    groups.append(dict(group=i,files=names,new_lines=count))
files["GROUPS.json"]=encode(dict(schema="hepta.source.publication-groups.v1",limit_exclusive=500,groups=groups))
put("GROUPS.json",files["GROUPS.json"])
manifest=dict(schema="hepta.six-failure-analysis.manifest.v1",source_only=True,original_six_acceptances_changed=False,new_scientific_execution=False,files={k:dict(**pin(v),lines=v.count(b"\n")) for k,v in files.items()})
files["SOURCE_MANIFEST.json"]=encode(manifest);put("SOURCE_MANIFEST.json",files["SOURCE_MANIFEST.json"])
need(sum(map(len,files.values()))<1048576,"FINAL_BYTES_CAP")
archive=ROOT/"SOURCE_FULL.tar.xz"
with archive.open("xb") as out:
    with tarfile.open(fileobj=out,mode="w:xz") as tar:
        for name,raw in sorted(files.items()):
            check();item=tarfile.TarInfo("source_v1/"+name);item.size=len(raw);item.mode=0o600;item.mtime=0;tar.addfile(item,io.BytesIO(raw))
    out.flush();os.fsync(out.fileno())
ar=read(archive)
with tarfile.open(fileobj=io.BytesIO(ar),mode="r:xz") as tar:
    members=tar.getmembers();need(len(members)==len(files),"ARCHIVE_MEMBER_COUNT")
    for item in members:
        need(item.isfile() and item.name.startswith("source_v1/"),"ARCHIVE_MEMBER_TYPE")
        need(tar.extractfile(item).read()==files[item.name[10:]],"ARCHIVE_FULL_MEMBER_BYTE_READBACK")
for name,raw in files.items():need(read(BASE/name)==raw,"FINAL_FULL_FILE_READBACK")
check()
print(json.dumps(dict(passed=True,scope="Source authoring, JSON field-copy verification and byte identity only.",root=str(BASE),files=len(files),manifest=pin(files["SOURCE_MANIFEST.json"]),archive=dict(path=str(archive),**pin(ar)),groups=[x["new_lines"] for x in groups],original_files=len(original),source_wall_seconds=time.monotonic()-START,source_CPU_ns=time.process_time_ns()-CPU,new_scientific_runs=0),sort_keys=True),flush=True)
check()

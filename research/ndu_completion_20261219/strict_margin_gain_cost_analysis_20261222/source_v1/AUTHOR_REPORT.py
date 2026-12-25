import ast,hashlib,io,json,os,stat,sys,tarfile,time
from pathlib import Path
START=time.monotonic();CPU=time.process_time_ns()
ROOT=Path("/home/qian-qi/.cache/ndu-strict-margin-gain-cost-analysis-282018167c22-v1")
BASE=ROOT/"source_v1"
def need(ok,code):
    if not ok:raise ValueError(code)
def check():need(time.monotonic()-START<45,"SOURCE_WALL_LIMIT")
def encode(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()
def same(x,y):return encode(x)==encode(y)
def pin(x):return dict(bytes=len(x),sha256=hashlib.sha256(x).hexdigest())
def read(path):
    check();p=Path(path);s=p.lstat()
    need(p.resolve(strict=True)==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=2097152,"BOUNDED_REGULAR_INPUT")
    with p.open("rb") as f:r=f.read(2097153)
    need(len(r)==s.st_size and len(r)<=2097152,"COMPLETE_BYTE_READ")
    return r
def put(name,raw):
    check();need(Path(name).name==name and name not in (".",".."),"FLAT_NEW_FILENAME")
    with (BASE/name).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(BASE/name)==raw,"FULL_OUTPUT_BYTE_READBACK")
r=sys.stdin.buffer.read(1048577);need(len(r)<=1048576,"PAYLOAD_CAP")
payload=json.loads(r);need(payload["schema"]=="hepta.strict-gain.analysis-authoring.v1","PAYLOAD_SCHEMA")
files={k:v.encode() for k,v in payload["files"].items()}
need(len(files)==13 and sum(map(len,files.values()))<524288,"FIXED_ANALYSIS_FILES")
bindings=json.loads(files["SOURCE_BINDINGS.json"]);inputs=bindings["data"]+bindings["prior_analysis"];original={}
for item in inputs:
    raw=read(item["path"]);need(pin(raw)==dict(bytes=item["bytes"],sha256=item["sha256"]),"ORIGINAL_INPUT_PIN");original[item["path"]]=raw
need(sum(map(len,original.values()))<=8388608,"TOTAL_ORIGINAL_BYTES_CAP")
bylabel={x["label"]:x for x in inputs}
def original_json(label):return json.loads(original[bylabel[label]["path"]])
need(files["SEARCH_RESULT_ORIGINAL.json"]==original[bylabel["S1"]["path"]],"ORIGINAL_SEARCH_COPY")
inner=original_json("S2");selected={}
for label in ("S3","S4","S5"):
    p=original_json(label);seed=p["seed"];selected[seed]=p
    o=json.loads(files["SELECTED_"+str(seed)+".json"])
    need(same(o["trial_without_summary"],{k:v for k,v in p.items() if k!="summary"}),"COMPLETE_SELECTED_META")
    need(same(o["summary_without_ID_lists"],{k:v for k,v in p["summary"].items() if k not in ("input_ids","negative_rows")}),"COMPLETE_SELECTED_SUMMARY_FIELDS")
cost=json.loads(files["INNER_WORK_SNAPSHOT.json"])
need(all(same(v,inner[k]) for k,v in cost["copied"].items()),"INNER_WORK_EXACT_FIELDS")
need(all(same(v,inner["io_before_final_result"][k]) for k,v in cost["io_copied_fields"].items()),"INNER_IO_EXACT_FIELDS")
need(cost["stream_count"]==len(inner["io_before_final_result"]["streams_closed"]) and same(cost["plan_per_trial"],inner["plan"]["per_trial"]),"INNER_COUNTS_AND_PLAN")
trial_costs=[dict(seed=t["seed"],k=t["k"],wall_before_trial_result_ns=t["wall_before_trial_result_ns"],cpu_before_trial_result_ns=t["cpu_before_trial_result_ns"],complete=t["complete"],accepted=t["decision"]["accepted"]) for t in inner["trials"]]
need(same(cost["trial_costs"],trial_costs),"ALL_SIXTEEN_TRIAL_COST_FIELDS")
bounds=json.loads(files["WEAK_LP_BOUND_FIELDS.json"])["records"];weak={}
for item,label in zip(bounds,("L1","L2","L3")):
    p=original_json(label);lp=p["LP"];weak[p["seed"]]=lp
    for key in ("profile","complete","radius","margins","dual"):need(same(item[key],lp[key]),"OLD_LP_FIELD_COPY")
    need(same(item["optimal_value"],lp["certificate"]["optimal_value"]) and same(item["dual_upper"],lp["certificate"]["dual_upper"]),"OLD_LP_VALUE_COPY")
    need(item["original_actual_success_guaranteed"] is lp["certificate"]["actual_success_guaranteed"],"OLD_LP_SCOPE")
def hx(x):return int(x,0)
def ratio(n,d):
    need(d>0 and max(abs(n).bit_length(),d.bit_length())<=16384,"SAVED_SCALAR_RATIO_BIT_CAP")
    return dict(numerator_hex=hex(n),denominator_hex=hex(d))
ratios=json.loads(files["SAVED_SCALAR_RATIOS.json"])["rows"]
for row in ratios:
    p=selected[row["seed"]];s=p["summary"];g=p["decision"]["actual_root_gain"];pred=p["decision"]["reference_prediction"];v=weak[row["seed"]]["certificate"]["optimal_value"]
    minimum=-hx(s["mean_delta"]["macs"]["numerator_hex"]);md=hx(s["mean_delta"]["macs"]["denominator_hex"]);bn=hx(s["mean_before"]["macs"]["numerator_hex"]);bd=hx(s["mean_before"]["macs"]["denominator_hex"])
    expected=dict(seed=p["seed"],k=p["k"],relative_MAC_saving=ratio(minimum*bd,md*bn),
        gain_over_selected_reference={e:ratio(int(g[e])*hx(pred["denominator_hex"]),(1<<160)*hx(pred["numerator_hex"])) for e in ("lo","hi")},
        gain_over_original_weak_LP={e:ratio(int(g[e])*hx(v["denominator_hex"]),(1<<160)*hx(v["numerator_hex"])) for e in ("lo","hi")},
        all_search_forward_MAC_break_even_if_one_selected_seed_serves_same_distribution=ratio(inner["actual_work"]["totals"]["macs_returned"]*md,minimum))
    need(same(row,expected),"SAVED_SCALAR_UNIT_RATIOS_ONLY")
files["AUTHOR_REPORT.py"]=payload["writer"].encode();tree=ast.parse(files["AUTHOR_REPORT.py"].decode())
need(not any(isinstance(n,ast.ImportFrom) and n.module=="__future__" for n in ast.walk(tree)),"NO_FUTURE_IMPORT")
for name,raw in files.items():
    if name.endswith(".json"):json.loads(raw)
ROOT.mkdir(mode=0o700,parents=False,exist_ok=False);BASE.mkdir(mode=0o700)
for name,raw in files.items():put(name,raw)
after=[]
for path,raw in original.items():need(read(path)==raw,"ORIGINAL_BYTES_UNCHANGED");after.append(dict(path=path,**pin(raw)))
files["ORIGINALS_UNCHANGED.json"]=encode(dict(schema="hepta.strict-gain-analysis.input-identity.v1",scope="Full byte equality only; no original scientific module execution.",inputs=after));put("ORIGINALS_UNCHANGED.json",files["ORIGINALS_UNCHANGED.json"])
static=dict(schema="hepta.strict-gain-analysis.static-review.v1",source_authoring_only=True,original_files=len(original),complete_copy_fields_verified=True,saved_scalar_unit_ratio_records_verified=3,scalar_ratio_fraction_bit_cap=16384,old_LP_resolved=0,new_model_calls=0,new_gradient_calls=0,new_LP_solves=0,new_diagnostic_runs=0,new_examples_executed=0,new_exp_log_calls=0,AST_files=1,historical_outer_exit_one_preserved=True)
files["STATIC_REVIEW.json"]=encode(static);put("STATIC_REVIEW.json",files["STATIC_REVIEW.json"])
names=sorted(files)+["GROUPS.json","SOURCE_MANIFEST.json"];lines=sum(v.count(b"\n") for v in files.values())+2
need(lines<500,"PUBLICATION_GROUP_LINE_CAP")
files["GROUPS.json"]=encode(dict(schema="hepta.source.publication-groups.v1",limit_exclusive=500,groups=[dict(group=1,files=names,new_lines=lines)]));put("GROUPS.json",files["GROUPS.json"])
manifest=dict(schema="hepta.strict-gain-analysis.manifest.v1",source_only=True,original_five_gates_changed=False,historical_outer_H_exit_one_preserved=True,new_scientific_execution=False,files={k:dict(**pin(v),lines=v.count(b"\n")) for k,v in files.items()})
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
    for item in members:need(item.isfile() and item.name.startswith("source_v1/") and tar.extractfile(item).read()==files[item.name[10:]],"ARCHIVE_FULL_MEMBER_BYTE_READBACK")
for name,raw in files.items():need(read(BASE/name)==raw,"FINAL_FULL_FILE_READBACK")
check()
print(json.dumps(dict(passed=True,scope="Report authoring, copied saved fields, saved-scalar unit ratios and byte identities only.",root=str(BASE),files=len(files),manifest=pin(files["SOURCE_MANIFEST.json"]),archive=dict(path=str(archive),**pin(ar)),groups=[lines],original_files=len(original),source_wall_seconds=time.monotonic()-START,source_CPU_ns=time.process_time_ns()-CPU,new_scientific_runs=0),sort_keys=True),flush=True)
check()

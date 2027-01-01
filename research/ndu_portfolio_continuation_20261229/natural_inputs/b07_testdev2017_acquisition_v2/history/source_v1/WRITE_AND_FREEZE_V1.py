import ast
import hashlib
import json
from pathlib import Path
import stat
import sys

payload = json.load(sys.stdin)
root = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/b07_testdev2017_acquisition_source_v1")
C = root.parent
if payload["root"] != str(root):
    raise ValueError("fixed source-only destination")
def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode("utf-8")
def pin(path, raw=None):
    raw = path.read_bytes() if raw is None else raw
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def put(name, value):
    raw = value.encode("utf-8") if type(value) is str else encoded(value)
    target = root/name
    with target.open("xb") as output:
        output.write(raw)
    return pin(target, raw)
def static_literal(node):
    if isinstance(node, ast.Constant) and type(node.value) in (str, int):
        return node.value
    if isinstance(node, (ast.Tuple, ast.List)):
        values = [static_literal(x) for x in node.elts]
        return tuple(values) if isinstance(node, ast.Tuple) else values
    if isinstance(node, ast.Dict):
        return {static_literal(k): static_literal(v) for k,v in zip(node.keys,node.values)}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        left, right = static_literal(node.left), static_literal(node.right)
        if type(left) is int and type(right) is int:
            return left*right
    raise ValueError("not a permitted static literal")
trees = {name: ast.parse(text, filename=name) for name,text in payload["sources"].items()}
contract = trees["b07_contract.py"]
constants = {}
for node in contract.body:
    if isinstance(node, ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
        name = node.targets[0].id
        if name in ("CAPTURES","LIMITS","METADATA","URL","ARCHIVE_BYTES","ETAG","LAST_MODIFIED","CENTRAL_OFFSET"):
            constants[name] = static_literal(node.value)
if len(constants) != 8:
    raise ValueError("eight static declarations")
before, raw_metadata = [], {}
for role, relative, length, digest in constants["METADATA"]:
    path = C/relative
    state = path.lstat()
    if not stat.S_ISREG(state.st_mode) or state.st_nlink!=1 or state.st_size!=length:
        raise ValueError("regular metadata input")
    raw = path.read_bytes()
    observed = pin(path,raw)
    if observed["bytes"]!=length or observed["sha256"]!=digest:
        raise ValueError("metadata byte identity: "+role)
    raw_metadata[role] = raw
    before.append(dict(observed,role=role))
captures = raw_metadata["split"].decode().splitlines()
if tuple(captures)!=constants["CAPTURES"]:
    raise ValueError("official thirty names")
census = json.loads(raw_metadata["finite_index"])
if [r["capture_id"] for r in census["rows"]]!=captures or not all(
    r["weight"]=={"numerator":1,"denominator":30} and r["window_start"]==0 for r in census["rows"]):
    raise ValueError("fixed finite index")
rows = json.loads(raw_metadata["directory"])["members"]
lookup = {r["name"]:r for r in rows}
ordered = sorted(rows,key=lambda r:r["local_header_offset"])
if len(rows)!=2187 or len(lookup)!=2187 or len({r["local_header_offset"] for r in rows})!=2187:
    raise ValueError("full central-directory identities")
ranges, summary = [], []
for capture in captures:
    prefix = "DAVIS/JPEGImages/480p/"+capture+"/"
    wanted = [lookup[prefix+("%05d.jpg"%i)] for i in range(8)]
    start, boundary = wanted[0]["local_header_offset"], lookup[prefix+"00008.jpg"]["local_header_offset"]
    if [r for r in ordered if start<=r["local_header_offset"]<boundary]!=wanted:
        raise ValueError("not exactly the eight selected local entries")
    items = []
    for i,row in enumerate(wanted):
        next_offset = wanted[i+1]["local_header_offset"] if i<7 else boundary
        span = next_offset-row["local_header_offset"]
        extra = span-30-len(row["name"].encode("ascii"))-row["compressed_bytes"]
        if row["flags"]!=0 or row["method"]!=8 or extra!=28:
            raise ValueError("fixed local profile")
        if not (0<row["compressed_bytes"]<=524288 and 0<row["uncompressed_bytes"]<=524288):
            raise ValueError("fixed member cap")
        items.append(dict(row,frame_index=i,role="past" if i<4 else "future",
                          span_bytes=span,local_extra_bytes=extra))
    ranges.append({"capture_id":capture,"start":start,"end":boundary-1,"body_bytes":boundary-start,
                   "boundary_name":prefix+"00008.jpg","members":items,
                   "jpeg_file_bytes":sum(r["uncompressed_bytes"] for r in wanted)})
    summary.append({k:v for k,v in ranges[-1].items() if k!="members"})
if sum(r["body_bytes"] for r in ranges)!=35219964 or sum(r["jpeg_file_bytes"] for r in ranges)!=35286492:
    raise ValueError("predeclared metadata totals")
if max(r["body_bytes"] for r in ranges)!=2135898:
    raise ValueError("predeclared maximal range")
plan = {"schema":"hepta.b07-testdev2017-range-plan.v1","status":"SOURCE_ONLY_METADATA_PLAN",
        "archive":{"url":constants["URL"],"bytes":constants["ARCHIVE_BYTES"],"etag":constants["ETAG"],
                   "last_modified":constants["LAST_MODIFIED"],"central_directory_offset":constants["CENTRAL_OFFSET"]},
        "limits":constants["LIMITS"],"ranges":ranges,
        "totals":{"range_count":30,"jpeg_members":240,"past_members":120,"future_members":120,
                  "zero_directory_members":0,"range_body_bytes":35219964,
                  "jpeg_file_bytes":35286492,"head_plus_get_attempts":31}}
if any(r["body_bytes"]+16384>3*1048576 for r in ranges) or 35219964+31*16384>48*1048576:
    raise ValueError("fixed application response cap")
ast.parse(payload["writer"],filename="WRITE_AND_FREEZE_V1.py")
root.mkdir(mode=0o700,parents=False,exist_ok=False)
records = []
for name,text in payload["sources"].items():
    if Path(name).name!=name or not name.endswith(".py"):
        raise ValueError("source basename")
    records.append(put(name,text))
records.append(put("WRITE_AND_FREEZE_V1.py",payload["writer"]))
records.append(put("PROTOCOL_V1_ZH.md",payload["protocol"]))
plan_pin = put("RANGE_PLAN_V1.json",plan)
records.append(plan_pin)
records.append(put("SOURCE_PINS_V1.json",{"schema":"hepta.b07-acquisition-metadata-pins.v1","files":before,
    "scope":"metadata/source bytes only; no archive member payload read"}))
records.append(put("METADATA_LAYOUT_REVIEW_V1.json",{
    "schema":"hepta.b07-testdev2017-source-layout-review.v1","status":"SOURCE_ONLY_METADATA_LAYOUT",
    "ranges":summary,"totals":plan["totals"],"max_range_bytes":2135898,
    "max_jpeg_bytes":max(r["uncompressed_bytes"] for g in ranges for r in g["members"]),
    "ast_only_python_files":sorted(list(payload["sources"])+["WRITE_AND_FREEZE_V1.py"]),
    "candidate_imports":0,"candidate_functions_executed":0,"network_requests":0,"media_reads":0,
    "zip_decompressions":0,"model_calls":0,"numeric_experiments":0,
    "previous_metadata_read_jobs":["1a2c70ef211-49c7-2284a","1a2c7105f45-49c7-2289a"]}))
freeze_rows = [{"relative_path":Path(r["path"]).name,"bytes":r["bytes"],"sha256":r["sha256"]} for r in records]
freeze = put("SOURCE_FREEZE_V1.json",{"schema":"hepta.b07-testdev2017-acquisition-source-freeze.v1",
                                    "status":"SOURCE_ONLY","files":freeze_rows})
locations = put("SOURCE_LOCATIONS_V1.json",{"schema":"hepta.b07-testdev2017-source-locations.v1",
                                          "files":records})
invocation = put("ACQUISITION_INVOCATION_V1.json",{
    "schema":"hepta.b07-testdev2017-acquisition-invocation.v1","status":"SOURCE_ONLY_PENDING_ROOT_GATE",
    "host":"rog","executable":"/usr/bin/python3",
    "args":["-I","-S","-B",str(root/"acquire_testdev.py"),"--source-freeze",freeze["path"],
            "--freeze-sha256",freeze["sha256"],"--plan-sha256",plan_pin["sha256"]],
    "output_root":str(C.parent/"private-inputs/b07-testdev2017-selected-jpegs-20261229-v1"),
    "idempotency_key":"ndu-b07-testdev2017-jpeg-acquire-20261229-v1",
    "timeout_seconds":600,"cpu_quota_percent":100,"memory_max_bytes":268435456,"nice":15,
    "source_freeze":freeze,"range_plan":plan_pin,
    "no_execution_performed_by_source_writer":True})
after = []
for old in before:
    current=pin(Path(old["path"]))
    if {k:old[k] for k in ("path","bytes","sha256")}!=current:
        raise ValueError("metadata changed after authoring")
    after.append(dict(current,role=old["role"]))
identity = put("IDENTITY_REVIEW_V1.json",{
    "schema":"hepta.b07-acquisition-source-identity-review.v1","status":"SOURCE_ONLY_EXACT",
    "metadata_before":before,"metadata_after":after,"source_files":records,
    "source_group_handwritten_lines":{
        "01_contract_and_local_zip":sum(payload["sources"][n].count("\n") for n in ("b07_contract.py","b07_zip.py")),
        "02_private_io_and_http":sum(payload["sources"][n].count("\n") for n in ("b07_io.py","b07_http.py")),
        "03_entry_and_metadata_writer":payload["sources"]["acquire_testdev.py"].count("\n")+payload["writer"].count("\n")},
    "runtime_execution_pending":True})
candidate = put("SOURCE_CANDIDATE_V1.json",{
    "schema":"hepta.b07-testdev2017-acquisition-candidate.v1","status":"SOURCE_ONLY",
    "source_freeze":freeze,"locations":locations,"range_plan":plan_pin,"invocation":invocation,
    "identity_review":identity,"source_files":len(records),"metadata_inputs":8,
    "scientific_or_network_execution_observed":False,
    "review_split":{"root":["b07_contract.py","acquire_testdev.py","PROTOCOL_V1_ZH.md"],
                    "independent_peer":["b07_io.py","b07_http.py","b07_zip.py"]},
    "limits":constants["LIMITS"],"publication":"source and safe metadata only; JPEG/range/header outputs private"})
print(json.dumps({"status":"SOURCE_ONLY_CREATED","root":str(root),"candidate":candidate,
    "freeze":freeze,"locations":locations,"invocation":invocation,"plan":plan_pin,
    "identity":identity,"files":records},sort_keys=True,ensure_ascii=False))

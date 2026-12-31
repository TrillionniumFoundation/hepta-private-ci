"""Read existing artifacts and compare identities; no optimizer or feature/head calls."""
import ast
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile

ROOT = Path("/home/agent/hepta-main-63013-audit/source/tools/hcsn/task_margin_edit_20261230_r3")
ROBUST = Path("/home/agent/hepta-ewma-robust-b949")
OUT = Path("/home/agent/hepta-conditioning-630-independent-b949")
OUT.mkdir(parents=True, exist_ok=True)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())

def npy(raw):
    if raw[:6] != b"\x93NUMPY" or raw[6:8] not in (b"\1\0", b"\2\0"):
        raise ValueError("Unsupported exact NPY")
    start = 10 if raw[6:8] == b"\1\0" else 12
    n = int.from_bytes(raw[8:start], "little")
    header = ast.literal_eval(raw[start:start+n].decode("latin1"))
    if header["fortran_order"]:
        raise ValueError("Unexpected Fortran array")
    form = {"<f8":"d", "<f4":"f", "<i8":"q", "|i1":"b"}[header["descr"]]
    body = raw[start+n:]
    count = 1
    for dim in header["shape"]:
        count *= dim
    if len(body) != struct.calcsize("<"+form)*count:
        raise ValueError("Malformed NPY length")
    return header, struct.unpack("<"+str(count)+form, body)

expected = json.loads((OUT/"FIXED_INPUTS.json").read_bytes())
actual_files = []
for record in expected:
    raw = (ROOT/record["path"]).read_bytes()
    actual = {"path":record["path"], **pin(raw)}
    if actual != record:
        raise ValueError(("Changed frozen source", record["path"]))
    actual_files.append(actual)
if len(actual_files) != 16:
    raise ValueError("Required sixteen files")

archives = {}
for name, compact_name in (("REACHABILITY_V1.zip","REACHABILITY_V1.json"),
                           ("CONDITIONING_LOCAL_V1.zip","CONDITIONING_LOCAL_V1.json")):
    with zipfile.ZipFile(ROOT/"results"/name) as z:
        names=z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive member")
        data={n:z.read(n) for n in names}
    original=json.loads(data["results/RESULTS.json"])
    compact=json.loads((ROOT/"results"/compact_name).read_bytes())
    if original != compact:
        raise ValueError("Compact result differs from actual archived result")
    checks={}
    for short, digest in original["source_sha256"].items():
        raw=data["sources/"+short]
        if pin(raw)["sha256"] != digest:
            raise ValueError("Archived source claim differs")
        local=ROOT/short
        if local.exists():
            if raw != local.read_bytes():
                raise ValueError("Main file differs from archived source")
            checks[short]="exact local and archived bytes"
        else:
            checks[short]="archived original; not part of sixteen-file delta"
    archives[name]=dict(pin=pin((ROOT/"results"/name).read_bytes()),
        members=[dict(path=n,**pin(data[n])) for n in names],
        compact_json_semantically_identical=True, source_checks=checks,
        result=original)
reach=archives["REACHABILITY_V1.zip"]["result"]
cond=archives["CONDITIONING_LOCAL_V1.zip"]["result"]
with zipfile.ZipFile(ROOT/"results"/"REACHABILITY_V1.zip") as z:
    check_raw=z.read("results/INDEPENDENT_CHECK.json")
    fields_raw=z.read("results/FIELDS.npz")
    identity=json.loads(z.read("ARTIFACT_IDENTITY.json"))
if check_raw != (ROOT/"results"/"REACHABILITY_CHECK_V1.json").read_bytes():
    raise ValueError("Independent check archive mismatch")
if pin(fields_raw)["sha256"] != reach["field_archive_sha256"]:
    raise ValueError("Reachability field pin")
with zipfile.ZipFile(ROOT/"results"/"CONDITIONING_LOCAL_V1.zip") as z:
    local_identity = json.loads(z.read("IDENTITY.json"))
    stdout = z.read("results/stdout.log") if "results/stdout.log" in z.namelist() else None
if local_identity != json.loads((ROOT/"results"/"CONDITIONING_LOCAL_IDENTITY.json").read_bytes()):
    raise ValueError("Local identity mismatch")
original_r2=(ROBUST/"inputs"/"TASK_EDIT_RESULTS.zip").read_bytes()
if pin(original_r2)["sha256"] != reach["input_archive_sha256"]:
    raise ValueError("R2 mismatch")
with zipfile.ZipFile(io.BytesIO(original_r2)) as z:
    train_raw=z.read("results/TRAIN_EPISODES.jsonl.gz")
    original_fields_raw=z.read("results/FIELDS.npz")
train=[json.loads(line) for line in gzip.decompress(train_raw).splitlines()]
if len(train) != 384 or pin(train_raw)["sha256"] != reach["training_member_sha256"]:
    raise ValueError("Original train mismatch")
with zipfile.ZipFile(io.BytesIO(original_fields_raw)) as z:
    old_header, old=npy(z.read("ewma_prior.npy"))
with zipfile.ZipFile(io.BytesIO(fields_raw)) as z:
    h, old_reach=npy(z.read("ewma_prior.npy"))
if old_header != h or old != old_reach:
    raise ValueError("Original prior mismatch")
with zipfile.ZipFile(ROBUST/"run1/diagnostic/ewma_INPUTS.npz") as z:
    _, old_robust=npy(z.read("prior.npy"))
    _, rms=npy(z.read("RMS.npy"))
    _, features=npy(z.read("H.npy"))
    _, selected=npy(z.read("selected_indices.npy"))
    _, robust_signs=npy(z.read("signs.npy"))
if old_robust != old or tuple(reach["probes"]["ewma"]["rms"]) != rms:
    raise ValueError("Stored prior or named RMS differ between objects")
if tuple(v for r in train for v in r["features"]["ewma"]) != features:
    raise ValueError("Robust train features differ")
up=reach["probes"]["ewma"]
removed=set(up["constraint_row_indices"])-set(selected)
if not set(selected).issubset(up["constraint_row_indices"]) or len(removed) != 22:
    raise ValueError("Unexpected scope difference")
up_signs=dict(zip(up["constraint_row_indices"],up["constraint_signs"]))
if any(int(s)!=up_signs[i] for i,s in zip(selected,robust_signs)):
    raise ValueError("Common row signs differ")
if any(train[i]["kind"]=="static" or up_signs[i]==train[i]["label"] for i in removed):
    raise ValueError("Removed rows are not exactly old dynamic errors")
metadata={}
for name, rp in reach["probes"].items():
    cp=cond["representations"][name]
    metadata[name]=dict(
        constraint_roles=dict(Counter(rp["constraint_roles"])),
        margin_floor_rows=sum(x==0.0001 for x in rp["required_margins"]),
        larger_margin_rows=sum(x>0.0001 for x in rp["required_margins"]),
        maximum_required_margin=max(rp["required_margins"]),
        required_dual_lower=rp["exact_required_margin_dual"]["lower_bound_rounded_down"],
        required_dual_exact=rp["exact_required_margin_dual"]["lower_bound_exact"],
        buffered_lp_cost=rp["reported_minimum_buffered_lp_cost"],
        solver_seconds=rp["solver_seconds"], simplex_iterations=rp["simplex_iterations"],
        stored_check=rp["stored_check"],
        spectra={k:{tag:{key:val for key,val in rec.items()
                if key not in ("singular_values","qr_pivots","qr_abs_diagonal")}
                for tag,rec in value.items()} if k!="one_positive_row_per_mirror_pair"
                else {key:val for key,val in value.items()
                    if key not in ("singular_values","qr_pivots","qr_abs_diagonal")}
                for k,value in cp["spectra"].items()},
        mirror_pairs=cp["mirror_pairs"], maximum_mirror_odd_residual=cp["maximum_mirror_odd_residual"],
        actual_saved_update=cp["actual_saved_update"],
        dual=cp["dual"], belief_column_projection=cp["belief_column_projection"],
        stored_belief_scores=cp["stored_belief_scores"])
for a in archives.values():
    del a["result"]
report=dict(schema="hepta.main630.task-conditioning-independent-read.v1",
    utc=datetime.now(timezone.utc).isoformat(),
    fixed_main="63013c416ce53a464de2d071e6891b1d03b87e1d",
    robust_source="687d94368dc7e49eee058c616ee7b5d22574699c",
    robust_result="576f0fc6709891914a7a4b2e26c306393c1fe70d",
    scope="stdlib parsing and identity/finite stored-value comparison only; no optimizer, SVD, QR, feature forward, head readout, or qualification rerun",
    files=actual_files, archives=archives,
    independent_check_exact_bytes_match=True,
    reachability_artifact_identity=identity,
    local_conditioning_identity=local_identity,
    original_rog_collection_status=json.loads((ROOT/"results/CONDITIONING_COLLECTION_STATUS.json").read_bytes()),
    object_comparison=dict(shared_original_train_rows=384, shared_feature_width=24,
        shared_prior_exact=True, shared_features_exact=True, shared_named_rms_exact=True,
        shared_four_target_seeds=up["selected_seeds"], shared_signs_for_common_rows=True,
        upstream_constraints=354, robust_original_constraints=332,
        removed_count=len(removed), removed_indices=sorted(removed),
        removed_row_ids=[train[i]["row_id"] for i in sorted(removed)],
        all_removed_are_dynamic_old_wrong=True,
        upstream_mu="max(0.05*abs(original actual float64 score),float64(1e-4)); targets float64(1e-4)",
        upstream_solver_margin_factor=up["solver_margin_factor"],
        robust_original_mu="exact rational 1/10000 on all 332 rows",
        upstream_no_norm_cap_in_solver=up["norm_cap_in_solver"] is None,
        upstream_stored_budget=up["stored_budget_for_comparison"]),
    original_metrics=metadata,
    newly_executed=dict(lp=0,svd=0,qr=0,model_feature_forward=0,head_score_rows=0,
                       calibration_rows_decoded=0,heldout_rows_decoded=0))
(OUT/"READ_ONLY_RECEIPT.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
print(json.dumps({"files_verified":len(actual_files),"archive_members":{k:len(v["members"]) for k,v in archives.items()},
"object_comparison":report["object_comparison"],"metrics":{n:{k:p[k] for k in
("margin_floor_rows","larger_margin_rows","maximum_required_margin","required_dual_lower",
"buffered_lp_cost","solver_seconds","simplex_iterations")} for n,p in metadata.items()},
"receipt":pin((OUT/"READ_ONLY_RECEIPT.json").read_bytes()),"newly_executed":report["newly_executed"]},ensure_ascii=False))

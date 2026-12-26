"""Read only the original WeightCode V4 dataset using unchanged account auth."""
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/cell-r18-f14e5a18275d/weightcode_input_diagnosis")
ACCOUNT_SOURCE = Path("/home/qian-qi/.hepta-kaggle-adoption-releases/ordinary-account-private-inputs-nbm-20261204-create-ref-v1/account_launcher.py")
BATCH = Path("/home/qian-qi/.hepta-kaggle-adoption-releases/batch-private-inputs-nbm-20261204-create-ref-v1")
TASK = "cell-r18-weightcode-scan-f14e-20261214-v4"
INPUT_REQUEST = "hc-76742fafbe29aada6511036c04f625792fcd3877-inputs"
REF = "fosun1/hepta-input-b40f9492d8b57820f4ca40a0"
EXPECTED_ACCOUNT = "29cbb855e5aff1a8c9bf65afad57fcdce16ba713a5a1ca5dbec58bedf8902686"
EXPECTED_MANIFEST = "06aa7b79c5b2f45f8b7e6ddf690f1e9c1bad787b8bd24703b4237ace7298fad3"
MANIFEST = Path("/home/qian-qi/.local/state/hepta-compute/jobs/76742fafbe29aada6511036c04f625792fcd3877ee5f7142bcea2f22d41f7616/private-input-manifest.json")
def sha(b): return hashlib.sha256(b).hexdigest()
def attr(d, camel, snake, default=None): return d.get(camel, d.get(snake, default))
def write(name, obj):
    raw=(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False)+"\n").encode()
    with (ROOT/name).open("xb") as f:f.write(raw)
    return sha(raw)
def main():
    os.umask(0o077)
    logging.disable(logging.CRITICAL)
    sources={
      str(ACCOUNT_SOURCE):"8eafc6f286b23cb63616d259dc62b16d6f076b70e115a007ed2148c4e022f870",
      str(BATCH/"kaggle_transport.py"):"54cf44baba15112b4cc6bc9b31d83bae2cbc1b9c0f7c4df0a5507368f04914e2"}
    for p,h in sources.items():
        if sha(Path(p).read_bytes())!=h:raise RuntimeError("fixed_source_changed")
    raw=MANIFEST.read_bytes()
    if sha(raw)!=EXPECTED_MANIFEST:raise RuntimeError("original_manifest_changed")
    declared=json.loads(raw)
    if declared["owning_task"]!=TASK or len(declared["files"])!=1:raise RuntimeError("manifest_scope")
    item=declared["files"][0]
    if (item["name"],item["bytes"],item["sha256"])!=("weightcode_inputs.zip",21662163,"0f431599fdcdac95d58e2230892694c7cc5368c6d46a4f4f3c77dd1fb5871bad"):raise RuntimeError("input_identity")
    archive_path=Path(item["path"])
    if archive_path.stat().st_size!=item["bytes"] or sha(archive_path.read_bytes())!=item["sha256"]:raise RuntimeError("archive_changed")
    with zipfile.ZipFile(archive_path) as z:
        inner={i.filename:i.file_size for i in z.infolist()}
        if len(inner)!=len(z.infolist()):raise RuntimeError("duplicate_archive_members")
    spec=importlib.util.spec_from_file_location("fixed_sunfo_account_launcher",ACCOUNT_SOURCE)
    launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
    # Only account-selection metadata is read; no credential-file content is
    # inspected or printed by this diagnostic. The unchanged configured loader
    # performs its ordinary OAuth/introspection and any normal refresh.
    config=json.loads(launcher.CONFIG.read_text())
    entry,_=launcher.invocation("sunfo","batch",["capabilities"],config)
    if entry["username"]!="fosun1" or launcher.RELEASES["batch"]!=BATCH:raise RuntimeError("account_selection")
    for key in ("KAGGLE_API_TOKEN","KAGGLE_USERNAME","KAGGLE_KEY","KAGGLE_CONFIG_DIR"):os.environ.pop(key,None)
    sys.path.insert(0,str(BATCH))
    import kaggle_transport
    kaggle_transport.KaggleTransport._load_credentials=launcher.isolated_oauth_load
    transport=kaggle_transport.KaggleTransport(timeout=30,credentials_file=entry["credentials_file"],expected_username=entry["username"])
    account=transport.account()
    if account.get("authenticated") is not True or sha(("kaggle:"+account["username"].casefold()).encode())!=EXPECTED_ACCOUNT:raise RuntimeError("account_identity")
    owner,slug=REF.split("/")
    meta=transport.call("input_get",{"owner_slug":owner,"dataset_slug":slug})
    observed={k:attr(meta,c,k) for k,c in (("id","id"),("ref","ref"),("owner_ref","ownerRef"),("is_private","isPrivate"),("current_version_number","currentVersionNumber"))}
    expected=dict(id=14377759,ref=REF,owner_ref=owner,is_private=True,current_version_number=1)
    description=attr(meta,"description","description")
    if observed!=expected or not isinstance(description,str) or sha(description.encode())!="468c52f0825d79ad0e696c109d403585c2ffe166deb3c200a93c189a033a6ff7":raise RuntimeError("dataset_identity_or_description")
    pages=[];seen={};token=None;tokens=set()
    for page_number in range(1,5):
        args={"owner_slug":owner,"dataset_slug":slug,"dataset_version_number":1,"page_size":100}
        if token:args["page_token"]=token
        raw_page=transport.call("input_files",args)
        if not isinstance(raw_page,dict):raise RuntimeError("file_page_type")
        entries=attr(raw_page,"datasetFiles","dataset_files",[])
        summary={"page":page_number,"top_level_types":{k:type(v).__name__ for k,v in raw_page.items()},"response_sha256":sha(json.dumps(raw_page,sort_keys=True,separators=(",",":")).encode()),"file_rows":[]}
        for key,value in raw_page.items():
            if isinstance(value,list):
                summary.setdefault("list_shapes",{})[key]={"length":len(value),"first_row_keys":sorted(value[0]) if value and isinstance(value[0],dict) else None}
        if not isinstance(entries,list):raise RuntimeError("file_rows_type")
        for row in entries:
            if not isinstance(row,dict):raise RuntimeError("file_row_type")
            name=row.get("name");size=attr(row,"totalBytes","total_bytes")
            if not isinstance(name,str) or len(name)>1024 or name in seen:raise RuntimeError("file_name_invalid_or_duplicate")
            seen[name]=size
            summary["file_rows"].append({"name":name,"bytes":size,"bytes_type":type(size).__name__,"row_keys":sorted(row)})
        token=attr(raw_page,"nextPageToken","next_page_token")
        summary["has_next_page"]=bool(token)
        summary["next_page_token_sha256"]=sha(token.encode()) if isinstance(token,str) and token else None
        pages.append(summary)
        if not token:break
        if not isinstance(token,str) or token in tokens:raise RuntimeError("pagination_cycle_or_type")
        tokens.add(token)
    else:raise RuntimeError("same_native_four_page_bound")
    normalized={}
    normalization_valid=True
    for name,size in seen.items():
        if type(size) is int and size>=0:normalized[name]=size
        elif isinstance(size,str) and size.isdecimal():normalized[name]=int(size)
        else:normalization_valid=False
    declared_map={item["name"]:item["bytes"]}
    diagnosis={"schema":"r18-weightcode-original-input-readonly-diagnosis-v1","task_id":TASK,"input_request_id":INPUT_REQUEST,"dataset_ref":REF,"dataset_identity":observed,"account_identity_sha256":EXPECTED_ACCOUNT,"source_sha256":sources,"declared_files":declared_map,"remote_files":seen,"remote_count":len(seen),"zip_member_count":len(inner),"pages":pages,"native_exact_comparison_equal":seen==declared_map,"numeric_type_normalization_valid":normalization_valid,"numeric_normalized_equals_declared":normalization_valid and normalized==declared_map,"numeric_normalized_equals_inner_zip":normalization_valid and normalized==inner,"numeric_normalized_equals_prefixed_inner_zip":normalization_valid and normalized=={"weightcode_inputs/"+k:v for k,v in inner.items()},"dataset_mutated":False,"input_owner_changed":False,"router_lease_forged":False,"submission_attempted":False,"admission_status_changed":False,"auth_profile_changed":False,"scope":"Read-only diagnosis only; no result here admits, adopts, repairs or submits the original input."}
    h=write("REMOTE_FILES.json",diagnosis)
    print(json.dumps({"result":"read_only_complete","receipt_sha256":h,"remote_count":len(seen),"zip_member_count":len(inner),"native_exact_equal":diagnosis["native_exact_comparison_equal"],"normalized_declared_equal":diagnosis["numeric_normalized_equals_declared"],"normalized_inner_equal":diagnosis["numeric_normalized_equals_inner_zip"],"normalized_prefixed_inner_equal":diagnosis["numeric_normalized_equals_prefixed_inner_zip"],"file_preview":list(seen.items())[:8]},sort_keys=True))
if __name__=="__main__":
    try:main()
    except BaseException as e:
        value={"schema":"r18-weightcode-input-readonly-diagnostic-failure","error_code":getattr(e,"code",type(e).__name__),"task_id":TASK,"dataset_ref":REF,"dataset_mutated":False,"submission_attempted":False}
        write("FAILURE.json",value);print(json.dumps(value,sort_keys=True));raise SystemExit(1)

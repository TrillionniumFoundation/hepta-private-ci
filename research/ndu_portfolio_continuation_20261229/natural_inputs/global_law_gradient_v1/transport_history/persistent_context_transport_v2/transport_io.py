"""Exact output inventory, lossless byte packaging, and public/private separation."""
import hashlib
import json
import os
import time
from pathlib import Path
import zipfile

ARTIFACT_CAP = 8 * 1024 * 1024
TOTAL_ARTIFACT_CAP = 128 * 1024 * 1024
MAX_DELIVERY_FILES = 128
PART_BYTES = 4 * 1024 * 1024
MEMBER_BOUND = 8 * 1024 * 1024
PUBLIC_NAMES = ("PARTIAL.jsonl","HOOK_ROWS.jsonl","EPISODES.json","IMPLICIT_TRACE.json","QUALIFICATION.json")
OPTIONAL_PUBLIC_NAMES = ("FAILURE.json","BOOTSTRAP_FAILURE.json")
PRIVATE_GROUPS = {
    "parameters": [kind+"."+name+".pt" for kind in ("image","speech")
        for name in ("baseline_parameters","directions","AD.gradients","CHAIN.gradients")],
    "functional": [kind+".functional.pt" for kind in ("image","speech")],
    "episodes": [kind+"."+name+".pt" for kind in ("image","speech") for name in ("AD","CHAIN","RESTORE")],
}
for group in ("input_encoder","context_head","recurrent_body","output_decoder"):
    PRIVATE_GROUPS["fd_"+group] = [kind+".FD_"+group+"_h"+str(h)+"_"+side+".pt"
        for kind in ("image","speech") for h in (10,12) for side in ("plus","minus")]
PRIVATE_NAMES = tuple(name for names in PRIVATE_GROUPS.values() for name in names)
if len(PRIVATE_NAMES)!=48 or len(set(PRIVATE_NAMES))!=48 or len(PUBLIC_NAMES)!=5:
    raise ValueError("fixed persistent-context output inventory")

def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_exact(path, expected, maximum=ARTIFACT_CAP):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != expected["bytes"]:
        raise ValueError("exact regular file required: "+str(path))
    if type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= maximum:
        raise ValueError("bounded exact file required")
    raw = path.read_bytes()
    if identity(raw) != expected:
        raise ValueError("file identity mismatch: "+str(path))
    return raw


def file_identity(path, maximum=MEMBER_BOUND):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("bounded regular artifact required: "+str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            digest.update(block)
            size += len(block)
    if path.stat().st_size != size:
        raise ValueError("artifact changed while hashing")
    return dict(bytes=size, sha256=digest.hexdigest())


def write(path, raw):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def document(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())


def safe_relative(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts or str(path) != name:
        raise ValueError("canonical relative path required")
    return path


def collect_results(results):
    public, private, errors = {}, {}, []
    if not results.exists():
        return public, private, [dict(path="results", reason="scientific output directory absent")]
    if results.is_symlink() or not results.is_dir():
        raise ValueError("owned result directory required")
    for path in sorted(results.iterdir()):
        if path.name == "private" and path.is_dir() and not path.is_symlink():
            for item in sorted(path.iterdir()):
                if item.name not in PRIVATE_NAMES or item.is_symlink() or not item.is_file():
                    errors.append(dict(path="private/"+item.name, reason="unlisted private path retained locally"))
                else:
                    private[item.name] = item
        elif path.name in PUBLIC_NAMES+OPTIONAL_PUBLIC_NAMES and path.is_file() and not path.is_symlink():
            public["results/"+path.name] = path
        else:
            errors.append(dict(path=path.name, reason="unlisted path retained locally; no public inclusion"))
    return public, private, errors


def archive(path, members):
    metadata = {name: file_identity(source) for name,source in sorted(members.items())}
    for name in metadata:
        safe_relative(name)
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as output:
        for name,source in sorted(members.items()):
            output.write(source,name)
    with zipfile.ZipFile(path) as check:
        if check.testzip() is not None or len(check.infolist()) != len(metadata):
            raise ValueError("archive CRC or member count")
        if set(check.namelist()) != set(metadata):
            raise ValueError("archive member whitelist")
        for name,expected in metadata.items():
            if identity(check.read(name)) != expected:
                raise ValueError("archive member bytes changed")
    return dict(file=path.name, **file_identity(path,maximum=256*1024*1024),
        members=metadata, crc_verified=True)


def delivery(path, artifacts):
    source = file_identity(path,maximum=256*1024*1024)
    names, digest, size = [], hashlib.sha256(), 0
    if source["bytes"] <= ARTIFACT_CAP:
        target = artifacts/path.name
        write(target,path.read_bytes())
        row = file_identity(target)
        if row != source:
            raise ValueError("delivery archive copy")
        names.append(dict(file=target.name,**row))
    else:
        with path.open("rb") as stream:
            index = 0
            while True:
                block = stream.read(PART_BYTES)
                if not block:
                    break
                target = artifacts/(path.name+".part%04d"%index)
                write(target,block)
                row = file_identity(target)
                if row != identity(block):
                    raise ValueError("delivery byte part")
                names.append(dict(file=target.name,**row))
                index += 1
    for row in names:
        raw = read_exact(artifacts/row["file"],dict(bytes=row["bytes"],sha256=row["sha256"]))
        digest.update(raw)
        size += len(raw)
    if dict(bytes=size,sha256=digest.hexdigest()) != source:
        raise ValueError("ordered delivery bytes do not reconstruct original ZIP")
    return dict(parts=names, split=len(names)>1,
        all_parts_within_cap=all(row["bytes"]<=ARTIFACT_CAP for row in names),
        reassembled_identity=source, reassembly_verified=True)


def make_archives(work,public,private,inputs,scientific_passed,transport_passed,host_phases,transport_started):
    archive_started=time.monotonic()
    originals,artifacts=work/"archive_originals",work/"artifacts"
    originals.mkdir(mode=0o700,exist_ok=False);artifacts.mkdir(mode=0o700,exist_ok=False)
    specs=[("public","persistent_context_public_results.zip",public,False)]
    for group,names in PRIVATE_GROUPS.items():
        specs.append((group,"persistent_context_private_"+group+".zip",
            {"private/"+name:private[name] for name in names if name in private},True))
    specs.append(("inputs","persistent_context_private_inputs.zip",
        {"inputs/"+name:path for name,path in inputs.items()},True))
    records,errors={},[]
    for group,filename,members,is_private in specs:
        try:
            path=originals/filename;row=archive(path,members)
            row.update(original_relative_path="archive_originals/"+filename,is_private=is_private,
                       delivery=delivery(path,artifacts))
            records[group]=row
        except BaseException as exc:
            errors.append(dict(group=group,type=type(exc).__name__,message=str(exc)[:1024]))
    successful_parts={p["file"] for r in records.values() for p in r["delivery"]["parts"]}
    parts=[dict(file=p.name,**file_identity(p)) for p in sorted(artifacts.iterdir())]
    orphan_parts=[dict(row,is_private=True,reassembly_verified=False) for row in parts if row["file"] not in successful_parts]
    if orphan_parts:errors.append(dict(group="delivery",message="partial unassociated byte parts retained privately"))
    originals_index=[dict(file=p.name,**file_identity(p,maximum=256*1024*1024)) for p in sorted(originals.iterdir())]
    complete=len(records)==len(specs) and not errors
    part_bytes=sum(p["bytes"] for p in parts)
    measured_phases=dict(host_phases,archive_and_delivery_before_manifest_seconds=time.monotonic()-archive_started)
    result=dict(schema="hepta.persistent-context-artifact-manifest.v1",passed=False,
        measured_host_phases=measured_phases,
        driver_seconds_before_final_manifest=time.monotonic()-transport_started,
        timing_excludes_final_manifest_serialization_and_driver_import_thin_entry=True,
        complete_external_job_wall_time_requires_runtime_receipt=True,
        scientific_stage_passed=scientific_passed,transport_invariants_passed=transport_passed,
        archive_collection_complete=complete,delivery_caps_satisfied=False,archives=records,archive_errors=errors,
        expected_archive_groups=len(specs),private_expected_tensor_count=48,private_actual_tensor_count=len(private),
        private_tensor_names_present=sorted(private),public_contains_private_tensor_data=False,
        original_archive_file_identities=originals_index,partial_delivery_parts=orphan_parts,
        total_original_archive_bytes=sum(r["bytes"] for r in originals_index),
        archive_delivery_bytes=part_bytes,manifest_bytes=0,total_delivery_bytes_including_manifest=0,
        delivery_file_count_including_manifest=len(parts)+1,max_delivery_files=MAX_DELIVERY_FILES,
        single_delivery_cap_bytes=ARTIFACT_CAP,total_delivery_cap_bytes=TOTAL_ARTIFACT_CAP,
        route_contract="ROG local bounded delivery; not a claim of any cloud provider compatibility",
        cloud_requires_same_job_original_count_file_total_caps_including_reserved_outputs=True,
        no_multiple_jobs_or_profile_limit_bypass=True,whole_tree_quiescence_checked_before_collection=True,
        scientific_retry_performed=False,all_original_files_and_ZIPs_retained=True,
        split_only_reconstructs_identical_bytes=True,partial_or_weak_results_retained=True)
    for unused in range(16):
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        size=len(raw)
        cap=(complete and size<=ARTIFACT_CAP and part_bytes+size<=TOTAL_ARTIFACT_CAP
             and len(parts)+1<=MAX_DELIVERY_FILES and all(p["bytes"]<=ARTIFACT_CAP for p in parts))
        revised=dict(result,manifest_bytes=size,total_delivery_bytes_including_manifest=part_bytes+size,
                     delivery_caps_satisfied=cap,passed=scientific_passed and transport_passed and cap)
        if revised==result:break
        result=revised
    else:raise ValueError("manifest size accounting did not reach fixed point")
    write(artifacts/"persistent_context_artifact_manifest.json",raw)
    if (artifacts/"persistent_context_artifact_manifest.json").stat().st_size!=result["manifest_bytes"]:
        raise ValueError("inclusive manifest byte accounting")
    actual=list(artifacts.iterdir())
    if len(actual)!=result["delivery_file_count_including_manifest"] or sum(p.stat().st_size for p in actual)!=result["total_delivery_bytes_including_manifest"]:
        raise ValueError("inclusive delivery directory accounting")
    return result

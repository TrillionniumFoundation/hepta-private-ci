"""Exact output inventory, lossless byte packaging, and public/private separation."""
import hashlib
import json
import os
from pathlib import Path
import zipfile

ARTIFACT_CAP = 4 * 1024 * 1024
TOTAL_ARTIFACT_CAP = 96 * 1024 * 1024
PART_BYTES = 2 * 1024 * 1024
MEMBER_BOUND = 64 * 1024 * 1024
PUBLIC_NAMES = (
    "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
    "ACTUAL_DEPENDENCIES_BEFORE.json", "ACTUAL_DEPENDENCIES_AFTER.json",
    "ENVIRONMENT.json", "INPUT_BEFORE.json", "INPUT_AFTER.json",
    "FORWARD_METER.json", "IMPLICIT_TRACE.json", "QUALIFICATION.json",
    "ENTRY_RECEIPT.json", "PARTIAL.jsonl",
) + tuple(name for kind in ("image", "speech") for name in (
    kind+".QUALIFICATION.json", kind+".LEGACY_CONTROLS.json",
    kind+".initial_only.BASE_GRADIENTS.json", kind+".initial_only.QUALIFICATION.json",
    kind+".initial_and_stream.BASE_GRADIENTS.json", kind+".initial_and_stream.QUALIFICATION.json"))
OPTIONAL_PUBLIC_NAMES = ("FAILURE.json",)
PRIVATE_GROUPS = {
    "originals": [kind+"."+name+".pt" for kind in ("image","speech")
        for name in ("ORIGINAL_MODEL","legacy.ORIGINAL_HEAD","learned.ORIGINAL_HEAD","DIRECTIONS","TRAIN_BATCH")],
    "legacy": [kind+"."+name+".pt" for kind in ("image","speech")
        for name in ("original","legacy_stream","legacy_only_base","legacy_only_changed","legacy_only.INPUT_LOCAL_GRADIENT")],
    "final_models": [kind+"."+name+".pt" for kind in ("image","speech")
        for name in ("RESTORED_MODEL","legacy.FINAL_HEAD","learned.FINAL_HEAD")],
}
for mode in ("initial_only", "initial_and_stream"):
    PRIVATE_GROUPS[mode+"_ad"] = [kind+"."+mode+"."+name+".pt"
        for kind in ("image","speech") for name in ("AD.head","AD.model","AD.paths")]
    PRIVATE_GROUPS[mode+"_chain"] = [kind+"."+mode+"."+name+".pt"
        for kind in ("image","speech") for name in ("CHAIN.head","CHAIN.model")]
    PRIVATE_GROUPS[mode+"_local"] = [kind+"."+mode+"."+name+".pt"
        for kind in ("image","speech") for name in ("LOCAL.head","LOCAL.paths")]
    PRIVATE_GROUPS[mode+"_restored"] = [kind+"."+mode+"."+name+".pt"
        for kind in ("image","speech") for name in ("RESTORED_HEAD","restored")]
    PRIVATE_GROUPS[mode+"_base_and_interventions"] = [
        "image."+mode+".base.pt", "image."+mode+".row_reverse.pt",
        "speech."+mode+".base.pt", "speech."+mode+".valid_sign_flip.pt","speech."+mode+".padding_only.pt"]
    for group in (0,1):
        PRIVATE_GROUPS[mode+"_fd_"+str(group)] = [
            kind+"."+mode+".fd_%d_%d_%s.pt" % (group,step,side)
            for kind in ("image","speech") for step in (0,1) for side in ("plus","minus")]
PRIVATE_NAMES = tuple(name for names in PRIVATE_GROUPS.values() for name in names)
if len(PRIVATE_NAMES) != 104 or len(set(PRIVATE_NAMES)) != 104 or len(PUBLIC_NAMES) != 24:
    raise ValueError("fixed source-derived output inventory")


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_exact(path, expected, maximum=4*1024*1024):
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


def make_archives(work,public,private,inputs,scientific_passed,transport_passed):
    originals,artifacts = work/"archive_originals",work/"artifacts"
    originals.mkdir(mode=0o700,exist_ok=False)
    artifacts.mkdir(mode=0o700,exist_ok=False)
    specs = [("public", "initial_gradient_public_results.zip", public, False)]
    for group,names in PRIVATE_GROUPS.items():
        specs.append((group,"initial_gradient_private_"+group+".zip",
            {"private/"+name:private[name] for name in names if name in private},True))
    specs.append(("inputs","initial_gradient_private_inputs.zip",
        {"inputs/"+name:path for name,path in inputs.items()},True))
    records,errors = {},[]
    for group,filename,members,is_private in specs:
        try:
            path=originals/filename
            row=archive(path,members)
            row.update(original_relative_path="archive_originals/"+filename,is_private=is_private,
                delivery=delivery(path,artifacts))
            records[group]=row
        except BaseException as exc:
            errors.append(dict(group=group,type=type(exc).__name__,message=str(exc)[:1024]))
    complete=len(records)==len(specs) and not errors
    total=sum(row["bytes"] for row in records.values())
    delivery_rows=[part for row in records.values() for part in row["delivery"]["parts"]]
    caps=complete and total<=TOTAL_ARTIFACT_CAP and all(p["bytes"]<=ARTIFACT_CAP for p in delivery_rows)
    result=dict(schema="hepta.initial-content-artifact-manifest.v1",
        passed=scientific_passed and transport_passed and complete and caps,
        scientific_stage_passed=scientific_passed,transport_invariants_passed=transport_passed,
        archive_collection_complete=complete,delivery_caps_satisfied=caps,
        archives=records,archive_errors=errors,expected_archive_groups=len(specs),
        private_expected_tensor_count=104,private_actual_tensor_count=len(private),
        private_tensor_names_present=sorted(private),public_contains_private_tensor_data=False,
        total_original_archive_bytes=total,total_delivery_bytes=sum(p["bytes"] for p in delivery_rows),
        delivery_file_count=len(delivery_rows)+1,single_delivery_cap_bytes=ARTIFACT_CAP,
        declared_total_delivery_cap_bytes=TOTAL_ARTIFACT_CAP,
        selected_route="ROG after separately recorded incompatible official Torch observation",
        no_multiple_cloud_jobs_or_profile_limit_bypass=True,
        whole_tree_quiescence_checked_before_this_function=True,scientific_retry_performed=False,
        original_files_and_original_ZIPs_retained=True,
        splitting_is_lossless_bytes_only_not_new_scientific_execution=True,
        partial_or_weak_results_are_retained_without_fabrication=True)
    document(artifacts/"initial_gradient_artifact_manifest.json",result)
    return result

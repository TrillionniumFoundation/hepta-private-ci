"""Preserve original failures/logs privately; publish only explicit safe views."""
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile
from runner_common import regular,identity,document,relative

TOTAL_CAP = 234881024
SINGLE_CAP = 32*1024**2
PUBLIC_CAP = 32*1024**2
WRAPPER_SOURCE = {"stage.py","run_once.py","runner_common.py","collect_evidence.py",
                  "review_result.py","supervisor.py"}
GENERATED = {"PRIVATE_EVIDENCE.zip","PRIVATE_EVIDENCE_MANIFEST.json",
             "PUBLIC_EVIDENCE.zip","PUBLIC_EVIDENCE_MANIFEST.json","COLLECTION_RECEIPT.json",
             "COLLECTION_FAILURE.private.json"}


def redacted(text, plan):
    replacements = [(plan["root"],"<RUN_ROOT>"),(plan["input_root"],"<INPUT_ROOT>"),
        (str(Path(plan["python"]).parent.parent),"<PYTHON_ENV>"),
        (str(Path(plan["source_archive"]["path"]).parent),"<ORIGINAL_SOURCE_DIRECTORY>")]
    count = 0
    for old,new in sorted(replacements,key=lambda p:-len(p[0])):
        count += text.count(old)
        text = text.replace(old,new)
    text,n = re.subn(r"/(?:home|Users|tmp|workspace|mnt|content)/[^\s\"'<>]*","<PRIVATE_PATH>",text)
    return text,count+n


def zip_info(name, compression):
    relative(name)
    info = zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
    info.create_system = 3
    info.external_attr = 0o600 << 16
    info.compress_type = compression
    return info


def archive_pin(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1048576),b""):
            h.update(block)
    return dict(bytes=path.stat().st_size,sha256=h.hexdigest())


def persist_archive(path):
    with path.open("rb") as stream:
        os.fsync(stream.fileno())


def collect(root, plan, *, scientific_quiescent):
    if scientific_quiescent is not True:
        raise ValueError("no artifact/log reads before explicit scientific quiescence")
    originals = {}
    total = 0
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if rel.parts[0] == "payload" or str(rel) in WRAPPER_SOURCE | GENERATED:
            continue
        if path.is_symlink():
            raise ValueError("artifact symlink retained but not followed: "+str(rel))
        if not path.is_file():
            continue
        if len(originals) >= 128 or path.stat().st_size > SINGLE_CAP:
            raise ValueError("artifact count/size bound; originals retained in place")
        body = regular(path,cap=SINGLE_CAP,empty=True)
        originals[str(rel)] = identity(body)
        total += len(body)
        if total > TOTAL_CAP:
            raise ValueError("total artifact cap; originals retained in place")
    private_path = root/"PRIVATE_EVIDENCE.zip"
    with zipfile.ZipFile(private_path,mode="x",compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
        for name,pin in originals.items():
            archive.writestr(zip_info(name,zipfile.ZIP_STORED),regular(root/name,pin,cap=SINGLE_CAP,empty=True))
    persist_archive(private_path)
    if private_path.stat().st_size > TOTAL_CAP+1048576:
        raise ValueError("private archive cap; original and partial archive retained")
    with zipfile.ZipFile(private_path) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(originals):
            raise ValueError("private archive CRC/members")
        for name,pin in originals.items():
            if identity(archive.read(name)) != pin:
                raise ValueError("private archive original member identity")
    private_pin = archive_pin(private_path)
    private_manifest = dict(schema="hepta.analytic-readout-private-evidence.v1",
        archive=private_pin,members=originals,original_bytes=total,
        raw_scientific_logs_and_failures_retained=True,
        original_inputs_and_source_payload_excluded=True,
        may_contain_candidate_tensors_and_private_paths=True,
        scientific_quiescent_before_collection=True)
    document(root/"PRIVATE_EVIDENCE_MANIFEST.json",private_manifest)
    public_entries,representations,excluded = {},{},{}
    for name,pin in originals.items():
        rel = Path(name)
        if ("private" in rel.parts or name in {"PLAN.private.json","PRIVATE_INPUT_MANIFEST.json"}
                or rel.suffix.lower() not in {".json",".jsonl",".txt"}):
            excluded[name] = dict(identity=pin,reason="private media/model/environment or non-text original; retained privately")
            continue
        body = regular(root/name,pin,cap=SINGLE_CAP,empty=True)
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            excluded[name] = dict(identity=pin,reason="non-UTF8 original; retained privately")
            continue
        safe,count = redacted(text,plan)
        private_label = ".private." in name
        if count or private_label:
            published = "projections/"+name+".projection.json"
            projected = dict(schema="hepta.explicit-redacted-evidence-projection.v1",
                original_path=name,original_identity=pin,original_bytes_modified=False,
                published_bytes_are_original=False,redactions=count,
                reason="private path or explicitly private failure metadata",
                redacted_utf8=safe)
            data = (json.dumps(projected,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
            representation = "explicit_redacted_projection"
        else:
            published,data,representation = name,body,"original_bytes"
        public_entries[published] = data
        representations[published] = dict(original_path=name,original_identity=pin,
            published_identity=identity(data),representation=representation)
    if sum(len(x) for x in public_entries.values()) > PUBLIC_CAP:
        raise ValueError("public evidence bound; all originals still retained privately")
    public_path = root/"PUBLIC_EVIDENCE.zip"
    with zipfile.ZipFile(public_path,mode="x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as archive:
        for name,body in sorted(public_entries.items()):
            archive.writestr(zip_info(name,zipfile.ZIP_DEFLATED),body)
    persist_archive(public_path)
    if public_path.stat().st_size > PUBLIC_CAP:
        raise ValueError("closed public archive cap")
    with zipfile.ZipFile(public_path) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(public_entries):
            raise ValueError("public archive CRC/members")
        for name,body in public_entries.items():
            if archive.read(name) != body:
                raise ValueError("public member readback")
    public_pin = archive_pin(public_path)
    public_manifest = dict(schema="hepta.analytic-readout-public-evidence.v1",archive=public_pin,
        members=representations,excluded_private_originals=excluded,
        complete_private_archive=private_pin,all_originals=originals,
        private_models_or_raw_media_published=False,
        raw_failure_and_log_originals_preserved=True,
        projections_are_not_claimed_to_be_original_bytes=True)
    document(root/"PUBLIC_EVIDENCE_MANIFEST.json",public_manifest)
    result = dict(schema="hepta.analytic-readout-collection.v1",passed=True,
        original_count=len(originals),original_bytes=total,private_archive=private_pin,
        public_archive=public_pin,public_members=len(public_entries),
        raw_public_members=sum(x["representation"] == "original_bytes" for x in representations.values()),
        projected_public_members=sum(x["representation"] != "original_bytes" for x in representations.values()),
        private_originals_not_published=len(excluded),scientific_retry_performed=False)
    document(root/"COLLECTION_RECEIPT.json",result)
    return result

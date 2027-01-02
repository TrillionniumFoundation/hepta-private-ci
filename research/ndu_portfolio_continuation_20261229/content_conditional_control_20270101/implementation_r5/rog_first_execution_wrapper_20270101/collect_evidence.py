"""Quiescent private originals and a separate, explicitly projected public archive."""
import hashlib
import os
from pathlib import Path
import re
import zipfile
from common import read,identity,write,relative
from public_projection import project_document

SINGLE_CAP,TOTAL_CAP,PUBLIC_CAP = 64*1024**2,256*1024**2,32*1024**2
EXCLUDED_ROOTS = {"source","private_inputs"}
WRAPPERS = {"common.py","stage.py","run_once.py","public_projection.py","collect_evidence.py",
            "review_result.py","supervisor.py","SOURCE.tar.gz"}
GENERATED = {"PRIVATE_EVIDENCE.zip","PRIVATE_EVIDENCE_MANIFEST.json","PUBLIC_EVIDENCE.zip",
             "PUBLIC_EVIDENCE_MANIFEST.json","COLLECTION_RECEIPT.json","COLLECTION_FAILURE.private.json"}
ROOT_JSON = {"STAGE_RECEIPT.json","STAGE_ORIGINAL_INPUTS.json","STAGE_INPUT_COPIES.json",
    "STAGE_SOURCES.json","WRAPPER_FREEZE.json","RUN_STARTED.json","BEFORE_IDENTITIES.json",
    "AFTER_IDENTITIES.json","SCIENTIFIC_SUPERVISION.json","RUN_RECEIPT.json","RESULT_REVIEW.json"}
CASE_JSON = {"RESULT.json","PAID_VALUE.json","PAID_WORK_RECEIPT.json","BOUNDARY_REJECTIONS.json",
             "CRASH_BOUNDARY.json","RESTORE_GATE.json","ENTRY_RECEIPT_resume.json"}


def eligible(name):
    if name in ROOT_JSON:
        return True
    path = Path(name)
    if not path.parts or path.parts[0]!="results":
        return False
    parts = path.parts[1:]
    if len(parts)==1:
        return parts[0] in {"QUALIFICATION.json","ENTRY_RECEIPT_full.json",
            "INPUT_BEFORE_full.json","INPUT_AFTER_full.json","SOURCE_BEFORE_full.json","SOURCE_AFTER_full.json"}
    if len(parts)==2 and parts[0]=="private":
        return parts[1] in {"crash.receipt.json","resume.receipt.json"}
    if parts[0] not in {"normal_0","normal_1","recovery"}:
        return False
    if len(parts)==2:
        return parts[1] in CASE_JSON or bool(re.fullmatch(
            r"(?:SOURCE_(?:BEFORE|AFTER)_(?:crash|resume)|INPUT_BEFORE_crash)\.json",parts[1]))
    if len(parts)==3 and parts[1]=="prediction":
        return parts[2]=="DOMINANCE_EVALUATION.json"
    if len(parts)==3 and parts[1] in {"admission","crash_admission","resume_admission"}:
        return bool(re.fullmatch(r"[0-9]{3}\.json",parts[2]))
    return False


def zip_member(name,compression):
    relative(name)
    info = zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
    info.create_system=3; info.external_attr=0o600<<16; info.compress_type=compression
    return info


def archive_identity(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        os.fsync(stream.fileno())
        for chunk in iter(lambda:stream.read(1048576),b""):
            h.update(chunk)
    return dict(bytes=path.stat().st_size,sha256=h.hexdigest())


def collect(root,plan,*,scientific_quiescent):
    if scientific_quiescent is not True:
        raise ValueError("explicit ECHILD or never-started science required before evidence reads")
    originals,total = {},0
    for path in sorted(root.rglob("*")):
        rel = str(path.relative_to(root))
        if Path(rel).parts[0] in EXCLUDED_ROOTS or rel in WRAPPERS|GENERATED:
            continue
        if path.is_symlink():
            raise ValueError("artifact link retained but not followed")
        if not path.is_file():
            continue
        if len(originals)>=384:
            raise ValueError("artifact count cap; originals retained in place")
        body = read(path,maximum=SINGLE_CAP,empty=True)
        originals[rel] = identity(body)
        total += len(body)
        if total>TOTAL_CAP:
            raise ValueError("private original-byte cap; no originals deleted")
    private = root/"PRIVATE_EVIDENCE.zip"
    with zipfile.ZipFile(private,"x",compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
        for name,pin in originals.items():
            archive.writestr(zip_member(name,zipfile.ZIP_STORED),
                read(root/name,pin,maximum=SINGLE_CAP,empty=True))
    if private.stat().st_size>TOTAL_CAP+4*1024**2:
        raise ValueError("closed private archive bound; original and partial archive retained")
    with zipfile.ZipFile(private) as archive:
        if archive.testzip() is not None or set(archive.namelist())!=set(originals):
            raise ValueError("private archive CRC/members")
        for name,pin in originals.items():
            if identity(archive.read(name))!=pin:
                raise ValueError("private member original bytes differ")
    private_pin = archive_identity(private)
    write(root/"PRIVATE_EVIDENCE_MANIFEST.json",dict(schema="hepta.r5.private-evidence.v1",
        archive=private_pin,members=originals,original_bytes=total,scientific_quiescent=True,
        complete_owner_databases_values_receipts_and_logs_retained=True,
        source_and_input_copies_remain_in_place_with_pins=True,
        raw_originals_modified=False,private_witness_rows_may_be_present=True))
    published,representations,withheld = {},{},{}
    for name,pin in originals.items():
        if not eligible(name):
            withheld[name] = dict(original_identity=pin,reason="not in closed public JSON namespace",
                                  original_retained_privately=True)
            continue
        try:
            raw = read(root/name,pin,maximum=4*1024**2)
            body,record = project_document(raw,plan)
        except (ValueError,TypeError,KeyError,UnicodeError,RecursionError) as error:
            # Unknown or unparseable evidence is never published as raw fallback.
            withheld[name] = dict(original_identity=pin,reason="safe JSON projection unavailable",
                error_type=type(error).__name__,original_retained_privately=True)
            continue
        target = name if record["representation"]=="original_bytes" else "projections/"+name
        published[target]=body
        representations[target]=dict(record,original_path=name,published_identity=identity(body),
            private_receipt_original_unchanged=True)
    if sum(len(body) for body in published.values())>PUBLIC_CAP:
        raise ValueError("public size cap; private complete originals retained")
    public = root/"PUBLIC_EVIDENCE.zip"
    with zipfile.ZipFile(public,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as archive:
        for name,body in sorted(published.items()):
            archive.writestr(zip_member(name,zipfile.ZIP_DEFLATED),body)
    if public.stat().st_size>PUBLIC_CAP:
        raise ValueError("closed public archive cap")
    with zipfile.ZipFile(public) as archive:
        if archive.testzip() is not None or set(archive.namelist())!=set(published):
            raise ValueError("public archive CRC/members")
        for name,body in published.items():
            if archive.read(name)!=body:
                raise ValueError("public member readback")
    public_pin = archive_identity(public)
    write(root/"PUBLIC_EVIDENCE_MANIFEST.json",dict(schema="hepta.r5.public-evidence.v1",
        archive=public_pin,members=representations,withheld=withheld,private_archive=private_pin,
        all_originals=originals,raw_media_weights_owner_databases_or_bank_rows_published=False,
        nested_JSON_strings_structurally_projected=True,
        raw_logs_and_failures_retained_privately=True,raw_logs_not_published=True,
        projections_not_valid_for_execution_or_restore=True,
        actual_publication_requires_root_readback=True))
    receipt = dict(schema="hepta.r5.evidence-collection.v1",passed=True,
        private_archive=private_pin,public_archive=public_pin,original_count=len(originals),
        original_bytes=total,public_members=len(published),
        projected_members=sum(x["representation"]!="original_bytes" for x in representations.values()),
        withheld_members=len(withheld),scientific_retry_performed=False)
    write(root/"COLLECTION_RECEIPT.json",receipt)
    return receipt

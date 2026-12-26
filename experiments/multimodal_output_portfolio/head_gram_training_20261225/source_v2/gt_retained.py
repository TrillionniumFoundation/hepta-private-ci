"""Validate complete original ZIPs; restore bytes, never derive or replay them."""
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import zipfile
from checked_io import write_bytes, write_json
import gt_pins as p


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def safe_name(name):
    x=PurePosixPath(name)
    return (type(name) is str and name!="" and not x.is_absolute()
            and ".." not in x.parts and "." not in x.parts and str(x)==name)


def load_archive(path, expected, members, max_member, max_expanded):
    raw=Path(path).read_bytes()
    if identity(raw)!=expected:
        raise ValueError("Exact retained archive bytes are required")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        if len(names)!=members or len(names)!=len(set(names)):
            raise ValueError("Exact original membership/count")
        for info in z.infolist():
            mode=(info.external_attr>>16)&0o170000
            if (not safe_name(info.filename) or info.is_dir()
                    or mode not in (0,stat.S_IFREG) or info.file_size>max_member):
                raise ValueError("Original unsafe path/type/size")
        if sum(x.file_size for x in z.infolist())>max_expanded or z.testzip() is not None:
            raise ValueError("Original expansion/CRC")
        content={name:z.read(name) for name in names}
    return content


def check_manifest(content,prefix,name,sha=None,exact=False):
    raw=content[prefix+name]
    if sha is not None and identity(raw)["sha256"]!=sha:
        raise ValueError("Retained manifest identity: "+prefix+name)
    manifest_name=name
    files=json.loads(raw)["files"]
    if type(files) is not dict or any(not safe_name(n) for n in files):
        raise ValueError("Retained manifest member paths")
    for name,wanted in files.items():
        if identity(content[prefix+name])!=wanted:
            raise ValueError("Retained member identity: "+prefix+name)
    if exact:
        actual={n for n in content if n.startswith(prefix)}
        if actual!={prefix+n for n in files}|{prefix+manifest_name}:
            raise ValueError("Exact nested retained set")
    return files


def capture(head_path,gram_path,target,source_root,runtime):
    target=Path(target);target.mkdir(parents=True,exist_ok=False)
    old=load_archive(head_path,p.HEAD_ARCHIVE,1457,4<<20,96<<20)
    check_manifest(old,"","FILE_MANIFEST.json",p.HEAD_OUTER,exact=True)
    check_manifest(old,"science/","FILE_MANIFEST.json",p.HEAD_SCIENCE_FILES,exact=True)
    hs=check_manifest(old,"source/","SOURCE_MANIFEST.json",p.HEAD_SOURCE,exact=True)
    qf=check_manifest(old,"qualified_input/","FILE_MANIFEST.json",p.HEAD_QUALIFIED,exact=True)
    check_manifest(old,"executor/","EXECUTOR_MANIFEST.json",p.HEAD_EXECUTOR,exact=True)
    for n in [*hs,"SOURCE_MANIFEST.json"]:
        if old["source/"+n]!=(source_root/"head_source"/n).read_bytes():
            raise ValueError("The loaded original physical source differs")
    process=json.loads(old["science/PROCESS.json"])
    failed=json.loads(old["science/FAILURE.json"])
    outer=json.loads(old["EXECUTION.json"])
    if (process["status"]!="FAILED" or outer["science_passed"] is not False
            or outer["child_returncode"]!=1 or failed["type"]!="TypeError"
            or failed["message"]!="observation_store.Store.event() got multiple values for keyword argument 'scope'"):
        raise ValueError("The original completed numerics plus logger failure must remain unchanged")
    qualification=json.loads(old["qualified_input/data/RESULT.json"])
    admission=json.loads(old["qualified_input/ADMISSION.json"])
    qp=json.loads(old["qualified_input/PROCESS.json"])
    if (qualification.get("passed") is not True or qualification.get("role")!="qualify"
            or qualification.get("source_commit")!=p.HEAD_COMMIT
            or qualification.get("source_manifest")!=p.HEAD_SOURCE
            or qualification.get("anchor")!=p.ANCHOR
            or qualification.get("anchor_seal")!=p.ANCHOR_SEAL
            or qualification.get("hard_reference_ce")!=p.HARD_REFERENCE
            or qp.get("status")!="PASSED" or admission["environment"]!=runtime):
        raise ValueError("The original successful head qualification or environment differs")
    if qf.get("data/ANCHOR.npz")!=p.ANCHOR:
        raise ValueError("The original complete 847-word snapshot differs")
    raw=old["science/data/journal.jsonl"]
    if identity(raw)!=p.HEAD_JOURNAL:
        raise ValueError("Complete original training journal differs")
    rows=[json.loads(x) for x in raw.splitlines()]
    if len(rows)!=1915 or any(r["sequence"]!=i for i,r in enumerate(rows)):
        raise ValueError("Original contiguous journal")
    menus=[r for r in rows if r["phase"]=="complete_menu_before_selection"]
    if len(menus)!=1 or any(r["phase"]=="selection_sealed" for r in rows):
        raise ValueError("Exactly the retained unsealed five-candidate menu is required")
    saved=menus[0]
    if saved["hard_reference_ce"]!=p.HARD_REFERENCE or len(saved["candidates"])!=5:
        raise ValueError("Retained five-candidate baseline binding")
    for i,r in enumerate(saved["candidates"]):
        if (r["index"]!=i or r["name"]!=p.OLD_MENU[i]
                or any(type(r[k]) is not float or not math.isfinite(r[k]) for k in ("ndu","external_ce"))
                or r["feasible"]!=(r["external_ce"]>=p.HARD_REFERENCE)
                or r["path_units"]!=(37 if i in (1,2) else 19)):
            raise ValueError("Retained menu fields/eligibility")
    qroot=target/"qualified_input";qroot.mkdir()
    for name in [*qf,"FILE_MANIFEST.json"]:
        out=qroot/name;out.parent.mkdir(parents=True,exist_ok=True)
        write_bytes(out,old["qualified_input/"+name])
    for name in ("science/data/journal.jsonl","science/FAILURE.json","science/PROCESS.json","EXECUTION.json"):
        out=target/("legacy_"+name.replace("/","_"))
        write_bytes(out,old[name])
    write_json(target/"OLD_FIVE_MENU.json",saved)
    gram=load_archive(gram_path,p.GRAM_ARCHIVE,107,64<<20,128<<20)
    check_manifest(gram,"","FILE_MANIFEST.json",exact=True)
    gs=check_manifest(gram,"source_snapshot/","SOURCE_MANIFEST.json",p.GRAM_SOURCE,exact=True)
    check_manifest(gram,"executor_snapshot/","EXECUTOR_MANIFEST.json",p.GRAM_EXECUTOR,exact=True)
    check_manifest(gram,"science/","FILE_MANIFEST.json",p.GRAM_SCIENCE_FILES,exact=True)
    for n in [*gs,"SOURCE_MANIFEST.json"]:
        if gram["source_snapshot/"+n]!=(source_root/"gram_source"/n).read_bytes():
            raise ValueError("Loaded exact Gram engine differs from the qualified engine")
    result=json.loads(gram["science/data/RESULT.json"])
    process=json.loads(gram["science/PROCESS.json"])
    if (result.get("passed") is not True or result.get("published_commit")!=p.GRAM_COMMIT
            or result.get("source_manifest")!=p.GRAM_SOURCE or result.get("fixed_cases")!=49
            or result.get("successful_column_solves")!=103
            or result.get("independent_reference_counts",{}).get("face_attempts")!=213
            or result.get("new_head_training_updates")!=0 or process.get("status")!="PASSED"
            or process.get("finalization_errors")!=[]):
        raise ValueError("The exact successful old Gram gate differs")
    write_json(target/"OLD_GRAM_GATE.json",result)
    write_json(target/"INPUT_ADMISSION.json",{"head_archive":p.HEAD_ARCHIVE,"gram_archive":p.GRAM_ARCHIVE,
        "head_qualification_manifest":p.HEAD_QUALIFIED,"anchor":p.ANCHOR,"gram_source":p.GRAM_SOURCE,
        "original_head_training_exit":1,"old_qualification_replays":0,"anchor_derivations":0,
        "old_gram_head_fixture_rows":4,"new_two_row_assembly_still_required":True,
        "complete_original_zip_crc_and_member_hashes_checked":True})
    return {"qualification":qualification,"qualified_root":qroot,"old_menu":saved["candidates"]}

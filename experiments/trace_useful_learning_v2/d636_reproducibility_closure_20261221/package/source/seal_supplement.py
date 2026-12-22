"""Seal the independent d636 reproducibility supplement; no scientific imports."""
import hashlib
import json
import os
from pathlib import Path
import stat
import tarfile
import time

ROOT = Path("/private/tmp/hepta-d636-reproducibility-closure-d01ae8c518bc-v1")
OLD = Path("/private/tmp/hepta-d636-nonhcsn-research-audit-d01ae8c518bc-v1")
ALTER = OLD / "source/research/wsp_alter_replication_20261221_0b80"
PACK = ROOT / "d636-reproducibility-closure-v1"
ARCHIVE = ROOT / "D636_REPRODUCIBILITY_CLOSURE_20261221.tar.gz"


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    need(not path.is_symlink(), "no input symlink")
    with path.open("rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= 32 << 20,
             "bounded regular single-link input")
        raw = f.read((32 << 20) + 1)
        b = os.fstat(f.fileno())
    fields = lambda s: (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(fields(a) == fields(b) and len(raw) == a.st_size, "source unchanged")
    return raw


def save(path, raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())


def main():
    started = time.monotonic()
    os.umask(0o077)
    PACK.mkdir(mode=0o700)
    copied = []
    def copy(source, relative, expected=None, git_blob=None):
        raw = read(source)
        pp = pin(raw)
        if expected is not None:
            need(pp == expected, "fixed copy identity: " + str(source))
        if git_blob is not None:
            actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            need(actual == git_blob, "fixed Git blob copy identity")
        dest = PACK / relative
        save(dest,raw)
        need(pin(read(dest)) == pp, "copied file readback")
        copied.append({"path":relative,"original_path":str(source),**pp})
    original_archive = OLD / "D636_NON_HCSN_SOURCE_AUDIT_20261221.tar.gz"
    original_pin = pin(read(original_archive))
    need(original_pin == {"bytes":1302196,"sha256":"e2f871138258c5c52248f15ea97897ed16e34ab06825ccf9d38c8e30dcc3b8d2"},
         "prior 277-member audit untouched")
    copy(ROOT/"REPRODUCIBILITY_CLOSURE_20261221_ZH.md","README.md",
         {"bytes":13568,"sha256":"178f43ecf99ca327611e5b59d2e5ddb44cefdf86d888d2a9390a0a21c40b85a5"})
    copy(ROOT/"PROTOCOL.json","PROTOCOL.json")
    for directory in ("input","source","evidence","alter-verification","fixed-c-verification","fixed-c-input-closure"):
        base=ROOT/directory
        for f in sorted(base.rglob("*")):
            need(not f.is_symlink(),"source subtree has no symlinks")
            if f.is_file():
                copy(f,f.relative_to(ROOT).as_posix())
            else:
                need(f.is_dir(),"source subtree type")
    copy(ROOT/"fixed-c-logical/MATERIALIZATION_RECEIPT.json","evidence/MATERIALIZATION_RECEIPT.json")
    copy(Path(__file__),"source/seal_supplement.py")
    fixed_originals = [
        ("bootstrap_records_once.py","alter-bootstrap-inputs/bootstrap_records_once.py",7036,
         "fcbc6efd0c2a7de3b46f6333180473fac4f42db094ed44e78e70395c3b2a2f30",None),
        ("BOOTSTRAP_PROTOCOL_FROZEN.json","alter-bootstrap-inputs/BOOTSTRAP_PROTOCOL_FROZEN.json",3887,
         "be1635094b88d412f6c4b2158333212f7b1527855a80c48cd99679aa89c7429f",None),
        ("upstream/wsp_eval/stats.py","alter-bootstrap-inputs/upstream/wsp_eval/stats.py",73549,
         "ce58beb20ac623e7665ca40d1430e9d795a533b270991e9c3b7a46bfec26323f",None),
        ("upstream/LICENSE","alter-bootstrap-inputs/upstream/LICENSE",1074,
         "2cbbf074185c6f9c9faba89a0a7e90dc0b98b4b5de71a9a43e306567a6589790",None),
        ("upstream/pyproject.toml","alter-bootstrap-inputs/upstream/pyproject.toml",1091,
         "c94845a07f6dc1a810663674e87d48a40540f73aea6e13ee479dec5ea5cbd200",None),
        ("SOURCE_PINS_COMPLETE.json","alter-bootstrap-inputs/SOURCE_PINS_COMPLETE.json",5335,None,
         "10c05717375208fbf0fffe721778b72fba4fba79"),
        ("record_audit_result/RESULT.json","alter-bootstrap-inputs/record_audit_result/RESULT.json",95878,
         "d5840730b91395ce5dcb8f35a0172a2f7fece967832d01ac1ad32caf15d67b5d",None),
        ("paired_bootstrap_once/RESULT.json","evidence/ALTER_ORIGINAL_BOOTSTRAP_RESULT.json",42074,
         "fe6b6aa44f067003cdba0e7ea5718bc658adb93216f908b0daecab8998dee0d3",None),
        ("audit_released_records_once.py","source/alter_original_audit_released_records_once.py",15074,
         "89b8231f1f9d006dce0e26181371eb0d6f9c42a97fdcac1d64bb80b5cc716330",None),
    ]
    for source, relative, size, digest, git_blob in fixed_originals:
        raw=read(ALTER/source)
        need(len(raw)==size,"original source length")
        copy(ALTER/source,relative,{"bytes":size,"sha256":digest} if digest else None,git_blob)
    copy(ROOT/"input/COMPACT_RECORDS.jsonl.gz","alter-bootstrap-inputs/record_audit_result/COMPACT_RECORDS.jsonl.gz",
         {"bytes":1047897,"sha256":"86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487"})
    alter=json.loads(read(ROOT/"alter-verification/RESULT.json"))
    fixed=json.loads(read(ROOT/"fixed-c-verification/RESULT.json"))
    closure=json.loads(read(ROOT/"fixed-c-input-closure/RESULT.json"))
    need(alter["completed"] and fixed["completed"] and closure["completed"],"all validation results complete")
    scope={
        "schema":"hepta.d636.reproducibility-closure-summary.v1",
        "upstream_commit":"d636347fce6be76881ec890a65a1e9b12fea583e",
        "previous_audit_immutable_archive":original_pin,
        "previous_audit_publication":{"commit_prefix":"420df06","source":"root message"},
        "alter":{"records":alter["record_count"],"paired_episode_units":600,"arms":25,
                 "source_files":alter["public_input_count"],"source_bytes":alter["public_input_bytes"],
                 "compact":alter["compact"],"exact_saved_projection":alter["saved_row_projection_equal"],
                 "source_reconstruction_run":False,"recompression_run":False},
        "fixed_c":{"logical_files":861,"unique_objects":656,"logical_bytes":29464452,
                   "actual_materialized_files":861,"case_count_each_phase":closure["case_count_per_phase"],
                   "batch_count":closure["batch_count"],"groups":closure["groups"],
                   "input_file_roles":closure["input_file_roles"],
                   "payload_references":closure["payload_references_verified"],
                   "per_batch_unique_object_checks":closure["payload_objects_verified_per_batch_sum"],
                   "case_gzip_members":closure["case_gzip_members_verified"],
                   "archive":pin(read(ROOT/"input/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip")),
                   "manifest":pin(read(ROOT/"fixed-c-verification/BUNDLE_MANIFEST.json"))},
        "minimum_entry":"python3 source/verify_evidence_bundle.py input/Hepta_FixedC_305_Completed_Full_Reproduction_20261221_0b80.private.zip",
        "logical_restoration_tool":"source/materialize_fixed_c_bundle.py",
        "input_closure_tool":"source/verify_fixed_c_reproduction_inputs.py",
        "alter_saved_projection_tool":"source/verify_alter_saved_projection.py",
        "no_scientific_events_repeated":True,
        "actual_restored_tree":str(ROOT/"fixed-c-logical"),
        "full_original_public_alter_inputs_in_archive":False,
        "public_alter_source_locator_manifest":"alter-verification/VERIFIED_PUBLIC_INPUTS.json",
        "bootstrap_layout_is_static_only":True}
    scope_raw=json.dumps(scope,sort_keys=True,ensure_ascii=False,indent=2).encode()+b"\n"
    save(PACK/"evidence/SCOPE_COUNTS.json",scope_raw)
    copied.append({"path":"evidence/SCOPE_COUNTS.json","original_path":None,**pin(scope_raw)})
    paths=[p for p in PACK.rglob("*") if p.is_file()]
    need(len(paths)==len(copied)==len({x["path"] for x in copied}),"complete package file list")
    manifest={"schema":"hepta.d636.reproducibility-closure-package.v1",
              "scope":"original artifacts / saved byte identity / portable logical recovery only",
              "immutable_previous_archive":original_pin,
              "files":sorted(copied,key=lambda x:x["path"]),"scientific_events_repeated":0}
    mraw=json.dumps(manifest,sort_keys=True,ensure_ascii=False,indent=2).encode()+b"\n"
    save(PACK/"MANIFEST.json",mraw)
    members=sorted([p for p in PACK.rglob("*") if p.is_file()])
    with tarfile.open(ARCHIVE,"x:gz",compresslevel=6) as t:
        for p in members:
            t.add(p,arcname=PACK.name+"/"+p.relative_to(PACK).as_posix(),recursive=False)
    expected={PACK.name+"/"+row["path"]:row for row in copied}
    expected[PACK.name+"/MANIFEST.json"]=pin(mraw)
    with tarfile.open(ARCHIVE,"r:gz") as t:
        entries=t.getmembers()
        need(len(entries)==len(expected) and {x.name for x in entries}==set(expected),"exact archive member namespace")
        for entry in entries:
            need(entry.isfile(),"regular tar member")
            raw=t.extractfile(entry).read()
            need(pin(raw)=={k:expected[entry.name][k] for k in ("bytes","sha256")},"archive full member readback")
    need(pin(read(original_archive))==original_pin,"old package still unchanged")
    receipt={"schema":"hepta.d636.reproducibility-closure-seal.v1","completed":True,
        "archive_path":str(ARCHIVE),"archive":pin(read(ARCHIVE)),
        "manifest_path":str(PACK/"MANIFEST.json"),"manifest":pin(mraw),
        "report_path":str(ROOT/"REPRODUCIBILITY_CLOSURE_20261221_ZH.md"),
        "report":pin(read(ROOT/"REPRODUCIBILITY_CLOSURE_20261221_ZH.md")),
        "package_root":str(PACK),"regular_archive_members":len(expected),
        "manifest_files":len(copied),"all_member_bytes_readback_verified":True,
        "prior_package_unchanged":True,"scientific_events_repeated":0,
        "wall_seconds_before_receipt":time.monotonic()-started}
    raw=json.dumps(receipt,sort_keys=True,indent=2).encode()+b"\n"
    save(ROOT/"PACKAGE_RECEIPT.json",raw)
    print(raw.decode(),end="",flush=True)


if __name__=="__main__":
    main()

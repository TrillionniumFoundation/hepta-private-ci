"""Exact saved environment plus three explicit system files; never load codec modules."""
from hashlib import sha256
import os
from pathlib import Path
import stat
from fresh_io import stable,parse
from window_validation import need

def desc(raw):return {"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
def original(root,name,cap=8*1024*1024):return parse(stable(root/name,cap))
def verify(science,extension,out,check):
    window=science/"window"
    raw=stable(window/"CODEC_ENVIRONMENT.original.json",8*1024*1024)
    need(desc(raw)==extension["original_codec_environment"],"Original codec environment exact words")
    env=parse(raw);binding=original(science,"INPUT_BINDING.original.json")["window_input"]
    expected=binding["environment"]
    need(env["schema"]=="natural400.minimal-codec-environment.v1" and env["complete"] is True
         and env["source_manifest_sha256"]=="7f39a700fc166bdb2a295eea2fbcfe12c042297cdb1ab6696c5395c46936c05a"
         and env["packages"]=={"av":"19.1.0","numpy":"2.4.6","pip":"24.0"}
         and env["media_opens"]==0,"Independent original installed-codec profile, not encoder environment")
    for key in ("environment","build_result","archive_receipt","build_binding"):
        saved=stable(window/("CODEC_"+key.upper()+".original.json"),8*1024*1024)
        need(desc(saved)=={k:expected[key][k] for k in ("bytes","sha256")},"Exact retained original codec control")
    built=original(window,"CODEC_BUILD_RESULT.original.json")
    bind=original(window,"CODEC_BUILD_BINDING.original.json")
    receipt=original(window,"CODEC_ARCHIVE_RECEIPT.original.json")
    need(built["passed"] is True and built["error"] is None and built["environment_file"]==desc(raw)
         and built["source_manifest_sha256"]==env["source_manifest_sha256"]
         and bind["source_manifest_sha256"]==env["source_manifest_sha256"]
         and bind["environment"]==expected["environment"] and built["source_commit"]==bind["source_commit"]
         and receipt["all_member_SHA_CRC_EOF"] is True,"Actual original build/manifest chain")
    prefix=Path(env["sys_prefix"]);inv=env["venv_inventory"];names=set()
    for path in prefix.rglob("*"):
        check()
        name=path.relative_to(prefix).as_posix()
        if path.is_symlink():
            need(name=="lib64" and os.readlink(path)=="lib","Only original codec lib64 symlink")
        elif path.is_file():names.add(name)
        else:need(path.is_dir(),"No special installed entry")
    need(inv["links"]=={"lib64":"lib"} and names==set(inv["files"]),"Full original codec installation membership")
    total=0
    for name,pin in inv["files"].items():
        check();need(not name.startswith("/") and all(x not in ("",".","..") for x in name.split("/")),
                     "Canonical codec member")
        data=stable(prefix/name,128*1024*1024);total+=len(data)
        need(desc(data)==pin,"Original installed codec bytes unchanged")
    need(total==inv["total_bytes"] and total<=512*1024*1024,"Original inventory total")
    before_raw=stable(window/"NATIVE_FILES_BEFORE.json",1024*1024)
    after_raw=stable(window/"NATIVE_FILES_AFTER.json",1024*1024)
    need(desc(after_raw)==extension["original_V2_after"],"Original actual AFTER map")
    before,after=parse(before_raw),parse(after_raw)
    known={v["path"]:v for v in env["actual_mapped_files"]}
    extra={v["path"]:{k:v[k] for k in ("path","bytes","sha256")} for v in extension["exact_additional_system_files"]}
    need(len(known)==70 and len(before)==69 and len(after)==72 and len(extra)==3
         and not set(extra)&set(known),"Explicit new dependency domain and original distinct inventories")
    def admitted(record,expanded):
        p=Path(record["path"])
        if p.is_relative_to(prefix):
            need(env["native_inventory"].get(p.relative_to(prefix).as_posix())=={k:record[k] for k in ("bytes","sha256")},
                 "Original codec ELF inventory")
        else:
            need((known.get(record["path"])==record) or (expanded and extra.get(record["path"])==record),
                 "Exact original system file or one of the three new frozen files")
    for record in before:admitted(record,False)
    for record in after:admitted(record,True)
    bmap={v["path"]:v for v in before};amap={v["path"]:v for v in after}
    need(len(bmap)==len(before) and len(amap)==len(after) and set(amap)-set(bmap)==set(extra)
         and all(amap.get(k)==v for k,v in bmap.items()),"Exactly three additions, no replacement or removal")
    checked={}
    for record in list(known.values())+list(extra.values()):
        check();data=stable(Path(record["path"]),128*1024*1024)
        need(desc(data)=={k:record[k] for k in ("bytes","sha256")},"Current bound native file unchanged")
        checked[record["path"]]=record
    report={"original_codec_inventory_files":len(names),"original_codec_inventory_bytes":total,
            "original_mapped_files":len(known),"before_loaded_files":len(before),"after_loaded_files":len(after),
            "new_explicit_system_files":list(extra.values()),"current_distinct_file_hashes":len(checked),
            "other_original_files_unchanged":True,"no_av_numpy_or_ELF_import":True,
            "original_native_gate_remains_failed":True,"new_source_extended_binding":True,
            "package_provenance_scope":extension["provenance_scope"]}
    out.json("ENVIRONMENT_READBACK.json",report)
    return report

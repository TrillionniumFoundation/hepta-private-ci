"""Read-only semantic audit of the four original material-transfer metadata files."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
PACK=ROOT/"transport_materials_to_desktop_v1"
START=time.monotonic()
CHECKS={}
READ_BYTES=0
BEFORE={}
def need(ok,name):
    row=CHECKS.setdefault(name,{"count":0,"passed":True})
    row["count"]+=1
    row["passed"]=row["passed"] and bool(ok)
    if not ok:
        raise RuntimeError(name)
def meta(st):
    return [st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,st.st_nlink,
            st.st_size,st.st_mtime_ns,st.st_ctime_ns]
def read(name,pin):
    global READ_BYTES
    path=(ROOT/"prepare_inputs_v1"/name) if name=="LOCATE.desktop.json" else PACK/name
    need(time.monotonic()-START<100 and path.resolve(strict=True)==path,
         "bounded_canonical_input:"+name)
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_uid==1000 and before.st_nlink==1
         and before.st_size==pin["bytes"],"fixed_regular_input:"+name)
    with path.open("rb") as stream:
        need(meta(os.fstat(stream.fileno()))==meta(before),"open_identity:"+name)
        data=stream.read(pin["bytes"]+1)
        READ_BYTES+=len(data)
        need(meta(os.fstat(stream.fileno()))==meta(before),"read_identity:"+name)
    need(READ_BYTES<=64<<20 and len(data)==pin["bytes"]
         and hashlib.sha256(data).hexdigest()==pin["sha256"]
         and meta(path.lstat())==meta(before),"whole_original_pin:"+name)
    return data,{"pin":pin,"metadata":meta(before)}
def main():
    config_raw=sys.stdin.buffer.read(16385)
    need(len(config_raw)<=16384 and hashlib.sha256(config_raw).hexdigest()==sys.argv[1],
         "Root_exact_config")
    cfg=json.loads(config_raw)
    need(cfg["schema"]=="hepta.root.original-pack-metadata-audit-input.v1"
         and cfg["original_H"]=="1a2b5851081-d253-38f27","original_pack_identity")
    parsed={}
    for name,pin in cfg["pins"].items():
        raw,row=read(name,pin)
        BEFORE[name]=row
        parsed[name]=json.loads(raw)
    p,r,m,l=(parsed[n]for n in ("PACK.json","RESULT.json","OUTPUT_MANIFEST.json","LOCATE.desktop.json"))
    material={"bytes":2397576,"sha256":"0da467baba49819eae2b2f63d164b6e6c2e037a6d18bc8366f8c03ed35086a84"}
    freeze={"bytes":2000,"sha256":"62d1fb580876b764f6ef615b9b0f8de17eb835c94225fcbcbccacd92ec52ed2b"}
    need(p["schema"]=="hepta.minilm.split-lossless-parts.v1" and p["complete"]is True
         and p["source_unchanged"]is True and p["source_full_byte_checks"]==3,"complete_three_read_pack")
    need(l["schema"]=="hepta.minilm.split-material-location.v1" and l["complete"]is True
         and l["host"]=="desktop" and l["scope"]=="all" and l["first_error"]is None
         and l["cleanup_errors"]==[] and l["material_pin"]==material,"original_desktop_locate")
    need(p["boundary"]=={"kind":"fixed_material_subset","material_pin":material,
         "scope":"all","requested_locate_pin":cfg["pins"]["LOCATE.desktop.json"]},
         "exact_requested_boundary")
    files=p["files"]
    need(len(files)==p["file_count"]==10600 and len({f["path"]for f in files})==10600
         and set(f["path"]for f in files)==set(l["missing"]),"all_requested10600_members")
    offset=0
    for f in files:
        path=PurePosixPath(f["path"])
        need(not path.is_absolute() and str(path)==f["path"] and ".."not in path.parts
             and "."not in path.parts and "\\"not in f["path"] and "\0"not in f["path"],
             "safe_member")
        need(f["mode"]in ("100644","100755","120000") and f["offset"]==offset
             and f["source"]["pin"]==f["pin"] and r["source_before"][f["path"]]==f["source"],
             "contiguous_original_member")
        offset+=f["pin"]["bytes"]
    need(offset==p["raw_bytes"]==205784785,"exact_original_raw_bytes")
    parts=p["parts"]
    need(len(parts)==7 and [x["name"]for x in parts]==["part_%03d.gz"%i for i in range(7)],
         "exact_seven_parts")
    need(sum(x["raw_pin"]["bytes"]for x in parts)==offset
         and sum(x["compressed_pin"]["bytes"]for x in parts)==108181611,
         "whole_part_byte_join")
    need(r["schema"]=="hepta.minilm.split-preparation-result.v1" and r["complete"]is True
         and r["action"]=="pack" and r["host"]=="rog" and r["scope"]=="all"
         and r["first_error"]is None and r["cleanup_errors"]==[]
         and r["late_output_error"]is None,"original_complete_pack_result")
    need(r["source_freeze"]==freeze and r["source_publication"]=="3eddfa33e9030a0b2a836526ded575d9f2a0b240"
         and r["material_pin"]==material and r["packed_files"]==files and r["parts"]==parts
         and r["source_unchanged"]is True,"exact_source_and_result_join")
    need(all(r[k]==0 for k in ("Owner_calls","Cargo_calls","model_calls","qualification_calls"))
         and r["IO_before_outputs"]["close_errors"]==[],"no_science_or_close_error")
    need(m["schema"]=="hepta.minilm.split-preparation-manifest.v1"
         and m["source_freeze"]==freeze and m["stage_passed"]is True
         and m["complete_observed_prefix"]is True,"complete_original_output_manifest")
    expected={"PACK.json":cfg["pins"]["PACK.json"],"RESULT.json":cfg["pins"]["RESULT.json"]}
    expected.update({x["name"]:x["compressed_pin"]for x in parts})
    prefix="transport_materials_to_desktop_v1/"
    need(set(m["files"])=={prefix+n for n in expected},"manifest_exact_nine_members")
    for name,pin in expected.items():
        need(m["files"][prefix+name]["pin"]==pin,"manifest_full_pin:"+name)
    need(r["pack_manifest"]["pin"]==cfg["pins"]["PACK.json"]
         and r["pack_manifest"]["metadata"]==BEFORE["PACK.json"]["metadata"],
         "record_pack_current_identity")
    after={}
    for name,pin in cfg["pins"].items():
        _,after[name]=read(name,pin)
    need(after==BEFORE,"all_four_originals_unchanged")
    result={"schema":"hepta.root.original-pack-metadata-audit-result.v1","passed":True,
        "original_H":cfg["original_H"],"checks":CHECKS,"source_before":BEFORE,"source_after":after,
        "files":len(files),"raw_bytes":offset,
        "parts":[{"name":x["name"],"raw_pin":x["raw_pin"],"compressed_pin":x["compressed_pin"],
                  "crc32":x["crc32"]}for x in parts],
        "whole_metadata_read_bytes":READ_BYTES,"elapsed_seconds":time.monotonic()-START,
        "pack_replayed":False,"new_model_calls":0,"new_qualification_calls":0,
        "compressed_parts_current_read":False,
        "receiver_validation":"original installer scans all full compressed/raw/member pins before destination writes"}
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    main()

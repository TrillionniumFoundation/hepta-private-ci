"""Pure byte adaptation of already saved expected rows; no numerical oracle.

The original 8,630 Core rows and coherent alias are unchanged. Exactly the two
ABI-only extents move from research cap97+1 to production cap1048576+1.
"""
import hashlib
import io
import struct
import zipfile
from pathlib import Path
import custody as C

MATH = {"bytes":951996,"sha256":"06cbb97cfd985a7cfab9cac7dcb951d8abcf5c10cda5eebc97d1cdd3f9822215"}
EXTENT = 1 << 20
CANARY = bytes([0xc7]) * 32

def original_records(raw):
    C.need(C.pin(raw) == MATH, "original mathematical artifact, never regenerated")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        C.need(len(names)==len(set(names))==4 and set(names)=={
            "MANIFEST.json","MERGED_EXPECTED_CASES_R2.jsonl",
            "MERGED_INDEPENDENT_CERTIFICATES_R2.jsonl","MERGE_REVIEW_RESULT_R2.json"},
            "original four mathematical members")
        C.need(sum(i.file_size for i in z.infolist())<=12*C.MiB and
               all(not i.is_dir() and i.file_size<=8*C.MiB for i in z.infolist()),"original math cap")
        C.need(z.testzip() is None,"original math CRC")
        manifest=C.strict(z.read("MANIFEST.json"))
        C.need(len(manifest["files"])==3,"original math manifest count")
        for row in manifest["files"]:
            C.need(C.pin(z.read(row["path"]))=={"bytes":row["bytes"],"sha256":row["sha256"]},
                   "original math member identity")
        lines=z.read("MERGED_EXPECTED_CASES_R2.jsonl").splitlines(keepends=True)
    C.need(len(lines)==8633 and all(x.endswith(b"\n") for x in lines),"complete expected lines")
    rows=[C.strict(x) for x in lines]
    C.need([r["ordinal"] for r in rows]==list(range(8633)),"all unique original ordinals")
    return list(zip(lines,rows))

def owned(row):
    ordinal=row["ordinal"]
    logical=[bytes.fromhex(row[k]) for k in ("source_hex","output_before_hex","workspace_before_hex")]
    after=[logical[0],bytes.fromhex(row["output_after_hex"]),bytes.fromhex(row["workspace_after_hex"])]
    if ordinal in (8630,8631):
        C.need(row["expected_return_code"]==1<<32 and row["layout"]=="disjoint" and
               row["group"]=="abi_extent","original ABI-only cases")
        index=ordinal-8630
        C.need(len(logical[index])==98 and after==logical,"original98 byte refusal unchanged")
        logical[index]+=b"\x5c"*(EXTENT+1-98)
        after[index]=logical[index]
    if row["layout"]=="disjoint":
        before=[CANARY+(x if x else b"\x5d")+CANARY for x in logical]
        wanted=[CANARY+(x if x else b"\x5d")+CANARY for x in after]
        ranges=[(i,32,len(x)) for i,x in enumerate(logical)]
    else:
        C.need(ordinal==8632 and row["layout"]=="source_output_overlap" and
               row["expected_return_code"]==4<<32,"one coherent original alias")
        origin=row["origin"]; shared=bytes.fromhex(origin["shared_before_hex"])
        C.need(len(shared)==origin["shared_allocation_bytes"]==104 and
               origin["source_offset"]==0 and origin["output_offset"]==8 and
               shared[:32]==logical[0] and shared[8:]==logical[1] and logical[2]==b"" and
               after==logical,"single physical allocation")
        before=[CANARY+shared+CANARY,CANARY+b"\x5d"+CANARY]
        wanted=list(before); ranges=[(0,32,32),(0,40,96),(1,32,0)]
    C.need(all(len(x)==len(y) for x,y in zip(before,wanted)),"immutable allocation extents")
    return ranges,before,wanted

def record_bytes(row):
    ranges,before,wanted=owned(row)
    raw=struct.pack("<IIQ",row["ordinal"],len(before),row["expected_return_code"])
    raw+=b"".join(struct.pack("<IIQ",*r) for r in ranges)
    raw+=b"".join(struct.pack("<Q",len(a))+a+b for a,b in zip(before,wanted))
    C.need(len(raw)<=2*C.MiB+2048,"one bounded complete binary input record")
    return raw

def prepare(math_raw, destination):
    rows=original_records(math_raw)
    records=[record_bytes(row) for _,row in rows]
    raw=b"FACTPNL1"+struct.pack("<II",1,8633)+b"".join(struct.pack("<Q",len(x))+x for x in records)
    C.need(len(raw)<=16*C.MiB,"complete production panel cap")
    result={"schema":"fee-act.production.panel-derivation.r0","original_archive":MATH,
        "original_expected_line_count":8633,"source_Core_rows_unchanged":8630,
        "original_alias_unchanged":1,"ABI_extent_only_adaptations":[8630,8631],
        "research_extent":97,"production_extent":EXTENT,"payload":C.pin(raw),
        "mathematical_oracle_calls":0,"new_samples":0,"candidate_calls":0,
        "rows":[{"ordinal":i,"original_line":C.pin(line),"binary_record":C.pin(records[i])}
                for i,(line,_) in enumerate(rows)]}
    C.write_new(Path(destination)/"RAW_PANEL.bin",raw,16*C.MiB)
    C.save(Path(destination)/"PANEL_DERIVATION.json",result,4*C.MiB)
    return result

def split_records(raw, cap):
    records=[]; at=0
    while at<len(raw):
        C.need(at+8<=len(raw),"complete record length")
        n=struct.unpack_from("<Q",raw,at)[0];at+=8
        C.need(n<=cap and at+n<=len(raw),"complete bounded binary record")
        records.append(raw[at:at+n]);at+=n
    C.need(at==len(raw),"binary EOF")
    return records

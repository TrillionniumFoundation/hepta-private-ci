"""Repair classic-ZIP central offsets using locally validated records and an external manifest.

Always writes a new file; the archived immutable original is never modified.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib

LOCAL=struct.Struct("<IHHHHHIIIHH")
CENTRAL=struct.Struct("<IHHHHHHIIIHHHHHII")
END=struct.Struct("<IHHHHIIH")
LH,CH,EO=0x04034b50,0x02014b50,0x06054b50


def sha(data):
    return hashlib.sha256(data).hexdigest()


def repair(blob,manifest):
    if sha(blob)!=manifest["full_package_sha256"] or len(blob)!=manifest["full_package_bytes"]:
        raise ValueError("source full archive hash or length differs from manifest")
    expected={x["path"]:x for x in manifest["files"]}
    if len(expected)!=len(manifest["files"]):raise ValueError("duplicate manifest name")
    start=0;physical={}
    while start+4<=len(blob) and struct.unpack_from("<I",blob,start)[0]==LH:
        h=LOCAL.unpack_from(blob,start)
        _,version,flags,method,clock,date,crc,compressed,plain,nlen,xlen=h
        if flags&~0x800 or method not in (0,8):raise ValueError("unsupported classic local record")
        name=blob[start+LOCAL.size:start+LOCAL.size+nlen].decode("utf-8" if flags&0x800 else "cp437")
        e=expected.get(name)
        if e is None or name in physical or e["bytes"]!=plain:raise ValueError("unexpected local member")
        pos=start+LOCAL.size+nlen+xlen;end=pos+compressed
        if end>len(blob):raise ValueError("truncated local payload")
        if method==8:
            dec=zlib.decompressobj(-15)
            raw=dec.decompress(blob[pos:end],plain+1)
            if len(raw)>plain or not dec.eof or dec.unused_data or dec.unconsumed_tail:
                raise ValueError("compressed record length or stream boundary mismatch")
        else:raw=blob[pos:end]
        if len(raw)!=plain or sha(raw)!=e["sha256"] or zlib.crc32(raw)!=crc:
            raise ValueError("local member content mismatch: "+name)
        physical[name]=(start,compressed,plain,crc,method,flags)
        start=end
    if set(expected)!=set(physical):raise ValueError("incomplete physical record set")
    out=bytearray(blob);central_start=start;found=set();changed=[]
    while start+4<=len(blob) and struct.unpack_from("<I",blob,start)[0]==CH:
        c=CENTRAL.unpack_from(blob,start)
        _,made,version,flags,method,clock,date,crc,compressed,plain,nlen,xlen,ncomment,disk,iattr,eattr,pointer=c
        name=blob[start+CENTRAL.size:start+CENTRAL.size+nlen].decode("utf-8" if flags&0x800 else "cp437")
        if disk or name in found or name not in physical:raise ValueError("invalid central member")
        actual,*header=physical[name]
        if header!=[compressed,plain,crc,method,flags]:raise ValueError("central vs local attributes mismatch")
        if actual!=pointer:
            struct.pack_into("<I",out,start+42,actual)
            changed.append({"path":name,"old_offset":pointer,"physical_offset":actual})
        found.add(name);start+=CENTRAL.size+nlen+xlen+ncomment
    if found!=set(expected):raise ValueError("incomplete central record set")
    sig,disk,first_disk,count_disk,count,size,offset,comment=END.unpack_from(blob,start)
    if (sig,disk,first_disk,count_disk,count,size,offset,len(blob)-start-END.size)!=(EO,0,0,len(found),len(found),start-central_start,central_start,comment):
        raise ValueError("invalid end-of-central-directory tuple")
    with zipfile.ZipFile(io.BytesIO(out)) as z:
        for name,e in expected.items():
            if sha(z.read(name))!=e["sha256"]:raise ValueError("post-repair readback mismatch")
    return bytes(out),{"source_sha256":sha(blob),"repaired_sha256":sha(out),"bytes":len(out),
        "physical_members_sha256_crc_verified":len(physical),"public_members":sum(x["in_repository_capsule"] for x in expected.values()),
        "patched_central_offset_fields":len(changed),"byte_positions_changed":sum(a!=b for a,b in zip(blob,out)),
        "physical_records_identical":out[:central_start]==blob[:central_start],"changed_members":changed}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source",type=Path);p.add_argument("manifest",type=Path)
    p.add_argument("destination",type=Path);p.add_argument("receipt",type=Path)
    a=p.parse_args()
    if len({a.source.resolve(),a.manifest.resolve(),a.destination.resolve(),a.receipt.resolve()})<4:
        raise ValueError("source, manifest, two destinations must be distinct")
    if a.destination.exists() or a.receipt.exists():raise FileExistsError("destinations already exist")
    fixed,receipt=repair(a.source.read_bytes(),json.loads(a.manifest.read_text()))
    with a.destination.open("xb") as f:f.write(fixed)
    with a.receipt.open("x") as f:json.dump(receipt,f,indent=2);f.write("\n")

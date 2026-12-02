"""Package complete fixed-representation alias evidence; no scientific execution."""
from pathlib import Path
import hashlib,json,os,sys,time,zipfile
def h(b):return hashlib.sha256(b).hexdigest()
def main(root):
    cpu,wall=time.process_time(),time.perf_counter()
    source=Path(__file__).resolve().parent
    out=root/"evidence_v1";out.mkdir(exist_ok=False)
    entries={}
    def add(name,path):
        assert name not in entries
        assert path.is_file() and not path.is_symlink()
        b=path.read_bytes()
        entries[name]=b
    for p in sorted(source.iterdir()):
        if p.is_file():add("source/"+p.name,p)
    for n in ("INPUTS_ORIGINAL128.zip","INPUT_MANIFEST.json","SOURCE_FREEZE.json","AUDIT_SOURCE_FREEZE.json","SOURCE_READY.json","SOURCE_READY_REVIEWED.json","JOBS.json"):
        add(n,root/n)
    for folder in ("execution_v1","independent_audit_v1"):
        for p in sorted((root/folder).rglob("*")):
            if p.is_file():add(str(p.relative_to(root)),p)
    manifest={n:{"bytes":len(b),"sha256":h(b)} for n,b in entries.items()}
    mb=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    with (out/"MANIFEST.json").open("xb") as f:f.write(mb)
    entries["MANIFEST.json"]=mb
    assert sum(map(len,entries.values()))<=134217728
    target=out/"Hepta_Fixed_Representation_Optimality_Audit_20261202.zip"
    with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,b in sorted(entries.items()):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100600<<16
            z.writestr(info,b)
    with zipfile.ZipFile(target) as z:
        assert sorted(z.namelist())==sorted(entries)
        assert z.testzip() is None
        for n,b in entries.items():assert z.read(n)==b,n
    with target.open("rb") as f:bundle_sha=hashlib.file_digest(f,"sha256").hexdigest()
    receipt={"schema":"hepta.representation-alias.evidence-bundle.v1","path":str(target),"bytes":target.stat().st_size,
             "sha256":bundle_sha,"members":len(entries),"uncompressed_bytes":sum(map(len,entries.values())),
             "manifest_sha256":h(mb),"all_members_byte_readback":True,"all_members_CRC_checked":True,
             "new_neural_forwards":0,"new_optimizer_calls":0,"new_DP_calls":0,
             "CPU_seconds":time.process_time()-cpu,"wall_seconds":time.perf_counter()-wall}
    raw=(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
    with (out/"BUNDLE_RECEIPT.json").open("xb") as f:f.write(raw)
    print(json.dumps(receipt,indent=2))
if __name__=="__main__":main(Path(sys.argv[1]))

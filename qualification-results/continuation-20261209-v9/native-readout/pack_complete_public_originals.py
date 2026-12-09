"""Preserve every original public member using one cross-file lossless transport."""
from pathlib import Path
import hashlib, io, json, lzma, os, tarfile, time, zipfile
source=Path("/data/hepta-f3d-six-plus-four-public-originals-20261209-v1/public-originals.zip")
target=Path("/data/hepta-f3d-six-plus-four-public-originals-20261209-v2")
def sha(b): return hashlib.sha256(b).hexdigest()
def save(p,b):
    with p.open("xb") as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def main():
    start=time.monotonic_ns();cpu=time.process_time_ns();target.mkdir(mode=0o700)
    raw=source.read_bytes()
    if len(raw)!=4078336 or sha(raw)!="0ccfb46691d348ce9a39575446e97f4a6fe092eb6dad780f605bead219b4c6e8":
        raise ValueError("original complete zip bytes differ")
    rows=[]
    output=target/"public-originals.tar.xz"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos=archive.infolist()
        if len(infos)!=658 or len({v.filename for v in infos})!=658:
            raise ValueError("original public member count")
        with tarfile.open(output,"x:xz",preset=6,format=tarfile.PAX_FORMAT) as packed:
            for info in sorted(infos,key=lambda v:v.filename):
                name=info.filename
                parts=Path(name).parts
                if info.is_dir() or not parts or name.startswith("/") or ".." in parts:
                    raise ValueError("unexpected original path")
                body=archive.read(info)
                row={"path":name,"bytes":len(body),"sha256":sha(body)}
                rows.append(row)
                member=tarfile.TarInfo(name)
                member.size=len(body);member.mode=0o600;member.mtime=0
                packed.addfile(member,io.BytesIO(body))
    with tarfile.open(output,"r:xz") as archive:
        actual=[]
        for m in archive.getmembers():
            body=archive.extractfile(m).read()
            actual.append({"path":m.name,"bytes":len(body),"sha256":sha(body)})
    if actual!=rows:
        raise ValueError("lossless member re-read differs")
    body=output.read_bytes()
    result={"schema":"hepta.native-six-plus-four.lossless-original-transport.v1",
            "source_zip":{"path":str(source),"bytes":len(raw),"sha256":sha(raw)},
            "transport":{"path":str(output),"bytes":len(body),"sha256":sha(body)},
            "members":rows,"member_count":len(rows),"raw_member_bytes":sum(r["bytes"] for r in rows),
            "all_original_member_bytes_preserved":True,"actual_native_calls":0,"new_scientific_samples":0,
            "wall_ns":time.monotonic_ns()-start,"cpu_ns":time.process_time_ns()-cpu}
    save(target/"TRANSPORT-IDENTITY.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps({k:v for k,v in result.items() if k!="members"},sort_keys=True),flush=True)
if __name__=="__main__":main()

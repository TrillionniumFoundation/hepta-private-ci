"""Optional fetch of precisely the pinned public files. Existing validated parts are reused."""
import hashlib,json,sys,os,time,urllib.request
from pathlib import Path
from prespec import HERE
SPEC=json.loads((HERE/'SOURCES.json').read_bytes())

def valid(path,item):
    path=Path(path)
    if not path.is_file() or path.is_symlink() or path.stat().st_size!=item["size"]:return False
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==item["sha256"]

def download(entry,target):
    if target.exists():
        if valid(target,entry):return
        raise ValueError("incorrect cached bytes")
    url="https://huggingface.co/datasets/"+SPEC["repository"]+"/resolve/"+SPEC["revision"]+"/"+entry["name"]
    for suffix in ("","?download=true","?download=1"):
        partial=target.with_suffix(".part")
        try:
            with urllib.request.urlopen(url+suffix,timeout=120) as source,partial.open("xb") as out:
                for _ in range(entry['size']//1048576+2):
                    b=source.read(1048576)
                    if not b:break
                    out.write(b)
            if not valid(partial,entry):raise ValueError("digest")
            os.link(partial,target)
            return
        except (OSError,ValueError) as e:print(entry["name"],type(e).__name__,getattr(e,"code",None),file=sys.stderr,flush=True)
        finally:
            if partial.exists():partial.unlink()
    raise RuntimeError("cannot retrieve pinned data")

if __name__=="__main__":
    root=Path(sys.argv[1])
    root.mkdir(exist_ok=True,parents=True)
    failed=[]
    for idx,item in enumerate(SPEC["files"]):
        if len(sys.argv)>2 and sys.argv[2]=="--middle" and idx in (0,6):continue
        try:
            download(item,root/Path(item["name"]).name)
            print(idx,item["size"],flush=True)
        except RuntimeError:failed.append(idx)
    if failed:raise RuntimeError(str(failed))

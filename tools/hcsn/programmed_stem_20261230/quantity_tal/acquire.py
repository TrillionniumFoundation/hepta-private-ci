"""Run only after the external plan publication. Public pinned bytes, no account."""
import sys,urllib.request as request
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import SOURCE,lock,read_fixed,paths,need,sha,put,display
from quantity_external.acquire import Redirect,validate

def acquire(w,registered):
    need(lock(w)==registered,"plan")
    folder,_=paths(w)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    client=request.build_opener(request.ProxyHandler({}),Redirect())
    hashes={}
    for item in SOURCE["files"]:
        p=folder/Path(item["path"]).name
        if not p.exists():
            uri="https://huggingface.co/datasets/{}/resolve/{}/{}".format(
                SOURCE["name"],SOURCE["revision"],item["path"])
            validate(uri)
            with client.open(uri,timeout=60) as stream:
                validate(stream.url)
                need(stream.status==200)
                raw=stream.read(item["size"]+1)
            need(len(raw)==item["size"])
            put(p,raw)
        hashes[item["path"]]=sha(read_fixed(folder,item))
    return hashes

if __name__=="__main__":
    _,root,registered=sys.argv
    print(display(acquire(Path(root).resolve(),registered)).decode(),end="")

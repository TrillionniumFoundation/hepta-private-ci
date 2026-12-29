"""Retry interrupted public input transfers. Scoring accepts only exact complete blobs."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

from workflow_collect import check, items, verify


def get(pair):
    folder,f = pair
    name = f["name"]
    check(Path(name).name == name and name.endswith("_4trials.json"),"basename")
    final = folder/name
    part = final.with_suffix(".partial")
    url = ("https://raw.githubusercontent.com/sierra-research/tau2-bench/"
           "9daa383b5fe51615248e320759c86a9e100ba5fa/data/tau2/results/final/"+name)
    for attempt in range(8):
        if final.exists():
            verify(final,f)
            return True
        size = part.stat().st_size if part.exists() else 0
        check(size <= f["bytes"], "too many bytes")
        try:
            if size != f["bytes"]:
                req = Request(url,headers={"Accept-Encoding":"identity"})
                if size:
                    req.add_header("Range",f"bytes={size}-")
                with urlopen(req,timeout=150) as stream:
                    resume = stream.status == 206
                    if resume:
                        check(stream.getheader("Content-Range") ==
                              f"bytes {size}-{f['bytes']-1}/{f['bytes']}", "range")
                    else:
                        check(stream.status == 200,"response")
                    print("transfer",f["git_blob"][:8],attempt,size,stream.status,flush=True)
                    with part.open("ab" if resume else "wb") as dest:
                        while data := stream.read1(131072):
                            dest.write(data)
            if part.stat().st_size == f["bytes"]:
                verify(part,f)
                os.link(part,final)
                part.unlink()
                print("verified",name,flush=True)
                return True
        except (OSError,TimeoutError) as exc:
            print("partial",name,attempt,type(exc).__name__,flush=True)
            time.sleep(min(2**attempt,20))
    return False


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=True,mode=0o700)
    ordered = sorted(items(),key=lambda f:(not ("_telecom_" in f["name"]),-f["bytes"]))
    with ThreadPoolExecutor(max_workers=5) as pool:
        done = list(pool.map(get,[(root,f) for f in ordered]))
    check(all(done),"incomplete input")
    for f in ordered:
        verify(root/f["name"],f)
    print("total",sum(f["bytes"] for f in ordered))

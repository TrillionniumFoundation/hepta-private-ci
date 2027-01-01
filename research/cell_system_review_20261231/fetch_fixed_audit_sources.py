#!/usr/bin/env python3
"""Rebuild exact source readback for a saved audit; no project code is executed."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    review=json.loads(a.review.read_bytes())
    rows=review.get("sources",review.get("source_readback"))
    if not isinstance(rows,list) or not rows:
        raise ValueError("review must contain frozen sources/source_readback")
    if a.output.exists():
        raise FileExistsError(a.output)
    out=[]
    for row in rows:
        ref,path=row["ref"],row["path"]
        if not re.fullmatch("[0-9a-f]{40}",ref) or path.startswith("/") or ".." in Path(path).parts:
            raise ValueError("invalid fixed source identity")
        url="https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+ref+"/"+path
        req=urllib.request.Request(url,headers={"User-Agent":"hepta-saved-artifact-readback"})
        with urllib.request.urlopen(req,timeout=60) as response:
            raw=response.read(row["bytes"]+1)
        git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if len(raw)!=row["bytes"] or hashlib.sha256(raw).hexdigest()!=row["sha256"] or git_blob!=row["git_blob_sha"]:
            raise ValueError("source identity differs: "+path)
        out.append(dict(path=path,ref=ref,git_blob_sha=git_blob,content=raw.decode("utf-8")))
    with a.output.open("x") as f:
        json.dump({"schema":"hepta.saved-audit.source-readback.v1","sources":out},f,indent=2,ensure_ascii=False)
        f.write("\n")
    print(json.dumps({"files":len(out),"project_imports":0,"science_calls":0}))
if __name__=="__main__":main()

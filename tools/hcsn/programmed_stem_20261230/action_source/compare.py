"""Check the deterministic receipts of two actual run files."""
import hashlib,json,sys
from pathlib import Path

def seal(path):
    raw=path.read_bytes()
    r=json.loads(raw)
    if r["records"]!=2240 or not r["removed"]:raise ValueError("incomplete run")
    return dict(result=hashlib.sha256(raw).hexdigest(),main=r["trace"],approval=r["locked"][0],
                input_plan=r["details"]["plan"],adapted_java=r["details"]["app"],
                android=r["details"]["views"],ods=r["client"]["ods"],csv=r["client"]["csv"],
                recipient=r["client"]["client"])

if __name__=="__main__":
    a,b=map(Path,sys.argv[1:3])
    if a.samefile(b) or a.read_bytes()!=b.read_bytes():raise ValueError("different complete executions required")
    print(json.dumps([seal(a),seal(b)],sort_keys=True,indent=2))

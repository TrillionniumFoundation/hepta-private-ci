from pathlib import Path
import json,hashlib
HERE=Path(__file__).resolve().parent

def seal(filenames,dest):
    data={p:hashlib.sha256((HERE/p).read_bytes()).hexdigest() for p in filenames}
    s=(json.dumps(data,sort_keys=True,indent=2)+"\n").encode()
    path=HERE/dest
    if not path.exists():
        with path.open("xb") as f:f.write(s)
    if path.read_bytes()!=s:raise ValueError("frozen inputs differ")
    return hashlib.sha256(s).hexdigest()

if __name__=="__main__":print(seal(["SOURCES.json","PROTOCOL_ZH.md","LANGUAGE.json","WEIGHTS.json",
    "../action_semantic_v2/LOCK.json"],"PRESPEC.json"))

"""CPU entry. Use a local copy or leave off the argument to download."""
import sys
from pathlib import Path

def definitions():
    ns={'__name__':'direct_worker'}
    root=Path(__file__).resolve().parent
    sys.path.insert(0,str(root.parent))
    ns["SOURCE"]=(root/"coder.cc").read_text()
    for name in ("data","direct"):
        exec(compile((root/(name+".py")).read_text(),name+".py","exec"),ns)
    return ns

def run(path=None):
    ns=definitions()
    if path:
        from types import SimpleNamespace
        from io import BytesIO
        raw=Path(path).read_bytes()
        ns["urllib"]=SimpleNamespace(request=SimpleNamespace(urlopen=lambda *a,**kw:BytesIO(raw)))
    return ns

if __name__=="__main__":
    import json
    print(json.dumps(run(*sys.argv[1:])["main_direct"](),indent=2,allow_nan=False))

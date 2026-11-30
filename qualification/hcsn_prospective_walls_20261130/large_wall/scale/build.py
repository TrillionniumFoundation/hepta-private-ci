"""Make an offline single-file Kaggle source. Only code, quote constants and fingerprints are embedded."""
import argparse,base64,hashlib,io,json
from pathlib import Path
import zipfile


def build(output):
    scale=Path(__file__).resolve().parent;root=scale.parent
    assets=["study.py","tables.json","direct/compiler.py"]+["scale/"+s for s in ("run.py","data.py","scale_model.py","lif_graph.py","kaggle-input.json")]
    assert (scale/"lif_graph.py").read_text().endswith((root/"cloud_repair/lif.py").read_text())
    raw=io.BytesIO()
    with zipfile.ZipFile(raw,"w") as z:
        for n in assets:
            zi=zipfile.ZipInfo(n,(2026,11,30,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(zi,(root/n).read_bytes(),compresslevel=9)
    payload=raw.getvalue();digest=hashlib.sha256(payload).hexdigest()
    loader='''"""Offline 9.9M HCSN WikiText study. The embedded archive contains code and small table constants."""
import base64,hashlib,io,os,runpy,sys,tempfile,zipfile
from pathlib import Path
data=base64.b64decode(PAYLOAD,validate=True)
assert hashlib.sha256(data).hexdigest()==DIGEST
with tempfile.TemporaryDirectory(prefix="hepta-scale-source-") as temp:
    root=Path(temp)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert sorted(z.namelist())==sorted(ASSETS)
        for n in ASSETS:
            dst=root/n;dst.parent.mkdir(exist_ok=True,parents=True);dst.write_bytes(z.read(n))
    sys.path.insert(0,str(root/"scale"))
    runpy.run_path(str(root/"scale/run.py"),run_name="__main__")
'''
    loader=loader.replace("PAYLOAD",repr(base64.b64encode(payload).decode())).replace("DIGEST",repr(digest)).replace("ASSETS",repr(assets))
    output.write_text(loader)
    result={"source_bytes":len(loader.encode()),"source_sha256":hashlib.sha256(loader.encode()).hexdigest(),
            "payload_sha256":digest,"members":assets,"corpus_embedded":False}
    if len(loader.encode())>256*1024:raise ValueError("Source unexpectedly large")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);a=p.parse_args();print(json.dumps(build(a.out),indent=2))

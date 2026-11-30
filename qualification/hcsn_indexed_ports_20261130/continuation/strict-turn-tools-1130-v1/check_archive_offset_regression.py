"""Run the original packaging function and the independent-ZipInfo candidate in isolated temporary directories."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import warnings
import zipfile


def module(file,tag):
    spec=importlib.util.spec_from_file_location(tag,str(file));m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m);return m


def run(mod, should_pass):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);work=root/"rounds/0001/work";work.mkdir(parents=True)
        summary=b"A written conclusion of more than eighty characters with a verified digest and a real archived output."
        (work.parent/"conclusion.md").write_bytes(summary)
        blobs={"00-public.txt":b"first data","01-raw.bin":b"omitted"*15000,"02-public.txt":b"second","03-public.py":b"x=1\n"}
        for name,data in blobs.items():(work/name).write_bytes(data)
        row={"round":1,"accepted":True,"exit_code":0,"elapsed_seconds":1,"when":"fixture",
             "evidence":{k:mod.sha(v) for k,v in blobs.items()},"summary_sha256":mod.sha(summary)}
        out=mod.snapshot_for_round(root,row,root/"cache",1000,"test-prefix")
        md=json.loads((out/"manifest.json").read_text())
        failures=[]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(out/"evidence.zip") as z:
                for rec in md["files"]:
                    try: assert mod.sha(z.read(rec["path"]))==rec["sha256"]
                    except (AssertionError,ValueError,RuntimeError,zipfile.BadZipFile):failures.append(rec["path"])
        with zipfile.ZipFile(out/"reproduction.zip") as z:
            for rec in md["files"]:
                if rec["in_repository_capsule"]:assert mod.sha(z.read(rec["path"]))==rec["sha256"]
        assert bool(failures)!=should_pass
        if should_pass:
            bad=[dict(r,sha256="0"*64) for r in md["files"]]
            try:mod.verify_archived_members(out/"evidence.zip",bad)
            except ValueError:pass
            else:raise AssertionError("full archive validator accepted incorrect hash")
        return failures


if __name__=="__main__":
    a=run(module(Path(sys.argv[1]),"original_pack"),False)
    b=run(module(Path(sys.argv[2]),"corrected_pack"),True)
    print(json.dumps({"original_failed_members":a,"corrected_failed_members":b,"nonce":"hcsn-archive-offset-v1"}))

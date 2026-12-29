"""Self-contained local rehearsal. No remote operator records are used here."""
import ast
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

P=Path(__file__).resolve().parent
M=runpy.run_path(str(P/"check449.py"))
ck=M["ck"]


def inventory(folder):
    return {str(f.relative_to(folder)):(f.stat().st_mtime_ns,hashlib.sha256(f.read_bytes()).hexdigest())
            for f in folder.rglob("*") if f.is_file()}


def main():
    ast.parse((P/"replica449.py").read_bytes(),feature_version=(3,9))
    desc,wire,parts,report=M["fixture"]()
    for path,b in parts.items():
        if (P/path).exists():
            ck((P/path).read_bytes()==b,"distribution source")
    records={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for n in (1,2,3):
            box=root/("local-%d"%n)
            box.mkdir()
            shutil.copyfile(P/"replica449.py",box/"replica449.py")
            inputs=dict(parts)
            inputs["vector449.json"]=desc
            for path,b in inputs.items():
                with (box/path).open("xb") as f:
                    f.write(b)
            def fresh(op):
                cmd=[sys.executable,"-ISBO","replica449.py",op,str(n)]
                raw=subprocess.check_output(cmd,cwd=box)
                ck(len(raw.splitlines())==1 and len(raw)<5000,"single bounded output")
                return json.loads(raw)
            records[n,"install"]=fresh("install")
            slot=box/("slot-%d"%n)
            directory=slot/hashlib.sha256(wire).hexdigest()
            ck((slot/"ACTIVE").read_bytes()==M["identity"](wire,report,n),"actual pointer")
            ck((directory/"version.bin").read_bytes()==wire,"descriptor")
            ck(set(f.name for f in directory.iterdir())==set(parts)|{"version.bin"},"all files")
            saved=root/("removed-%d"%n)
            saved.mkdir()
            for path in inputs:
                (box/path).rename(saved/path)
            ck(set(x.name for x in box.iterdir())=={"replica449.py",slot.name},"no preloaded files")
            for name,data in parts.items():
                ck((directory/name).read_bytes()==data and
                   not (directory/name).samefile(saved/name),"separate copy")
            before=inventory(box)
            records[n,"read"]=fresh("read")
            ck(fresh("read")==records[n,"read"] and inventory(box)==before,"no mutation")
    summary=M["verify"](records,wire,report)
    print(json.dumps(dict(scope="local isolated directories only",independent_installs=3,
           cold_reads_without_input=3,unchanged_repeat_reads=3,paired_checks=summary),
           indent=2,sort_keys=True))


if __name__=="__main__":
    main()

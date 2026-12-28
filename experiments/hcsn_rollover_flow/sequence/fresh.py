"""Use a disjoint second holdout with the original training harness."""
from pathlib import Path
import ast
import json
import sys
import subprocess
import tempfile

from sequence.replicate import MODULES

D=Path(__file__).resolve().parent
NEW=("contextlib fileinput graphlib gzip locale mimetypes operator optparse "
     "pkgutil plistlib queue re/_parser shlex threading wave weakref zoneinfo/_zoneinfo").split()
SCHEDULE={"transfer":"replicate", "quote":"quote", "root":"root"}


def emit(target, task):
    assert task in SCHEDULE and len(NEW)==len(set(NEW))==len(MODULES)==17
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"emit.py"
        subprocess.run([sys.executable,"-B","-m","sequence.cuda_run",str(out),SCHEDULE[task]],check=True)
        raw=out.read_text()
    node=ast.parse(raw).body[-1].value
    old=ast.literal_eval(node.args[2])
    orig=next(ast.literal_eval(e.value) for e in ast.parse((D/"byte.py").read_text()).body
            if isinstance(e,ast.Assign) and e.targets[0].id=="FILES")
    assert old==orig[:2]+MODULES
    prior=" ".join(orig+MODULES).split()
    assert not set(NEW).intersection(prior)
    meta=json.loads((D/(task+".jsonl")).read_text().splitlines()[0])
    def once(src,a,b):
        assert src.count(a)==1,a[:32]
        return src.replace(a,b)
    raw=once(raw,repr(old),repr(orig[:2]+NEW))
    raw=once(raw,'    for names in files:',f'''    old_files={prior!r}
    earlier=[]
    for module in old_files:
        p=folder/(module+".py")
        if not p.is_file():
            p=folder/module/"__init__.py"
        earlier.append(p.read_bytes().replace(b"\\r\\n",b"\\n"))
    old_bytes=b"".join(earlier)
    for part,names in enumerate(files):''')
    raw=once(raw,"                if row not in seen:",'''                if part>=2:
                    assert row not in old_bytes
                if row not in seen:''')
    raw=once(raw,"    print(json.dumps(dict(python=",f'''    assert records[:2]=={meta["data"][:2]!r}
    print(json.dumps(dict(older_files=len(earlier),test=files[2:],python=''')
    ast.parse(raw)
    Path(target).write_text(raw)


if __name__=="__main__":
    emit(*sys.argv[1:])

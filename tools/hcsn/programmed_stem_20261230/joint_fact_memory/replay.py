"""Reproduce the sealed results in an empty temporary tree using only the read-only dependencies."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from data import *
import os,tempfile,subprocess,shutil

def execute():
    files=[]
    for row in (D/"FROZEN.sha256").read_text().splitlines():
        sig,name=row.split("  ")
        need(Path(name).name==name and sha((D/name).read_bytes())==sig)
        files.append(name)
    need(sha((D/"FROZEN.sha256").read_bytes())=="f6e624c1ac87742a12b62a6e4bd54c3002d2978c4cc30daaa4fadf5fe8a8c58a")
    source=fetch()
    need(source["sha256"]==PIN)
    with tempfile.TemporaryDirectory(dir=TEMP) as t:
        root=Path(t)
        e=root/"engine"
        w=root/"work"
        new=e/D.name
        aux=w/D.name
        new.mkdir(parents=True)
        aux.mkdir(parents=True)
        for p in (E/"action_native",E/"joint_text_attention"):
            (e/p.name).symlink_to(p,target_is_directory=True)
        for p in (W/"np",W/"deps"):
            (w/p.name).symlink_to(p,target_is_directory=True)
        (aux/ARCHIVE.name).symlink_to(ARCHIVE)
        for name in files+["FROZEN.sha256","augment.py","stress.py","clocked.cpp","audit.py"]:
            shutil.copyfile(D/name,new/name)
        def run(*argv):
            args=[sys.executable,"-IB",*argv]
            subprocess.run(args,cwd=new,check=True,env=dict(os.environ,TMPDIR=t,
                           OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1"))
        run("predict.py")
        frozen=(aux/"predictions"/"SEALED.json").read_bytes()
        need(frozen==(D/"SEALED.json").read_bytes())
        exclusive(new/"SEALED.json",frozen)
        run("score.py","--write")
        run("audit.py","--write")
        run("stress.py","--write")
        for name in ("RESULTS.json","AUDIT.json","EXTRA.json"):
            raw=(new/name).read_bytes()
            need(raw==(D/name).read_bytes())
            print(name,len(raw),sha(raw))
        for name,path in [("TIMES.json",aux/"predictions"),("KERNEL_TIMES.json",new)]:
            original=json.loads((D/name).read_bytes())
            new_values=json.loads((path/name).read_bytes())
            for a,b in ([(original[g],new_values[g]) for g in ("en","en-10k")] if name=="TIMES.json" else [(original,new_values)]):
                for key in ("commands","stories"):
                    need(a[key]==b[key])
                need(set(a["ns"])==set(b["ns"]))
                for values in b["ns"].values():need(len(values)==7 and min(values)>0)
    print("independent-process replay matched")
if __name__=="__main__":execute()

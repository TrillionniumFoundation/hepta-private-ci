"""Deterministic score from a real new local Calc instance and private temporary ODS files."""
from pathlib import Path
import os,sys,tempfile,json,shutil,hashlib
from collections import Counter
from office import private,document,require
from stock import make,JOBS,read,judge,SCENES,layout,sha
from surface import Surface
from actor import perform,Weights
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from hia_theta import _native_lerp
ARMS=("hia","direct","reset","blind")


def packed(value):return json.dumps(value,sort_keys=True,separators=(",",":")).encode()
def digest(value):return hashlib.sha256(packed(value)).hexdigest()


def run_one(app,root,scene,j,mode,seed,native):
    with tempfile.TemporaryDirectory(dir=root) as d:
        os.chdir(d)
        try:
            path=Path(d)/"current.ods"
            draft=Path(d)/"draft.ods"
            shutil.copyfile(seed,path)
            shutil.copyfile(seed,draft)
            job=JOBS[j]
            with document(app,draft) as doc:
                ui=Surface(app,doc,path,SCENES[scene][-1])
                w=Weights(native if mode=="hia" else None)
                outcome=perform(job[0],ui,w,mode)
            table=read(path)
            truth=judge(scene,job,table)
            conflict=bool(ui.competing)
            if conflict:require(ui.competing==sha(path) and ui.seal!=ui.competing,"lost concurrent edit")
            if not ui.completed:require(conflict or sha(path)==ui.seal,"unpublished change")
            names=layout(scene)[1]
            modified=any(r[names.index("rev")]!=1 for r in table[1:])
            correct=truth["correct"] and not modified and not conflict
            claim=outcome in ("complete","unchanged")
            ok=bool(claim and correct and truth["valid"])
            error=bool(claim and not ok)
            published=ui.exposed is not None
            exposure=bool(published and (not judge(scene,job,ui.exposed)["correct"] or
                               any(r[names.index("rev")]!=1 for r in ui.exposed[1:])))
            if not claim:require(truth["clean"],"dirty abort")
            activity=Counter(event[0] for event in ui.events)
            metric=dict(tasks=1,expected_change=truth["need"],eligible=truth["valid"],
                        written=int(published),wrong_exposure=int(exposure),
                        completed=int(ok),changed=int(ok and truth["need"]),
                        false_claim=int(error),stopped=int(not claim),value=int(ok)-4*int(error),
                        net_visible=int(ok)-4*(int(error)+int(exposure)),
                        conflicts=int(conflict),reverted=ui.reverted,undone=ui.cancelled,
                        staged=activity["enter"],undos=activity["undo"],edits=w.edits,
                        unwanted_transfer=int(truth["transfers"]>0),observations=activity["observe"])
            metric={k:int(v) for k,v in metric.items()}
            return metric,dict(outcome=outcome,edits=w.trace,events=ui.events,
                               table=digest(table),truth=truth),w.calls
        finally:os.chdir(root)


def run():
    lock=HERE/"LOCK.json"
    for name,h in json.loads(lock.read_bytes()).items():require(sha(HERE/name)==h,"frozen file changed")
    rows={}
    totals={a:Counter() for a in ARMS}
    bymode={a:Counter() for a in ARMS}
    sealed={a:hashlib.sha256() for a in ARMS}
    example={}
    calls=count=0
    start=Path.cwd()
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        root=Path(d)
        os.chdir(root)
        tempfile.tempdir=d
        try:
            native=_native_lerp()
            with private(root) as app:
                for scene in SCENES:
                    seed=root/(scene+".ods")
                    make(app,scene,seed)
                    groups={a:Counter() for a in ARMS}
                    for j in range(len(JOBS)):
                        correct=None
                        for arm in ARMS:
                            result,trace,n=run_one(app,root,scene,j,arm,seed,native)
                            calls+=n
                            count+=1
                            bymode[arm].update([trace["outcome"]])
                            if arm=="hia":correct=(result,trace)
                            if arm=="direct":require(correct==(result,trace),"control mismatch")
                            sealed[arm].update(packed((scene,j,trace)))
                            groups[arm].update(result)
                            totals[arm].update(result)
                            if arm=="hia" and j==0:example[scene]=trace
                    rows[scene]=groups
                    print(scene,count,file=sys.stderr,flush=True)
        finally:
            os.chdir(start)
            tempfile.tempdir=None
    return dict(version=sha(lock),count=count,calls=calls,
                seals={a:v.hexdigest() for a,v in sealed.items()},totals=totals,by_mode=bymode,groups=rows,examples=example)


if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))

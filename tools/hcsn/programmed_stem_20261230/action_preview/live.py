"""Exercise a final physical-column check in private before swapping the Calc file."""
import os,sys,shutil,tempfile,json
from pathlib import Path
from collections import Counter
from audit import audit
ROOT=Path(__file__).resolve().parent
PREV=ROOT.parent/"action_bridge"
sys.path.insert(0,str(PREV))
sys.path.insert(1,str(ROOT.parent))
from stock import read,make,SCENES,JOBS,sha,judge
from office import private,document,require
from surface import Surface,guard
from actor import perform,Weights
from hia_theta import _native_lerp


SCENARIOS=("opposite","reorder","alias","stale","after_save","wrong_semantics")
ARMS=("previous","unbound","registered","missing","opposite","late")


class Checked(Surface):
    policy=None
    reason="not_reached"
    request=None

    def commit(self):
        if self.policy=="previous":return super().commit()
        if self.issue=="stale":
            with guard():
                self.revision(self.path)
                self.competing=sha(self.path)
        if self.issue=="after" and self.policy!="late":
            # The last writer belongs to our publishing function. Move it before verification.
            self.revision(self.hidden)
        with guard():
            if sha(self.path)!=self.seal:
                self.events.append(("conflict",))
                self.reason="conflict"
                return False
            stamp=sha(self.hidden)
            result=audit(self.request,self.before,read(self.hidden),self.policy)
            self.reason=result
            self.events.append(("final_check",result))
            if result!="ok" or sha(self.hidden)!=stamp:return False
            shutil.copyfile(self.path,Path.cwd()/"original.ods")
            os.replace(self.hidden,self.path)
            self.completed=1
            self.events.append(("replace",))
            if self.issue=="after" and self.policy=="late":
                self.revision(self.path)
            self.written=sha(self.path)
            self.exposed=read(self.path)
        return True


def actual(app,folder,scene,job,mode,native,template):
    with tempfile.TemporaryDirectory(dir=folder) as d:
        os.chdir(d)
        try:
            path=Path(d)/"current.ods"
            shadow=Path(d)/"draft.ods"
            shutil.copyfile(template,path)
            shutil.copyfile(template,shadow)
            w=Weights(native)
            with document(app,shadow) as doc:
                view=Checked(app,doc,path,SCENES[scene][-1])
                view.policy=mode
                view.request=job[0]
                status=perform(job[0],view,w,"hia")
            final=read(path)
            label=judge(scene,job,final)
            if view.competing is not None:
                require(view.competing==sha(path) and view.competing!=view.seal,"lost concurrent version")
            elif not view.completed or view.reverted:require(sha(path)==view.seal,"unwanted write")
            if status.startswith("stop/"):require(label["clean"],"dirty stop")
            def exact(table):
                j=table[0].index("Version" if "Version" in table[0] else "Revision")
                return all(r[j]==1 for r in table[1:]) and judge(scene,job,table)["correct"]
            declared=status in ("complete","unchanged")
            hit=int(declared and label["valid"] and exact(final))
            miss=int(declared)-hit
            exposed=int(view.exposed is not None and not exact(view.exposed))
            events=Counter(e[0] for e in view.events)
            score=Counter(tasks=1,completed=hit,changed=int(hit and label["need"]),false_claim=miss,
                          written=view.completed,stopped=int(not declared),wrong_exposure=exposed,
                          reverted=view.reverted,conflicts=int(view.competing is not None),
                          undos=events["undo"],staged=events["enter"],edits=w.edits,
                          value=hit-4*miss,net_visible=hit-4*miss-4*exposed)
            # Old host returns a generic commit rejection for any unsuccessful commit.
            # Store our independent final-check reason instead of counting all rejections as conflicts.
            return score,view.reason,w.calls
        finally:os.chdir(folder)


def run():
    for k,h in json.loads((ROOT/"LOCK.json").read_bytes()).items():
        require(sha(ROOT/k)==h,"code drift")
    previous=json.loads((PREV/"RESULTS.json").read_bytes())
    start=Path.cwd()
    group={}
    total={name:Counter() for name in ARMS}
    gates={name:Counter() for name in ARMS}
    native_calls=0
    with tempfile.TemporaryDirectory(dir=ROOT) as p:
        base=Path(p)
        os.chdir(base)
        tempfile.tempdir=p
        try:
            lerp=_native_lerp()
            with private(base) as app:
                for scene in SCENARIOS:
                    seed=base/(scene+".ods")
                    make(app,scene,seed)
                    piece={name:Counter() for name in ARMS}
                    for j,job in enumerate(JOBS):
                        for arm in ARMS:
                            scores,reason,used=actual(app,base,scene,job,arm,lerp,seed)
                            piece[arm].update(scores)
                            total[arm].update(scores)
                            gates[arm][reason]+=1
                            native_calls+=used
                    for k,v in piece["previous"].items():
                        require(v==previous["groups"][scene]["hia"][k],"prior changed")
                    group[scene]=piece
                    print(scene,flush=True,file=sys.stderr)
        finally:
            os.chdir(start)
            tempfile.tempdir=None
    return dict(version=sha(ROOT/"LOCK.json"),kind="calc",native_calls=native_calls,
                groups=group,total=total,reasons=gates)


if __name__=="__main__":print(json.dumps(run(),sort_keys=True,separators=(",",":")))

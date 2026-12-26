"""Independent C replay, paired editing cost, action-level and priced comparisons."""
from hashlib import sha256
import json
from pathlib import Path
import struct
from subprocess import run as call
import sys
import tempfile
import time

import numpy as np

import correction_fit as h
from correction_fit import check,p,task,text
from projection_native import compile_worker

HERE = Path(__file__).resolve().parent
PIN = "7c2dba3b169aa6bd8718211e10dc80061652357cf21a78092b2149efdf81d6b6"


def restore(root):
    raw = (HERE/"correction_lock.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN,"selection record")
    chosen = json.loads(raw)
    e = h.Engine(root)
    a,z = e.inputs()
    check(p.digest(e.w)==chosen["original"] and not chosen["test"],"base")
    models = {"original":(np.zeros_like(e.w),0)}
    for name,rows in chosen["table"].items():
        key = rows["best"]
        lock = rows["candidates"][key]
        patch = h.fit(e,a,z,name,key)
        check(p.digest(e.w+e.materialize(patch))==lock["matrix"] and
              p.digest(patch.astype("<f4"))==lock["proposal"],"selection drift")
        models[name] = patch,lock["selected"]["cut"]
    return e,a,z,models,chosen


def native(tmp,e,rows,proposal):
    blob = bytearray(proposal.astype("<f4").tobytes())
    blob.extend(struct.pack("<i",len(rows)))
    for row in rows:
        ids = e.token.encode(row.text)
        blob.extend(struct.pack("<%di"%(len(ids)+1),len(ids),*ids))
    job = call(["./verify"],cwd=tmp,input=bytes(blob),capture_output=True,check=True,timeout=90)
    check(not job.stderr,"diagnostics")
    return np.frombuffer(job.stdout,dtype="<f4").reshape(len(rows),512)


def fit_clock(e,chosen):
    keys = tuple(h.GRIDS)
    rows = {k:[] for k in keys}
    common = []
    def start():
        return time.perf_counter_ns(),time.process_time_ns()
    def diff(s):
        return [time.perf_counter_ns()-s[0],time.process_time_ns()-s[1]]
    for tick in range(5):
        t = start()
        a,z = e.inputs()
        common.append(diff(t))
        for key in keys[tick%3:]+keys[:tick%3]:
            lock = chosen["table"][key]
            t = start()
            patch = h.fit(e,a,z,key,lock["best"])
            written = e.w+e.materialize(patch)
            rows[key].append(diff(t))
            check(p.digest(written)==lock["candidates"][lock["best"]]["matrix"],"repeat")
    summary = {key:dict(edit_ns=int(np.median([x[0] for x in repeated])),
                        end_to_end_ns=int(np.median([u[0]+v[0] for u,v in zip(repeated,common)])))
               for key,repeated in rows.items()}
    return dict(shared_ns=common,per_method_ns=rows,summary=summary)


def quality(rows,choice):
    labels = [r.teacher for r in rows]
    check(len(labels)==len(choice) and set(labels)=={0,1,2},"labels")
    return {str(k):task.show(labels,choice,k) for k in task.PHASES}


def panel(e,batch,rows,delta,cut):
    logits = batch.logits(delta,e.u)
    top,choices = h.live(logits,e.labels,cut)
    raw = (top[:,None]==e.labels)
    y = [r.teacher for r in rows]
    matrix = np.zeros((3,4),int)
    for label,k in zip(y,np.where(raw.any(axis=1),raw.argmax(1),3)):
        matrix[label,k] += 1
    return dict(legal=int(raw.sum()),correct=int((top==batch.y).sum()),matrix=matrix.tolist(),
                accepted=int(np.sum(choices!=2)),score=quality(rows,choices))


def run(root):
    e,a,z,models,locked = restore(root)
    old = p.language(e.model,e.token,h.reading.TRANSFER)
    prompts = {k:text.examples("test",(k,)) for k in text.ALL}
    blocks = {k:e.examples(rows) for k,rows in prompts.items()}
    rows = prompts["air"]
    base = dict(unknown=quality(rows,[2]*len(rows)),first=quality(rows,[v.order for v in rows]),
                explicit=quality(rows,[v.teacher for v in rows]))
    out = {}
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        compile_worker(root,tmp)
        for key,(patch,cut) in models.items():
            d = e.materialize(patch)
            replay = native(tmp,e,rows,patch)
            reference = blocks["air"].logits(d,e.u)
            ctop,cact = h.live(replay,e.labels,cut)
            top,act = h.live(reference,e.labels,cut)
            score = p.movement(old,e.u,d)
            out[key] = dict(matrix=p.digest(e.w+d),cut=cut,transfer=score,
                 protection=p.movement(z,e.u,d),
                 passes_old=h.loss(score)==0 and h.loss(p.movement(z,e.u,d))==0,
                 c=dict(top_diff=int(np.sum(ctop!=top)),action_diff=int(np.sum(cact!=act)),
                        maximum=float(np.abs(replay-reference).max())),
                 domains={k:panel(e,blocks[k],v,d,cut) for k,v in prompts.items()})
    return dict(controls=base,models=out,selection=PIN,clock=fit_clock(e,locked),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))

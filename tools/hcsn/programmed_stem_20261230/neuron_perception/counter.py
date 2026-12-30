"""Post-design negative controls on pixel layout. Original model and role logs remain unchanged."""
from pathlib import Path
import tempfile,argparse,json
import encoder as E
import paths
import pipeline as P
import ensemble_check as C
from calendar_form.contract import canonical,require,envelope
S=E.S
ROOT=E.ROOT


def permutation():
    # Reverse the eight known locations in every reveal group. Stage and intensity histogram survive.
    index=[0]*64
    for group in S.order(S.OPT):
        for i,j in zip(group,reversed(group),strict=True):
            index[i]=j
    require(sorted(index)==list(range(64)) and all(i!=j for i,j in enumerate(index)))
    return index


def prepare(home):
    rows=S.features(S.OPT,home)
    idx=permutation()
    alternatives=[]
    for r in rows:
        perm=bytes(r[i] for i in idx)
        require(all(sorted(r[j] for j in group)==sorted(perm[j] for j in group) for group in S.order(S.OPT)))
        alternatives.append(perm)
    return {'reverse':alternatives,'black':[bytes(64)]*len(rows)}


def run(home,exe,here,write=False):
    lock=E.lock()
    negatives=prepare(home)
    snapshots={}
    for name,items in negatives.items():
        payload=b''.join(P.prefixes(row) for row in items)
        result=P.call(exe,here,-1,payload)
        snapshots[name]=dict(raw=S.h(payload),network=S.h(canonical(result)))
        print(name,snapshots[name],flush=True)
    proof=envelope(external_actions=0,formal_ticks=0,lock=lock,method=S.h(Path(__file__).read_bytes()),receipts=snapshots)
    E.prior.save('CONTROLS',proof,write,ROOT)


def verify(home,write=False):
    lock=E.lock()
    pred=json.loads((ROOT/'PREDICTIONS.json').read_bytes())
    raw=(ROOT/'CONTROLS.json').read_bytes()
    control=json.loads(raw)
    require(control['lock']==pred['lock']==lock and control['method']==S.h(Path(__file__).read_bytes()))
    scores={}
    for name,items in prepare(home).items():
        vectors={}
        plans=[]
        for row in items:
            if row not in vectors:
                vectors[row]=C.reference(row)
            plans.append(vectors[row])
        bulk={k:pred[k] for k in ('weights','bundle','storage')}
        bulk['data']=sum(plans,[])
        require(control['receipts'][name]['network']==S.h(canonical(bulk)))
        require(control['receipts'][name]['raw']==S.h(b''.join(P.prefixes(row) for row in items)))
        answers=[C.classify(plan,7) for plan in plans]
        truth=C.OLD_SCORE.labels(S.OPT,home)
        scores[name]=C.metrics([dict(votes=d,reason=g,truth=t) for (d,g),t in zip(answers,truth,strict=True)])['methods']
    summary=envelope(external_actions=0,formal_ticks=0,proof=S.h(raw),results=scores)
    E.prior.save('CONTROL_RESULT',summary,write,ROOT)
    print(scores)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path)
    p.add_argument('--data',required=True,type=Path)
    a=p.parse_args()
    if a.source:
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            here=Path(folder)
            paths.prepare(here,a.source)
            run(a.data,paths.compile_native(here),here)
    verify(a.data)

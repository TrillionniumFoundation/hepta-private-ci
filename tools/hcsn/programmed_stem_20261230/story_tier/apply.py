"""Produce operation/answer pairs from text-only inputs, then independently compare to the sealed run."""
import json,sys,subprocess
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'story_math'),str(D.parent)]
from roles import Roles
from head import OPS
from split import h,pack

def run(inputs,scores,receipt):
    original=(D.parent/'story_math/execute.mjs').read_text()
    assert original[original.index('const ge='):original.index('const all=')] in (D/'consume.mjs').read_text()
    assert h(inputs.read_bytes())==json.loads((D.parent/'story_math/INPUTS.json').read_bytes())['panels']['hold']['sha']
    assert h(scores.read_bytes())==receipt['scores'] and receipt['live']['pass']
    v=np.fromfile(scores,dtype='<f4').reshape(11,128,23)
    roles=Roles()
    ix=set()
    commands=[];calls=0
    for body,q in json.loads(inputs.read_bytes()):
        cue=roles.choose(body,q,False,True)
        cmd=[]
        if cue.pair:
            i,j=cue.row,cue.col
            ix.add((i,j))
            calls+=1
            z=v[i,j,:5]
            assert np.isfinite(z).all() and min(abs(z))>=.9 and (z>0).sum()==1
            op=OPS[int(z.argmax())]
            if op!='stop':cmd=[op,*cue.pair]
        commands.append(cmd)
    req=dict(commands=commands,digest=receipt['scores'])
    r=json.loads(subprocess.check_output(['node',str(D/'consume.mjs'),str(scores)],input=pack(req)))
    pairs=list(zip(commands,r.pop('answers'),strict=True))
    assert len(pairs)==745
    summary=dict(size=receipt['size'],scores=receipt['scores'],pairs=h(pack(pairs)),
        n=len(pairs),roles=calls,distinct_roles=len(ix),proposals=sum(bool(x) for x in commands),
        answers=sum(y is not None for x,y in pairs),native=roles.calls,digits=r)
    return summary,pairs

def compare(summary,pairs,sealed):
    assert h(sealed.read_bytes())==json.loads((D.parent/'story_math/HELD.json').read_bytes())['sealed']
    ref=[(x['guard']['command'],x['guard']['answer']) for x in json.loads(sealed.read_bytes())['events']]
    diffs=[sum(x[i]!=y[i] for x,y in zip(pairs,ref,strict=True)) for i in range(2)]
    summary.update(changed_commands=diffs[0],changed_answers=diffs[1],exact=pairs==ref)
    print(json.dumps(summary,sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    a,b,c,d=map(Path,sys.argv[1:])
    summary,pairs=run(a,b,json.loads(c.read_bytes()))
    compare(summary,pairs,d)

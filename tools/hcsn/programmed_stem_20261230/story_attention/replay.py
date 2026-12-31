"""Three identical source/query domains and one unchanged end-to-end application. No answers embedded."""
import json,sys,tempfile
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import model
from controls import events,Hcsn,Table,sha,need,tier
import apply

def run(inputs,sealed):
    x=events()
    attention=model.load()
    table=Table(tier.oracle())
    hcsn=Hcsn()
    outputs={'transformer':attention(x),'hcsn_active':hcsn.physical(x),'direct':table.forward(x)}
    data={}
    # Original execution builds its question and answer stream without a reference file.
    with tempfile.TemporaryDirectory(dir=D) as folder:
        for key,v in outputs.items():
            v=v.reshape(11,128,23)
            live=tier.check(v)
            need(live['pass'] and v.dtype==model.DT)
            p=Path(folder)/key
            p.write_bytes(v.tobytes())
            receipt=dict(size=key,live=live,scores=sha(v.tobytes()))
            summary,pairs=apply.run(inputs,p,receipt)
            data[key]=(summary,pairs)
    # Only now load the sealed reference, preserving command and answer order.
    original=json.loads((D.parent/'story_math/HELD.json').read_bytes())['sealed']
    need(sha(sealed.read_bytes())==original)
    saved=json.loads(sealed.read_bytes())
    old=[(e['guard']['command'],e['guard']['answer']) for e in saved['events']]
    previous=json.loads((D.parent/'story_tier/TASK_05.json').read_bytes())
    inherited=json.loads((D.parent/'story_math/RESULT.json').read_bytes())
    need(inherited['sealed']==original)
    result={}
    for k,(r,pairs) in data.items():
        a,b=[sum(x[i]!=y[i] for x,y in zip(pairs,old,strict=True)) for i in (0,1)]
        r.update(changed_commands=a,changed_answers=b,exact=pairs==old)
        need(a==b==0 and len(pairs)==745)
        need(all(r[key]==value for key,value in previous.items() if key not in ('scores','size')))
        result[k]=r
    return dict(input=sha(inputs.read_bytes()),sealed=original,replays=result,
                transferred_totals=inherited['totals']['guard'],label_rescoring=False)

if __name__=='__main__':
    need(len(sys.argv)==3 and __debug__)
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))

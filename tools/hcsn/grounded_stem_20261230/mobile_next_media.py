"""Supplemental replay of already-decoded Android receipts. No new device or media authority."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
from mobile_next_runtime import check,offline
from mobile_next_model import sources,canonical,digest
from mobile_next_proof import compare

PINS={
    'organ_out_emit.py':'0f44c29ede4283e1fa391ede36decf661c9fada3856e4c66fa31768b7416efca',
    'organ_out_read.py':'4131366c881012f52a51b0c5a77fb74b51532d99ec2d7471fd41875834b4f49d',
    'organ_out_voice.py':'8c38975533bbb35c0b830af7ce221adf7bffa7ff2451b16c4fcf90bdf00dea3a',
    'organ_out_trial.py':'5d7d2d6482abab0048733327342291e730bef6920fe120a245773581b907c1fb',
}


def replay(result,repo,media,tts,dev=False):
    offline()
    data=json.loads(result.read_bytes())
    if dev:
        check(data['dev'] and data['seed']==8301 and len(data['plans'])==5,'dev input')
    else:
        compare(data)
    cell,_,_=sources(repo.resolve())
    for n,pin in PINS.items():
        check(digest((media/n).read_bytes())==pin,'media dependency')
    sys.path.insert(0,str(media.resolve()))
    os.environ['ORGAN_OUT_TTS']=str(tts.resolve())
    import organ_out_trial as output
    import PIL
    output.dependencies(repo.resolve())
    guard=cell.Budget()
    counters=Counter()
    chains=[]

    def denied(name,fn):
        try:
            fn()
        except ValueError:
            counters[name]+=1
            return
        raise ValueError('unexpected acceptance '+name)

    for plan in data['plans']:
        if plan.get('stopped'):
            continue
        check(plan['completed'],'unfinished plan')
        ledger=output.rx.Ledger()
        balance=output.ALLOWANCE
        messages=[]
        prior=None
        for label in ('receipt','withdrawn'):
            state=tuple(plan[label]['state'])
            bundle=output.tx.render(state)
            denied('missing',lambda:output.tx.release({k:v for k,v in bundle.items() if k!='audio'},balance,guard))
            transmitted,balance=output.tx.release(bundle,balance,guard)
            if prior is not None:
                mixed=dict(transmitted,audio=prior['audio'])
                denied('mixed',lambda:ledger.accept(mixed,state))
            check(ledger.accept(transmitted,state)==state,'wrong media interpretation')
            denied('replay',lambda:ledger.accept(transmitted,state))
            messages.append(dict(state=state,hashes={k:digest(v) for k,v in bundle.items()},
                                 sizes={k:len(v) for k,v in bundle.items()},balance=balance))
            prior=transmitted
        chains.append(dict(case=plan['case'],mode=plan['mode'],receipt_chain=plan['chain'],
                           media=digest(canonical(messages)),balance=balance))
        print('linked',plan['case'],plan['mode'],file=sys.stderr,flush=True)
    n=2 if dev else 12
    check(len(chains)==n and guard.calls==2*n and guard.traps==0 and
          counters==Counter(missing=2*n,mixed=n,replay=2*n),'multichannel transcript')
    return dict(schema='hepta.android34.posthoc.v1',dev=dev,pillow=PIL.__version__,
                source=digest(result.read_bytes()),chains=chains,states=2*n,hia_calls=guard.calls,
                hia_traps=guard.traps,refusals=dict(counters),renderings=8*n)


if __name__=='__main__':
    check(len(sys.argv) in (5,6) and (len(sys.argv)==5 or sys.argv[5]=='--dev'),'invocation')
    print(json.dumps(replay(*(Path(k) for k in sys.argv[1:5]),dev=len(sys.argv)==6),sort_keys=True))

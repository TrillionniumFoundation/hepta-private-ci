"""Cover the whole input alphabet with synthetic, causal dialogue prefixes, no labels."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_load import serve,bind,answer,route,need,h
from meta_physical import event_checks

def prompt(i):
    n=(1,2,5,8)[i//2%4]
    history=[]
    for _ in range(n-1):
        history.extend([['customer','I need a room.'],['agent','Please continue.']])
    text='My pleasure. ' if i&16 else ''
    if i&8:
        text+='Anything else'+('?' if i&1 else '.')
    else:
        text+='Your ticket is confirmed.' if i&1 else 'I see.'
    return history+[['customer','Thanks.' if i&32 else 'Room for two.'],['agent',text]]

def audit(path):
    cases=[prompt(i) for i in range(64)]
    need([route(t) for t in cases]==list(range(64)),'coverage')
    fails=0
    for k in [[],None,[['agent','']], [['customer','A']], [['unknown','hello']],
            [['agent','a',1]], [['agent',True]], [['agent','a'*8193]], [['agent','x']]*513]:
        try:
            route(k)
        except ValueError:
            fails+=1
    need(fails==9,'controls')
    bank=bind(path)
    q,picks=serve(bank)
    docs=[answer(q,picks,t) for t in cases]
    raw,err,_=h.read(bank)
    prior=event_checks(raw)
    need(prior==h.frozen('meta_physical.json')['events'],'draft')
    # Open the reference vectors only after the physical read and all predictions.
    expected=h.frozen('star_vectors.json')['full']['adaptive']
    need([d['q32'] for d in docs]==expected,'predictions')
    need(h.frozen('star_bank.json')['forecasts'][-1]['picks']==picks,'actions')
    case=[[[*t] for t in cases[i]] for i in [0,1,8,9,50]]
    samples=[answer(q,picks,hist) for hist in case]
    return dict(cases=len(docs),size=path.stat().st_size,pin=bank.digest(),invalid=fails,old_error=err,
                prior=prior,picks=picks,samples=samples,probabilities=len(q)*2,device_actions=0)

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True))

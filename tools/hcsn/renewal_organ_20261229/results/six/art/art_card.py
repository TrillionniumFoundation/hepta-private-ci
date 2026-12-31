"""Compact fixed receipt. Independent recomputation of categorical outcomes only."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from art_diag import sources,summary,check,sha,groups
from art_choice import WIN
from art_voice import render
import synth
EXP=((1,3,7,15,16,23,31),(39,71,103,119,231,247),(87,327,343,583,599))
def simple(r,detail=False):
    d={}
    for n in ('hdiff','ediff'):
        x=r[n]
        pairs=[x['full'],x['action'],x['slots']]
        if detail:pairs.append(x['delta'])
        d[n]=pairs
    return d
def write(base,folder,precomputed=False):
    a=groups()
    model=sources(base)
    D0=json.loads((folder/'art_selected.json').read_bytes())
    D1=json.loads((folder/'art_results.json').read_bytes())
    rec=dict(trial_addresses=sha(json.dumps(a,separators=(',',':')).encode()),best=WIN,scores=D0['scores'],
             selection={m:simple(r)for m,r in D0['results'].items()},
             confirm={m:simple(r,m==str(WIN))for m,r in D1['confirmed'].items()},controls=D1['controls'])
    rec['discover']={}
    baseline,_=summary(model,a[0],lambda y,v:synth.render(y,v)[0])
    check(baseline['sha']=='4ce4ac6d8a03496412e50b6badd34c08b7b7ada4b2991162ca7b473c486e341d','old wave')
    rec['discover'][-1]=simple(baseline)
    for group in EXP:
        for m in group:
            if precomputed:
                r=json.loads((folder/f'art_eval0_{m}.json').read_bytes())
            else:
                r,_=summary(model,a[0],lambda y,v:render(y,v,mask=m)[0])
            rec['discover'][m]=simple(r)
    pair=None
    for m in (16,WIN+16):
        r,p=summary(model,a[2],lambda y,v:render(y,v,mask=m)[0],pair)
        old=D1['confirmed'][str(m)]
        check(r['sha']==old['sha'] and simple(r)==simple(old),'equal rerun')
        pair=p
    rec['confirm_equal_pair']=simple(r,True)
    rec['natural_failures']={n:D1['confirmed'][str(WIN)][n]['confusions']for n in ('hdiff','ediff')}
    rec['locks']={n:sha((folder/n).read_bytes())for n in ('art_freeze.json','art_selected.json','art_results.json')}
    rec['edits']={n:sha((HERE/n).read_bytes())for n in ('art_voice.py','art_choice.py')}
    body=(json.dumps(rec,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    (folder/'art_card.json').write_bytes(body)
    return len(body),sha(body),rec['confirm_equal_pair']
if __name__=='__main__':print(write(Path(sys.argv[1]),Path(sys.argv[2])))

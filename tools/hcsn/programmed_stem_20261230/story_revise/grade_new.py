"""Apply a frozen answer grammar only to a previously sealed prediction stream."""
from decimal import Decimal
from pathlib import Path
from collections import Counter
import re,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from transfer import D,h,pack,rows,text,panels,capture
NUM=r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
LABEL=re.compile(r'\s*('+NUM+r')\s*(?:\([^()]+\))?\s*\.?\s*')
def answer(x):
    z=LABEL.fullmatch(x)
    return Decimal(z[1].replace(',','')) if z else None
def state(a,y):
    if a is None:return '-'
    return 'Y' if y is not None and Decimal(a)==y else 'X'
def stats(z):
    return dict(right=z['Y'],wrong=z['X'],silent=z['-'],n=sum(z.values()),utility=z['Y']-4*z['X'])
def grade(groups,labels,events):
    def sample(ids):
        count={};flows={}
        for k,items in events.items():
            c=Counter();z=Counter()
            for i in ids:
                y=labels[i]
                a=state(items[i][1],y)
                p=state(events['parent'][i][1],y)
                c[a]+=1;z[p+a]+=1
            count[k]=stats(c);flows[k]=dict(z)
        p=count['parent'];r=count['two']
        valid=r['utility']>max(0,p['utility']) and r['right']>=p['right'] and r['wrong']<=p['wrong']
        return dict(scores=count,vs_parent=flows,pass_main=valid,unparsed=sum(labels[i] is None for i in ids))
    out={}
    for k in ['all','far','near','same','readable','unparsed']:
        ids=[i for i,g in enumerate(groups) if k=='all' or g==k or (k=='readable' and labels[i] is not None)
              or (k=='unparsed' and labels[i] is None)]
        out[k]=sample(ids)
    out['qualifies']=out['all']['pass_main'] and out['far']['pass_main']
    return out
def main(raw,original,pred):
    lock=json.loads((D/'SEALED.json').read_bytes())
    assert h(pred.read_bytes())==lock['sealed']
    data=json.loads(pred.read_bytes());events=data['events']
    assert data['report']=={k:v for k,v in lock.items() if k!='sealed'}
    xs=text(raw)
    assert h(pack(xs))==lock['inputs']
    split=panels(capture(original),xs)
    assert h(pack(split))==json.loads((D/'INPUTS.json').read_bytes())['split']
    assert set(events)=={'two','one','best','parent'}
    for k,arr in events.items():
        assert len(arr)==len(xs) and h(pack(arr))==lock['arms'][k]['hash']
    labels=[answer(x.findtext('Answer','')) for x in rows(raw)]
    out=grade(split,labels,events)
    out['sealed']=lock['sealed']
    print(json.dumps(out,indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))

"""Independent, aggregate-only comparison for frozen four-event receipt."""
from pathlib import Path
import json,sys,hashlib
BASE=Path(__file__).resolve().parents[3]/'research/hcsn_spoken_digits_20261229'
SIZES=['0.1B','0.5B','1B']
CONTROLS=['original','raw','smooth','nearest','dtw']


def fixed(path,digest):
    b=path.read_bytes()
    if hashlib.sha256(b).hexdigest()!=digest:
        raise ValueError('unexpected evidence')
    return json.loads(b)


def compare(root):
    inputs=fixed(BASE/'INDEX.json','1da883117f95638842dca1caa372c1ec0e9cf50bcf386daa9a9b3c69e999fba3')
    old=fixed(BASE/'PREDICTIONS.json','2d7964ab4de181599bed5f6f2902ef481295799d6ddb92b91f70a03cc52610d5')
    cases=[(p.split('_')[1],int(p[0])) for p,n,d in inputs['rows']]
    groups=sorted({s for s,i in cases})
    order=[]
    for s in groups:
        for i in range(10):
            order+=[j for j,k in enumerate(cases) if k==(s,i)][-6:]
    if old['order']!=order or len(order)!=360:
        raise ValueError('split')
    truth=[cases[j][1] for j in order]
    results=dict(old['predictions'])
    meta=json.loads((root/'NATIVE.json').read_bytes())
    for tag in SIZES:
        obj=fixed(root/tag/'outputs.json',meta['models'][tag]['outputs'])
        if sorted(obj)!=['add','cumulative','direct','reset']:
            raise ValueError('incomplete')
        results.update({tag+'/'+k:v for k,v in obj.items()})
    correct={}
    counts={}
    for k,v in results.items():
        if len(v)!=360 or not all(type(i)==int and 0<=i<=10 for i in v):
            raise ValueError('out of bounds')
        ok=[int(a==b) for a,b in zip(v,truth)]
        counts[k]=dict(same=sum(ok[:240]),cross=sum(ok[240:]),abstain=v.count(10),
            speakers=[sum(ok[j:j+60]) for j in range(0,360,60)])
        correct[k]=ok

    def delta(a,b):
        v=[x-y for x,y in zip(correct[a],correct[b])]
        groups=[sum(v[j:j+60]) for j in range(0,360,60)]
        return dict(same=sum(v[:240]),cross=sum(v[240:]),speakers=groups,won=v[240:].count(1),
            lost=v[240:].count(-1),different=sum(x!=y for x,y in zip(results[a],results[b])),
            passed=sum(v[:240])>=-2 and sum(v[240:])>=3 and min(groups[4:])>=0)

    gates={}
    for i,sz in enumerate(SIZES):
        a=sz+'/cumulative'
        state=[sz,sz+'/reset',sz+'/direct',sz+'/add']
        sizes=[tag+'/cumulative' for tag in SIZES[:i]]
        enough=min(counts[a]['speakers'][4:])>=30
        c={name:delta(a,name) for name in state+sizes+CONTROLS}
        def all_pass(keys):
            return enough and all(c[k]['passed'] for k in keys)
        gates[sz]=dict(level=enough,state=all_pass(state),acoustic=all_pass(CONTROLS),
            expansion=all_pass(sizes) if i else None,all_required=all_pass(c),comparisons=c)
    return dict(sizes=SIZES,speaker_counts_per_group=60,established_new_blind_set=False,
        counts=counts,gates=gates)


if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1])),indent=2,sort_keys=True))

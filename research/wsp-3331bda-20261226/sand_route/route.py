"""SAND replay over previously sealed, strict one-digit generation receipts."""
from pathlib import Path
from hashlib import sha256
from itertools import product
from collections import Counter
from types import SimpleNamespace
import json,sys,ast
PINS={'tasks.py':'9408207c6412f3cc4d507431cf1b6bb4e2fb1ab59e041e43abc3f89791680682',
      'driver.py':'631084410ad510bed0fcebae8635b1edb0a7bd996b1f80eb54e8a4f25114ccc0',
      'probe.py':'4dabebc97f5c99f9f54f30deed575ab365ccf016eca5dda243625a4dd9c9995d'}
PAIR='0e4a8693613c2b36c803b6971b811cfe28ab70a1fa3550f0d588c8cd5574ad3f'
REPORT='8ac4c9606ffe2ce6d2d2ceaad1e7a8ef1d479bda4009bf4e05c0f77f8435326f'
sha=lambda b:sha256(b).hexdigest()
pack=lambda d:json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def extract(root):
    p=root/'src/sand_steer/_research/scripts'
    a=(p/'branch_compare/bc_core.py').read_text().split('def d_reference(',1)[1].split('def make_record(',1)[0].split('\n# -----')[0]
    b=(p/'sand_models/sm_core.py').read_text().split('def sand_res(',1)[1].split('\ndef oracle_res(',1)[0]
    s='def d_reference('+a.rstrip()+'\n\ndef sand_res('+b.rstrip()+'\n'
    assert sha(s.encode())==PAIR
    return s.encode()

def reference(data):
    assert sha(data)==PAIR
    mo=ast.parse(data)
    assert [node.name for node in mo.body]==['d_reference','sand_res']
    safe=dict(__builtins__=dict(int=int,dict=dict,bool=bool,min=min,max=max))
    exec(compile(mo,'public_two_functions','exec'),safe)
    safe['B']=SimpleNamespace(d_reference=safe['d_reference'])
    return safe['sand_res']

def load(root):
    for p,h in PINS.items():assert sha((root/p).read_bytes())==h
    sys.path.insert(0,str(root.resolve()))
    import tasks
    assert Path(tasks.__file__).resolve()==(root/'tasks.py').resolve()
    q=tasks.probes()
    out=root/'generation'
    t=(out/'report-extra.json').read_bytes()
    assert sha(t)==REPORT
    doc=json.loads(t)
    config=(out/'config.json').read_bytes()
    assert json.loads(config)==doc['config']
    assert doc['config']['meta']['tasks']==tasks.digest(q)
    checked={}
    for job,meta in doc['jobs'].items():
        u=(out/(job+'.json')).read_bytes()
        assert sha(u)==meta['file']
        d=json.loads(u)
        assert d['inputs']==sha(config) and d['restored'] and d['base_verified'] and not d['activation']
        for name,h in d['records']:
            assert name not in checked and Path(name).name==name
            b=(out/name).read_bytes()
            assert sha(b)==h
            v=json.loads(b)
            assert sha(pack(v['body']))==v['digest']
            checked[name]=v['body']
    assert len(checked)==96
    z={};ins={}
    for arm,phase in product(('base','both','lower','upper'),('off','on')):
        key=(arm,phase)
        z[key]=[]
        for j in range(0,40,5):
            d=checked[f'{arm}-{phase}-{j:02d}.json']
            m=d['context']
            assert (m['arm'],m['phase'],m['j'],m['config'])==(arm,phase,j,sha(config))
            u=d['result']
            assert ins.setdefault((phase,j),u['inputs'])==u['inputs']
            assert len(u['ids'])==5
            z[key]+=u['ids']
    return q,z

def parse(ids,gold,on,cap):
    z=ids[:cap]
    # This particular frozen run only produced one-token digit + EOS or
    # 128 uninterrupted reasoning tokens. Reject other shapes.
    if on:
        assert len(z)==cap and 248069 not in z and not set(z)&{248044,248046}
        pred=None
    else:
        assert len(z)==2 and z[1] in (248044,248046) and 15<=z[0]<=24
        pred=str(z[0]-15)
    return dict(n_gen=len(z),pred=pred,correct=pred==gold,cap_hit=on,think_closed=not on)
def derive(x,y,z):
    a,b,c=(r['n_gen'] for r in (x,y,z))
    fired=x['pred'] is None or x['pred']!=y['pred']
    v=z if fired else x
    late=0 if not fired else c
    return dict(correct=v['correct'],cap_hit=v.get('cap_hit',False),loop=v.get('loop',False),
                fired=fired,tokens=a+b+late,steps=max(a,b)+late,
                tokens_par=a+b+(c if fired else min(c,max(a,b))),steps_par=max(a,b,late))
def fixtures(ref):
    count=0
    for x,y,t,a,b,c,bad,loop in product([None,'','0','1'],[None,'','0','1'],['0','1'],[2,9],[1,3],[1,4,20],[False,True],[False,True]):
        r=[dict(n_gen=n,pred=p,correct=p=='0',loop=loop,cap_hit=bad) for n,p in zip([a,b,c],[x,y,t])]
        assert derive(*r)==ref(*r)
        count+=1
    return count
def measure(q,z,arm,cap,ref):
    all_rows=[];tot=Counter();counters={}
    for j,r in enumerate(q):
        x,y,o=[parse(z[a,p][j],r['target'],p=='on',cap) for a,p in [('base','off'),(arm,'off'),(arm,'on')]]
        d=derive(x,y,o)
        assert d==ref(x,y,o)
        f=d['fired']
        guard=f and (o['cap_hit'] or o.get('think_closed') is False)
        t=dict(items=1,off=int(x['correct']),draft=int(y['correct']),on=int(o['correct']),
               fires=int(f),agreement_wrong=int(not f and not x['correct']),
               lost_base=int(f and x['correct']),eligible_gain=int(f and not x['correct']),
               fallback_hit=int(f and o['correct']),floor=int(not f and x['correct']),
               ceiling=int(f or x['correct']),guarded=int(x['correct'] if guard else d['correct']),
               guarded_calls=int(guard),correct=int(d['correct']),base_tokens=x['n_gen'],
               **{k:d[k] for k in ['tokens','tokens_par','steps','steps_par']})
        counters.setdefault(r['kind'],Counter()).update(t)
        tot.update(t)
        all_rows.append(t)
    assert tot['correct']==tot['floor']+tot['fallback_hit']
    assert tot['ceiling']==40-tot['agreement_wrong'] and tot['ceiling']==tot['off']+tot['eligible_gain']
    assert tot['fires']==tot['lost_base']+tot['eligible_gain']
    return dict(arm=arm,cap=cap,raw_digest=sha(pack(all_rows)),counts=tot,by_type=counters)

if __name__=='__main__':
    assert __debug__
    p=Path(sys.argv[2])
    ref=reference(extract(p) if p.is_dir() else p.read_bytes())
    s=fixtures(ref)
    q,z=load(Path(sys.argv[1]))
    counts=[measure(q,z,arm,cap,ref) for arm,cap in product(('both','lower','upper','base'),(16,64,128))]
    print(pack(dict(public=PAIR,source=sha(Path(__file__).read_bytes()),inputs=REPORT,
           fixture_matches=s,real_matches=len(q)*len(counts),records=96,comparisons=counts,
           new_generations=0,active=False)).decode())

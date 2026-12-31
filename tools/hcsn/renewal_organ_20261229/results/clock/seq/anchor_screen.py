"""Comparison of the frozen synthetic streams under a predeclared harm alarm."""
from pathlib import Path
import sys,random,json,time,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seq_e import Hia,first_pass
from seq_anchor import MIX
from anchor_alarm import ScreenBook,Screen
from anchor_tests import data,check

def pair(kind,h,mode):
    rng=random.Random(312157)
    gen=[random.Random(312158),random.Random(312159)]
    book=ScreenBook('P','A','S',[4095,1],True,h,mode)
    book.open('C')
    gate=book.gate
    for i in range(65536):
        route=gate.recommend()
        book.reserve(i,route)
        group=int(rng.randrange(4096)==0)if route==MIX else route
        p,a,s,c=data(kind,group,gen[group].randrange(64))
        use=gate.need(route,group,(p,a,s))
        book.observe(i,group,p,a,s,c if use else None)
        if not book.live:break
    check(gate.passed==kind.endswith('good')and gate.harm==kind.endswith('bad'))
    check((book.versions[0]=='C')==gate.passed)
    return gate.report()

def wrong_mix(h):
    # rare mass 1/4096 with +1/2 gain, common zero. True mean=1/8192.
    naive=first_pass([(1,0)]*1000,1,h,'full')
    gate=Screen(1,[4095,1],True,h,'full')
    for i in range(1000):
        if i%2:gate.advance(1,1,(1,1,1),3)
        else:gate.advance(0,0,(3,3,3),3)
    wrong=first_pass([(0,0),(1,0)]*500,1,h,'full')
    check(naive['approved']and wrong['approved']and not gate.passed and gate.mix==0)
    return dict(all_target_naive=naive['prefix'],balanced_naive=wrong['prefix'],
                valid_gain_counts=[c.count for c in gate.gains],strict=gate.report())

def run(deps,out):
    h=Hia(deps)
    cases={}
    for kind in ('dense_good','dense_bad','sparse_good','sparse_bad'):
        a=pair(kind,h,'full')
        q=pair(kind,None,'python')
        check(all(a[k]==v for k,v in q.items()if k not in ('mode','vm_updates','alarm_vm')))
        cases[kind]=a
    result=dict(cases=cases,wrong_mix=wrong_mix(h),calls=h.count,vm_steps=h.steps)
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    out=Path(out);out.mkdir(exist_ok=True)
    (out/'alarm_report.json').write_bytes(raw)
    print(len(raw),hashlib.sha256(raw).hexdigest())
    print({k:(z['n'],z['mix'],z['candidate_pairs'],z['harm'],z['passed'])for k,z in cases.items()})
    print(result['wrong_mix'])

if __name__=='__main__':
    run(sys.argv[1],sys.argv[2])

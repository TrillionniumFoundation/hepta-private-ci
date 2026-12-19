"""Second fixed comparison in the same trial family. Pass the first publication commit."""
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
import csv
import json
from pathlib import Path
import random
import re
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/x) for x in ['native','chain','student','compose']]
from protocol import chain_source,request,plan,measurement,project,key,digest
from roster import FAMILY
from paired import run
from runtime import compiler,validate,decode_task,source
from solver import compile_solver,plan as search,bind,env_step,fingerprint
from power import capital

def draw(seed,i,lo,hi):
    rng=random.Random('r15-adopt/'+seed+'/'+str(i)+'/'+str(lo))
    n=rng.randint(lo,hi)
    objects=tuple('o%02d'%j for j in range(n))
    start=list(objects)
    rng.shuffle(start)
    target=list(objects)
    rng.shuffle(target)
    f={x:y for x,y in zip(start[1:],start) if rng.randrange(4)}
    init=frozenset([('handempty',),*(('on',x,b) for x,b in f.items()),
                    *(('ontable',x) for x in objects if x not in f),
                    *(('clear',x) for x in objects if x not in f.values())])
    goal=frozenset(('on',x,y) for x,y in zip(target[1:],target))
    return objects,init,goal

def terminal(task,seq,env,bank):
    _,state,goal=task
    if seq is None:
        return 1,0
    for i,(op,args) in enumerate(seq):
        if i>=256:
            return 1,i
        atoms,fn,table=bank[op]
        terms=[(v[0],*(args[j] for j in v[1:])) for v in atoms]
        mask=sum(1<<j for j,v in enumerate(terms) if v in state)
        word=fn(mask)
        assert word==table[mask]
        if word==65535:
            return 1,i+1
        actual=env_step(bind(env[op],args),state)
        state=(state-frozenset(terms))|frozenset(v for j,v in enumerate(terms) if word>>j&1)
        assert state==actual
    return int(not goal<=state),len(seq)

def main(seed,planning,hepta,chain_root,out):
    assert re.fullmatch('[a-f0-9]{40}',seed)
    chain=chain_source(chain_root)
    with tempfile.TemporaryDirectory() as folder:
        tmp=Path(folder)
        base=tmp/'ledger'
        first=run(base,chain,Path(planning),True)
        assert first['final']==json.loads((HERE.parent/'chain/paired.json').read_bytes())['final']
        _,env,m,_=source(planning,'blocks')
        compile_op=compiler(hepta,tmp)
        k=compile_solver(tmp)
        bank=validate(m,'blocks',json.loads((HERE.parent/'compose/operators.json').read_bytes()),
                      tmp,compile_op,{})
        design=key(seed,digest((HERE/'design.md').read_bytes()),digest(Path(__file__).read_bytes()))
        src,use=key('new-forests',design),key('selection-algorithm',design)
        members=[key('matched-strata',design,i) for i in range(128)]
        spec=plan(src,use,key(fingerprint(m),'generic'),key(fingerprint(m),'forest'),design,members)
        assert request(base,FAMILY,['reserve',0,spec])[0]=='reserved'
        prior=project(chain,request(base,FAMILY,['read',0])[1])
        assert prior['risk_spent']=='1/30' and prior['trials'][1]['outstanding']==128
        def trial(i):
            case=[]
            for lo,hi in [(5,8),(14,22)]:
                task=draw(seed,i,lo,hi)
                exp,a=search(k,m,task)
                b=decode_task(m,task)
                pl,pc=terminal(task,a,env,bank)
                cl,cc=terminal(task,b,env,bank)
                case.append([i,lo,len(task[0]),key(sorted(task[1]),sorted(task[2])),exp,pl,cl,pc,cc,
                             key(a),key(b)])
            return case
        data=[]
        rows=[]
        values=[]
        with ThreadPoolExecutor(3) as pool:
            for i,group in enumerate(pool.map(trial,range(128))):
                data.extend(group)
                scores=[]
                for line in group:
                    exp,pl,cl,pc,cc=line[4:9]
                    scores.append((pl,cl,F(exp+8*pc,16384),F(2048+8*cc,16384)))
                p,c,r,t=[sum(x,F(0))/2 for x in zip(*scores)]
                values.append(p-c+r-t)
                rows.append(measurement(members[i],p,c,r,t))
        assert request(base,FAMILY,['grades',0,src,use,0,rows])[0]=='graded'
        assert request(base,FAMILY,['grades',0,src,use,0,rows])[0]=='repeat'
        final=project(chain,request(base,FAMILY,['read',0],peers=(1,2,4))[1])
        assert final['trials'][0]==first['final']['trials'][0]
        sensitivity={str(k):float(capital(chain,values,k)[0]) for k in [F(0),F(1,20),F(1,10),F(1,5),F(3,10)]}
        report=dict(seed=seed,prior=prior,final=final,gain=float(sum(values)/128),
                    positive=sum(x>0 for x in values),negative=sum(x<0 for x in values),
                    wealth_after_extra_margin=sensitivity,unique=len({r[3] for r in data}),
                    raw={lo:[sum(1-r[j] for r in data if r[1]==lo) for j in (5,6)] for lo in (5,14)})
        out.mkdir(exist_ok=True,parents=True)
        with (out/'paired_tasks.csv').open('w') as log:
            w=csv.writer(log,lineterminator='\n')
            w.writerow('i,lower,n,task_sha256,expanded,parent_loss,candidate_loss,parent_calls,candidate_calls,parent_plan,candidate_plan'.split(','))
            w.writerows(data)
        (out/'results.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
        print(report['raw'],report['gain'],final['trials'][1])

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    main(*sys.argv[1:5],Path(sys.argv[5]) if len(sys.argv)>5 else HERE)

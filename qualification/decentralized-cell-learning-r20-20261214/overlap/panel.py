"""Frozen public panels. Do not infer independence from incidence labels."""
from graph import *
import sys,hashlib,json
from pathlib import Path
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'power').exists() else D.parent/'r20'
Q=R.parent/'decentralized-cell-learning-r14-20261213' if R.name!='r20' else R.parent/'r14'
sys.path.insert(0,str(R/'power'))
from optimal import envelope
if not __debug__:raise RuntimeError('assertions required')

def digest(a):return hashlib.sha256(a).hexdigest()
def wire(z):return json.dumps(z,sort_keys=True,separators=(',',':'))
def pin(file,h):
    raw=file.read_bytes()
    assert digest(raw)==h
    return json.loads(raw)
def load():
    old=pin(Q/'outcome/panel.json','ea9b1a0a899c99fe90b2fc356685d443634158889e5d6f8d8882d0a76a721102')
    panel=pin(R/'use/final_results/panel.json','ee68d07c704b6849b411b43cafe55774b9315fe9d50baf90a81b692098007722')
    table=pin(R/'intent/evidence/table.json','a9699f924630a521c914eb685a325d7d6a7b28c1b636ee2a9f01f93e0c1b41fa')
    w=pin(R/'intent/evidence/weights.json','4e0d792bf373a0e30f02362096dbbfe25982242fe7f9332f977615b88a0f1a7b')
    return old,panel,table,w

def extract(tau):
    old,panel,_,_=load()
    tasks=pin(Path(tau)/'data/tau2/domains/telecom/tasks.json','37e562e1ae3242577407e1303b1548bc64e7ea68e37d36173e6747990ceaf8a4')
    by_key={z['id']:z for z in tasks}
    records=[by_key[x] for x in panel['task_ids']]
    init=[r['initial_state'] for r in records]
    account=[]
    for x in init:
        rec=[t['arguments'] for t in x['initialization_actions'] if t['func_name']=='set_user_info']
        assert len(rec)==1
        account.append(wire(rec[0]))
    return dict(scenario=ids(wire(r['user_scenario']) for r in records),
        init=ids(map(wire,init)),account=ids(account))

def predict(bits,w):
    v=int.from_bytes(bytes.fromhex(bits),'little')|(1<<512)
    z=[sum(a[j] for i,a in enumerate(w) if (v>>i)&1) for j in range(5)]
    return 2*max(range(3),key=lambda j:z[j])+max(range(2),key=lambda j:z[3+j])

def arrays():
    old,panel,table,w=load()
    tele=[v for k,v in old['source_sha256'].items() if '_telecom_' in k]
    assert sorted(tele)==sorted(panel['source_sha256']) and len(tele)==4
    assert len([t for t in old['tasks'].values() if t['group'] is None])==114
    assert all(old['tasks'][digest(str(('telecom',k)).encode())[:24]]['domain']=='telecom' for k in panel['task_ids'])
    rows=[]
    for _,t in sorted(old['tasks'].items()):
        if t['group'] is None:continue
        for arm in 'cfmo':
            for trial,(reward,cost) in enumerate(t['results'][arm]):
                rows.append((t['group'],arm,(t['domain'],arm),reward))
    g,teacher,regional,y=zip(*rows)
    assert len(set(g))==87 and len(y)==2624
    z=json.loads((D/'fixture.json').read_bytes())
    row=panel['rows']
    assert len(row)==len(set(r['simulation_id'] for r in row))==640
    task=[r['task_index'] for r in row]
    utterance=[r['input_hex'] for r in row]
    assert ids(utterance)==ids(r['utterance_sha256'] for r in row)
    source=[r['source'] for r in row]
    assert set(Counter(zip(task,source)).values())=={4}
    assert len(set(task))==len(set(z['init']))==40 and len(set(z['account']))==1
    control=[]
    for r in row:
        h=predict(r['input_hex'],w)
        pair=table[r['task_index']]
        control.append(tuple(sum(p[k][1] for p in pair) for k in [h,5]))
    assert list(map(sum,zip(*control)))==[788,416]
    delta=[F(a-b,2) for a,b in control]
    return dict(old=([g,teacher,regional],y),new=([task,utterance,source,[z['scenario'][i] for i in task],
                                  [z['account'][i] for i in task]],delta))

def brackets(x):return [int(x*10**8//1),int(-((-x*10**8)//1))]

def lower(y,width,psi):
    # log(40)<3.689 by a positive finite Taylor sum. Round the confidence
    # radius outward to avoid any dependence on floating-point arithmetic.
    n=len(y)
    sq=width**2*psi*F(3689,2000*n*n)
    radius=F(1+isqrt(sq.numerator*10**16//sq.denominator),10**8)
    bound=F(sum(y),n)-radius
    return int(10**8*bound//1)

def grouped(views):
    cols,y=views
    identities,words=cols[0],ids(cols[1])
    groups=[[j for j,i in enumerate(identities) if i==k] for k in range(40)]
    assert all(len(g)==16 for g in groups)
    edges=[[(0,i)]+[(1,k) for k in sorted({words[j] for j in g})] for i,g in enumerate(groups)]
    scores=[sum(y[j] for j in g)/16 for g in groups]
    return edges,scores

def stats(edges,y,width=2,whole=False):
    n=len(edges)
    sel,cover=(blocks if whole else pack)(edges)
    nu=len(sel)
    comp=components(edges)
    a,b=overlap(edges)
    assert F(n*n,nu)<=b
    assert len(sel)==len(cover)
    cardinal=Counter(v[0] for v in inverse(edges))
    return dict(n=n,labels=[cardinal[k] for k in sorted(cardinal)],components=len(comp),largest=comp[0],
                confidence_lower=lower(y,width,b),
                selected=sel,cover=cover,nu=nu,full=str(F(sum(y),n)),
                matching=str(F(sum(y[i] for i in sel),nu)),
                max_load=max(map(len,inverse(edges).values())),psi=[str(a),str(b)],
                effective=[brackets(n*n/b)[0],brackets(n*n/a)[1]],
                minimax=brackets(envelope(nu,F(1,10))))
def rolling():
    """Rebuild the 71 delayed-reveal pairs from the same public panel."""
    import csv
    raw=(Q/'outcome/paired.csv').read_bytes()
    assert digest(raw)=='88388200492251b0401157914bf60c1f4869c9b40fb593d7f9c719e5a3976fdf'
    rows=list(csv.reader(raw.decode().splitlines()))[1:]
    old=load()[0]
    groups=defaultdict(list)
    for t in old['tasks'].values():
        if t['group'] is not None:groups[digest(('r14/'+t['group']).encode())].append(t)
    totals=defaultdict(lambda:[F(0)]*4)
    delta=[]
    changes=0
    for j,(id_,tasks) in enumerate(sorted(groups.items())):
        domain=tasks[0]['domain']
        assert all(t['domain']==domain for t in tasks)
        p=max(range(4),key=totals['all'].__getitem__)
        c=max(range(4),key=totals[domain].__getitem__) if domain in totals else p
        parts=[]
        for arm in 'cfmo':
            logs=[q for task in tasks for q in task['results'][arm]]
            parts.append((1-F(sum(r for r,n in logs),len(logs)),F(sum(min(n,64) for r,n in logs),256*len(logs))))
        if j>=16:
            a,b,cost,altcost=parts[p][0],parts[c][0],parts[p][1],parts[c][1]
            assert rows[j-16]==[id_,str(a),str(b),str(cost),str(altcost)]
            delta.append(a-b+cost-altcost)
            changes+=int(c!=p)
        for key in ('all',domain):
            for a,(loss,cost) in enumerate(parts):totals[key][a]+=1-loss-cost
    assert len(rows)==len(delta)==71 and changes==61
    # Scope closure through all earlier training labels. No fixed-function
    # minimax converse is claimed for these adaptive, structured selectors.
    closure=[[(0,j) for j in range(i+1)] for i in range(16,87)]
    assert set.intersection(*map(set,closure)) and len(components(closure))==1
    return dict(pairs=len(delta),different=changes,mean=str(sum(delta)/len(delta)),history_packing=1)

def run():
    panels=arrays()
    out={}
    for name,base,indices in [
        ('account','old',[0]),('account_teacher','old',[0,1]),('account_regional','old',[0,2]),
        ('task','new',[0]),('task_phrase','new',[0,1]),('task_phrase_teacher','new',[0,1,2]),
        ('scenario_phrase','new',[3,1]),('scenario_phrase_teacher','new',[3,1,2]),('user','new',[4])]:
        cols,y=panels[base]
        out[name]=stats(incidence([cols[i] for i in indices]),y,width=1 if base=='old' else 2)
    out['whole_task_phrase']=stats(*grouped(panels['new']),whole=True)
    assert out['whole_task_phrase']['full']==out['task_phrase']['full']
    return dict(scale=10**8,archive_telecom_common=4,rolling=rolling(),rows=out)

if __name__=='__main__':
    print(json.dumps(extract(sys.argv[1]) if len(sys.argv)>1 else run(),indent=2,sort_keys=True))

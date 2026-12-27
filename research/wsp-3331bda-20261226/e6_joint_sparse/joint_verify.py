"""Replay native words, independent rational dual arithmetic and integer covers."""
from problem import *
from fixed import score_table,contract
from proof_read import base_data
from rescue import CLEAN,sha256
from task import E6,codec,MODEL
from experiment import E6 as archive
import lower,masks


def read(name):
    doc=json.loads((ROOT/name).read_bytes())
    assert all(digest(ROOT/f)==h for f,h in doc.get('files',{}).items())
    return doc


def ray_check(key,cell,d,expected):
    # Derive each chosen comparison from legal actions, without using the
    # production ray, its charge, baseline or hidden-row caps code.
    marks=[(3,5,18),(9,0,0),(11,1,8.8),(14,3,5.1),(16,0,0),
           (21,0,0),(24,3,26),(29,2,46)]
    c=initial(key)[0]
    states=base_data(key)[2]
    Y=[]
    charge=F()
    for (s,r,t),q in zip(marks,d['multipliers'],strict=True):
        legal,a=states[s][2:4]
        assert legal[r] and legal[a] and legal[0] and a!=r and q>=0
        m=F(q,10**7)
        row=[F()]*4
        if a==3:
            assert s==3 and r==5
            left=F(cell[0],100)
            v=tanh_bounds(left/2)[0]
            slope=F()
            if cell[1]is not None:
                end=F(cell[1],100)
                slope=(tanh_bounds(end/2)[0]-v)/(end-left)
                assert slope>=0
            row[2]=m;row[3]=-m*slope
            charge+=m*(v-left*slope)
        else:
            assert a in (4,5) and r<=3
            u=F(str(t))/100
            lo,hi=tanh_bounds(u/2)
            row[3]=m*(1-lo*lo)/2*(1 if a==5 else -1)
            if r:row[r-1]=-m
            charge-=m*(hi-u*(1-hi*hi)/2)
        Y.append(row)
    assert sum(abs(w)for row in Y for w in row)<=10
    price=F(d['price'])
    top=RAD**2-2*charge
    for i in range(49):
        upper=F();gain=F()
        for a in range(4):
            l=r=F()
            for (s,_,_),row in zip(marks,Y,strict=True):
                lo,hi=tanh_bounds(F(c.pre[s,i])) if i<48 else (F(1),F(1))
                l+=min(lo*row[a],hi*row[a])
                r+=max(lo*row[a],hi*row[a])
            w=F(O[a,i])
            upper+=2*max(w*l,w*r)
            gain+=max(F(),max(-l,r)**2-price)
        top+=upper+(max(gain,F(d['caps'][i],10**6))if i<48 else gain)
    for k,e in [('grid17',F(1525,10**8)),('grid18',F(2288,10**8)),('real',F(305,10**7))]:
        objective=(2*sum(d['multipliers'])*e/10**7-top)/price
        n=expected[k]['minimum']
        assert n-1<objective<=n
        assert expected[k]['negative_slack_nano']==floor((objective-n+1)*price*10**9)
        assert expected[k]['negative_slack_nano']>0


def replay(key,plan):
    x=decode(plan['patch'])
    dest,moves,cost=altered(x)
    assert list(moves)==plan['positions'] and cost<=RAD**2
    assert all(F(dest[i])==F(float(np.float16(dest[i])))for i in moves)
    record=verify(key,x)
    assert record==plan.get('repaired',plan.get('results',{}).get('repaired'))
    assert record['accepted'] and record['actor_restored']
    table=score_table(key,x)
    assert [contract(table,b)for b in (17,18,24,36)]==plan['comparators']
    assert all(row['passed'] for row in plan['comparators'])
    other='10'if key=='627'else'627'
    assert verify(other,x)==plan['transfer'] and not plan['transfer']['accepted']
    count=[0]*4
    for j in moves:
        if j<196:count[j//49]+=1
    return dict(words=len(moves),readout_by_output=count,
             hidden_rows=sorted(set((i-196)//86 for i in moves if i>=196)),
             archive=record['archive'],patch_bytes=len(plan['patch'])//2)


def confirm(quick=False):
    assert sha256(archive).hexdigest()==E6
    raw=codec.decode(archive)
    assert raw['network']==MODEL['network'] and 'nominal_raw' not in MODEL
    first=read('upper.json')['results']
    chosen={'627':first['627'],'10':read('final10.json')}
    previous=replay('10',first['10'])
    proof=read('lower.json')
    subset=read('masks.json')
    prices=read('prices.json')
    rows={}
    for key,plan in chosen.items():
        rows[key]=replay(key,plan)
        result=proof['results'][key]
        assert set(result['minimum'].values())=={rows[key]['words']}
        for cell,cfg,ref in zip(lower.CELLS[key],prices[key],result['table'],strict=True):
            assert list(cell)==ref['cell']
            ray_check(key,cell,cfg,ref['bounds'])
        rows[key]['boxes']=sum(r[t]['boxes']for r in result['table']for t in ('small','dense'))
    assert previous['words']==37 and rows['10']['words']==36
    if not quick:
        assert lower.certificate(prices,True)==proof
        assert masks.certificate(subset)==subset
    return dict(public=E6,actor_parent=sha256(CLEAN).hexdigest(),results=rows,recomputed_integer_cover=not quick,
                files={f:digest(ROOT/f) for f in ('joint_verify.py','masks.json',
                    'lower.json','upper.json','final10.json','propose.py','PROTOCOL.md')})


if __name__=='__main__':
    assert sys.argv[1:]in ([],['--quick'])
    print(json.dumps(confirm(bool(sys.argv[1:])),sort_keys=True,indent=2))

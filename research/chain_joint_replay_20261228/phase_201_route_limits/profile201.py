"""Ex post limits. No model updates or policy selection."""
from pathlib import Path
import json,hashlib
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from route201 import exact,need,pack,h,material
ROOT=Path(__file__).resolve().parent
def raw(p):return (ROOT/p).read_bytes()
def obj(p):return json.loads(raw(p))
def states(rows):
    """At fixed cost and two largest values, retain the greatest sum."""
    dp={(0,0,0):0}
    for n,d in rows:
        if d<=0:continue
        new=dp.copy()
        for (cost,a,b),value in dp.items():
            x,y,_=sorted([a,b,d],reverse=True)
            k=(cost+n,x,y)
            new[k]=max(new.get(k,0),value+d)
        dp=new
    cap=sum(n for n,_ in rows)
    best=[[0]*(cap+1)for r in range(3)]
    for (cost,a,b),v in dp.items():
        for r,s in enumerate((v,v-a,v-a-b)):
            best[r][cost]=max(best[r][cost],s)
    for line in best:
        for j in range(1,len(line)):line[j]=max(line[j],line[j-1])
    return best
def group(panel,key,base,choices):
    groups={}
    for i,row in enumerate(panel["rows"]):
        f,bits=row[:2]
        u=i if key=='row'else f if key=='file'else panel['groups'][f][0]
        groups.setdefault(u,[]).append(bits)
    items=[]
    for lines in groups.values():
        delta=max(sum(int(x[i])-int(x[base]) for x in lines)for i in [base]+list(choices))
        items.append((len(lines),delta))
    return sorted(items)
def summarize(panel,key,base,choices):
    rows=group(panel,key,base,choices)
    n=len(panel["rows"])
    need(sum(cost for cost,d in rows)==n,'mass')
    score=sum(int(row[1][base])for row in panel['rows'])
    ceilings=[]
    if key!='row':ind=states(rows)
    for r in range(3):
        curve=exact(rows,r)
        if key=='row':
            pos=sum(v for c,v in rows)
            need(curve==[max(0,min(b,pos)-r) for b in range(n+1)],'units')
        else:need(curve==ind[r],'independent DP')
        ds=sorted([g for c,g in rows],reverse=True)
        need(curve[-1]==sum(ds[r:]),'end')
        changes=[[b,d] for b,d in enumerate(curve)if b==0 or d>curve[b-1]]
        ceilings.append(dict(drops=r,correct=score+curve[-1],gain=curve[-1],
            min_rows_for_one=next((b for b,d in changes if d>=1),None),
            min_rows_for_two_points=next((b for b,d in changes if 100*d>=2*n),None),
            frontier=changes,sha=h(curve)))
    return dict(arms=[panel['arms'][i]for i in choices],base=panel['arms'][base],
        baseline=score,level=key,n=n,groups=len(rows),opportunities=[x for x in rows if x[1]>0],
        ceilings=ceilings,groups_digest=h(rows))
def calculate(data):
    need(data['eligibility']=='HISTORICAL_ONLY' and data['latest_independent_streams_observed']==0,'scope')
    a,b=data['first'],data['later']
    need(len(a['rows'])==190 and len(b['rows'])==546,'length')
    aa=[('pair',3,[1]),('calibration',4,[1]),('experts',3,[2,4]),('composition',3,[1,2,4]),('all',3,[0,1,2,4,5,6,7])]
    bb=[('last',5,[4]),('earlier',5,[1,3]),('six',5,[0,1,2,3,4])]
    out={}
    for k,base,choices in aa+bb:
        key=k in [q[0]for q in aa]
        p=a if key else b
        for grouping in (['row','file'] if key else ['row','file','crate']):
            out[k+'_'+grouping]=summarize(p,grouping,base,choices)
    need([out[k]['ceilings'][0]['correct']for k in ['pair_row','last_row']]==[126,445],'pair')
    need([out[k]['baseline']for k in ['pair_file','last_file']]==[125,429],'baseline')
    return dict(scope="HISTORICAL_LABEL_ORACLE",status="NO_UPDATE",admitted_batches=0,weights_changed=False,production=False,profiles=out)
def checked():
    need(hashlib.sha256(raw('sample.json')).hexdigest()=='defde32284afb2afe6a71020270ce76fcb480b8fbfb062ef7ace476ff841534e','sample')
    return calculate(obj('sample.json'))
if __name__=='__main__':
    d=checked()
    for name,rec in d['profiles'].items():
        print(name,rec['baseline'],len(rec['opportunities']),[(x['correct'],x['min_rows_for_one'],x['min_rows_for_two_points'])for x in rec['ceilings']])
    if (ROOT/'result.json').exists():need(pack(d)==raw('result.json'),'profile')
    else:
        with (ROOT/'result.json').open('xb')as f:f.write(pack(d))

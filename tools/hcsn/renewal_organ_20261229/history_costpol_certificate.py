"""Recompute alpha vectors, budget boxes, and root-action differences. Numeric inputs only."""
from fractions import Fraction as F
from pathlib import Path
import json,sys
Q=1<<24
def check(x):
    if not x:raise ValueError('portable cost-state verification')
def rational(x):
    return F(int(x['numerator']),int(x['denominator']))
def close(a,b):
    check(abs(F(a)-F(b))<F(1,10**13))
def traces(t,budget,new,source):
    dis=list(map(F,t['discount']))
    p=list(map(F,t['transition']))
    obs=list(map(F,t['emission']))
    cost=list(map(F,t['cost'] if new is None else new))
    y=t['reward'] if new is None else [v-float(cost[i//2]) for i,v in enumerate(t['gross_utility'])]
    y=list(map(F,y))
    rows=[(2,-1,-1,F(0),F(0),F(0))]
    errs=[]
    for step in range(4):
        if step:
            prev=rows
            rows=rows[:1]if budget else []
            for a in (0,1):
                for b,left in enumerate(prev):
                    for c,right in enumerate(prev):
                        l=[obs[2*j]*left[3+j]+obs[2*j+1]*right[3+j]for j in (0,1)]
                        value=[y[2*a+s]+dis[a]*(p[4*a+2*s]*l[0]+p[4*a+2*s+1]*l[1])for s in (0,1)]
                        rows.append((a,b,c,*value,cost[a]+max(left[5],right[5])))
        if new is not None:continue
        if budget:
            v=source['levels'][step]
            check(len(rows)==len(v['actions']))
            for j,(a,b,c,x,y0,w)in enumerate(rows):
                check((a,b,c)==(v['actions'][j],*v['children'][j])and w==rational(v['costs'][j]))
                errs.extend((abs(x-F(v['alpha'][j][0])),abs(y0-F(v['alpha'][j][1]))))
        else:
            al=t['alpha_'+str(step)]
            acts=t['action_'+str(step)]
            child=t['children_'+str(step)]
            for j,(a,b,c,x,y0,w)in enumerate(rows):
                check((a if step else -1)==acts[j]and [b,c]==child[2*j:2*j+2])
                errs.extend((abs(x-F(al[2*j])),abs(y0-F(al[2*j+1]))))
    return rows,max(errs,default=0),len(errs)
def hull(rows):
    best={}
    for j,(a,_,__,x,y,cost)in enumerate(rows):
        m=y-x
        if m not in best or x>best[m][0]:best[m]=(x,a,j)
    line=[]
    for m,(x,a,j) in sorted(best.items()):
        while line:
            mm,xx,aa,jj,r=line[-1]
            crossing=(xx-x)/(m-mm)
            if r is None or crossing>r:break
            line.pop()
        line.append((m,x,a,j,crossing if line else None))
    segments=[]
    for i,(m,x,a,j,low)in enumerate(line):
        low=max(0,low or 0)
        high=min(1,line[i+1][4]if i+1<len(line)else 1)
        if low>=high:continue
        if segments and segments[-1][0]==a:segments[-1][-1]=high
        else:segments.append([a,low,high])
    return segments
def main():
    doc=json.loads(Path(sys.argv[1]).read_text())
    tables=doc['tables']
    for px,reported in zip(doc['coefficients'],doc['declared']):
        for v,r in zip(doc['profiles'],reported):
            dt=round(v['duration']*Q)/Q
            coord=[1,dt,dt*round(v['power']*Q)/Q,round(v['resource']*Q)/Q]
            check(sum(a*b for a,b in zip(px,coord))==r)
    errs=[]
    for t in tables:
        _,err,n=traces(t,False,None,doc)
        check(n==278 and err<F(1,1<<40))
        errs.append(err)
    a,err,n=traces(tables[-1],True,None,doc)
    check(n==1492 and err<F(1,1<<40))
    b=traces(tables[-1],True,doc['declared'][1],doc)[0]
    control=traces(tables[-1],True,doc['declared'][0],doc)[0]
    check(control==a)
    bound_matches=[v==rational(k)for v,k in zip([errs[-1],err],doc['bounds'])]
    gaps=[]
    for items in doc['summaries']:
        for e,(record,rows)in enumerate(zip(items,[a,b,b,b,a])):
            check(rational(record['spent'])+rational(record['budget'])==8)
            check(len(rows)==723 and all(q[-1]<=rational(record['budget']) for q in rows))
            belief=list(map(F,record['belief']))
            scores=[x[3]*belief[0]+x[4]*belief[1]for x in rows]
            ix=max(range(len(rows)),key=scores.__getitem__)
            check(ix==record['index'] and rows[ix][-1]==rational(record['worst']))
            for act,label in enumerate(('hold','emit','stop')):
                actual=max(y for y,v in zip(scores,rows)if v[0]==act)
                close(actual,record['root'][label])
            gaps.append(float(max(scores)-max(y for y,v in zip(scores,rows)if v[0]!=rows[ix][0])))
        check(items[3]['spent']==items[4]['spent']and items[3]['belief']==items[4]['belief'])
    a0,a1=hull(a),hull(b)
    effects=sum(max(0,min(hi,hj)-max(lo,lj))for x,lo,hi in a0 for y,lj,hj in a1 if x!=y)
    discrepancy=max(abs(float(x)-float(y))for i,j in zip(*doc['summaries'])for x,y in zip(i['belief'],j['belief']))
    print(json.dumps(dict(changes=doc['changes'],errors=list(map(float,errs)),budget_error=float(err),bound_matches=bound_matches,
        posterior_delta=discrepancy,physical_counts=[len(a),len(b)],verified_root_scores=len(gaps)*3,smallest_action_gap=min(gaps),
        intervals=[[[j,float(lo),float(hi)]for j,lo,hi in v]for v in [a0,a1]],changed_length=float(effects)),separators=(',',':')))
if __name__=='__main__':main()

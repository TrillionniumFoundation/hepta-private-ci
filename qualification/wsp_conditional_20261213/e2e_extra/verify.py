"""Summary checks use only Python. --private additionally verifies all direction sweeps."""
import json,csv,math,sys,itertools
from fractions import Fraction as F
from pathlib import Path
D=Path(__file__).resolve().parent
if not __debug__:raise SystemExit('enable assertions')
def rows(key):return list(csv.DictReader((D/key).open()))
def data(key):return json.loads((D/key).read_bytes())
def close(a,b):assert math.isclose(float(a),float(b),abs_tol=1.e-10,rel_tol=1.e-12),(a,b)
def summary():
    v=rows('first.csv');daily=rows('daily.csv');assert len(daily)==16
    q=next(z for z in v if (z['model'],z['timing'],z['side'])==('joint','liquid','fitted'))
    p=next(z for z in v if (z['model'],z['timing'],z['side'])==('joint','liquid','perfect_side'))
    assert sum(float(z['cash'])>0 for z in daily)==5
    close(q['opportunity'],p['gross'])
    for col in ('hours','call','put','holes','gross','spread','fee','cash','paid'):
        close(q[col],sum(float(z[col])for z in daily))
    for k in ('lower','upper'):
        close(q[k],sum(float(z[k])*int(z['hours'])for z in daily)/int(q['hours']))
    for z in v+daily+rows('schedules.csv')+rows('grid.csv'):
        f=lambda name:float(z[name])
        close(f('gross')-f('spread')-f('fee'),f('cash'))
        close(f('gross'),2*f('right_mass')-f('opportunity'))
        close(f('call')+f('put'),f('paid')+f('holes'))
        close((f('lower')+f('upper'))*f('hours')/2,f('cash')+f('clipping')+f('discounting'))
    for r in range(3):
        a=[z for z in rows('drop.csv') if (z['model'],z['timing'],z['side'])==('joint','liquid','fitted') and int(z['deleted'])==r][0]
        c=[sum(float(z['cash'])for z in keep) for keep in itertools.combinations(daily,16-r)]
        close(min(c),a['min_cash']);close(max(c),a['max_cash'])
        assert max(c)<0 and len(c)==int(a['count'])
    b=data('bounds.json')
    assert sum(int(z['policies'])for z in rows('bounds.csv'))==b['population']==1500
    for case in b['games']:
        M=[[F(x)for x in line]for line in case['subgame']]
        p=[F(z['weight'])for z in case['active_rules']]
        q=[F(z['mass'])for z in case['active_removals']]
        assert sum(p)==sum(q)==1 and min(p+q)>0
        assert len(M)==len(p) and all(len(r)==len(q)for r in M)
        for r in M:assert sum(a*b for a,b in zip(q,r))==F(case['value'])
        for r in zip(*M):assert sum(a*b for a,b in zip(p,r))==F(case['value'])
        close(max(case['weighted_upper_by_family'].values()),F(case['value']))
    assert len(rows('grid.csv'))==108 and not any(int(z['all_pass'])for z in rows('grid.csv'))
    print('Summary identities, 137 dated outcomes, 108 stresses and rational equilibrium supports verified.')

def private():
    # Rebuild each score sweep by starting from one constant sign and applying
    # the jumps at observed score ties. No LP or code from bounds.py is used.
    from first import source,scheduled,choose,collect,fit,design,ALGO,np
    s=source();T=collect(s,choose(scheduled(s,'T')));h=collect(s,choose(scheduled(s,ALGO)))
    b=data('bounds.json');scale=b['scale'];A={};days=list(map(str,np.unique(h.day).astype('datetime64[D]')))
    for model in ('joint','clock','liquidity'):
        m=fit(T,model);x=design(h,model,m.mu,m.scale)
        for timing in ('first','liquid'):
            tape=[]
            for i in range(h.n):
                for t in range(4):
                    if not h.ok[i,t]:continue
                    if timing=='liquid' and (h.cost[i,t]>m.spread or h.age[i,t]>m.age):continue
                    g,c=h.y[i,t,1]
                    if np.isfinite(g):
                        q=sum(F(float(k))*(F(float(a))-F(float(b)))for k,(a,b) in zip(x[i,t],m.w))
                        gi,ci=F(float(g))*scale,F(float(c))*scale+scale//10
                        assert gi.denominator==ci.denominator==1
                        tape.append((q,days.index(str(np.datetime64(int(h.day[i]),'D'))),int(gi),int(ci)))
                    break
            tape.sort()
            for sign,part in [(1,'up'),(-1,'down')]:
                name=f'{timing}_{model}_{part}';row=[0]*16
                for q,d,g,c in tape:row[d]+=sign*g-c
                vals=[row.copy()]
                for q,items in itertools.groupby(tape,key=lambda a:a[0]):
                    for z,d,g,c in items:row[d]-=sign*2*g
                    vals.append(row.copy())
                assert F(max(map(sum,vals)),scale)==F(b['per_family'][name]['best'])
                for j,v in enumerate(vals):A[(name,j)]=v
    assert len(A)==1500
    for case in b['games']:
        def score(line,drop):return sum(v for j,v in enumerate(line) if days[j] not in drop)
        primal=case['active_rules'];dual=case['active_removals'];opt=F(case['value'])*scale
        assert max(sum(F(w['mass'])*score(row,w['drop'])for w in dual)for row in A.values())==opt
        scenarios=[u for i in range(case['allow_delete']+1)for u in itertools.combinations(days,i)]
        assert min(sum(F(w['weight'])*score(A[(w['family'],w['index'])],drop)for w in primal)for drop in scenarios)==opt
    print('All 1500 thresholds and three full equilibrium inequality systems passed without an optimizer.')
if __name__=='__main__':
    summary()
    if '--private' in sys.argv:private()

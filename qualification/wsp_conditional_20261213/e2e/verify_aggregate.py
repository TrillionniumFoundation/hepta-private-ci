"""Archive-free consistency check of aggregate bounds and all policy grids."""
import csv,json
from fractions import Fraction as F
from pathlib import Path
D=Path(__file__).resolve().parent
if not __debug__:raise SystemExit('enable Python assertions')
def read(k):return json.loads((D/k).read_bytes())
def rows(k):return list(csv.DictReader((D/k).open()))
def low(v,n):return sum(sorted(v)[:n])/n
def main():
    z=read('aggregates.json');scale=z['scale'];case=read('cone_bounds.json')['cases']
    assert len(case)==len(z['cases'])==9
    for k,p in case.items():
        raw=z['cases'][k]
        G=[[F(v,scale)for v in row]for row in raw['g_lower']]
        H=[[F(v+1,scale)for v in row]for row in raw['h_lower']]
        c=list(map(F,p['retained_date_masses']));r=p['first_impossible_deletions']
        assert len(c)==len(G)==len(H)==16 and sum(c)==16-r and 0<=min(c)<=max(c)<=1
        assert all(len(row)==7 for row in G+H)
        for j in range(7):
            assert sum(c[i]*(G[i][j]+F(1,scale))for i in range(16))<0
        if r:
            w=list(map(F,p['mass_by_head']));t=F(p['step']);n=17-r
            assert len(w)==7 and sum(w)==1 and min(w)>=0 and t>0
            bound=[sum(w[j]*(2*t*g[j]-t*t*h[j]) for j in range(7))for g,h in zip(G,H)]
            assert low(bound,n)>0
            img=[F(v,scale) for v in raw['image_gain_lower']]
            assert len(img)==16 and low(img,n)>0
        print(k,'first impossible deletion count',r)
    for k,summary,arms in [('stress.csv','control.csv',16),('probability_grid.csv','probability.csv',6)]:
        v=rows(k);report=rows(summary)
        assert len(v)==60*arms and len(report)==5*arms
        assert len({(q['arm'],q['panel'],q['lag'],q['fee'])for q in v})==len(v)
        for a in report:
            g=[q for q in v if q['arm']==a['arm'] and q['panel']==a['panel']]
            assert len(g)==12
            checks=[int(q['holes'])==0 and float(q['min_cash_known'])>0 and float(q['min_utility'])>0 for q in g]
            assert sum(checks)==int(a['total_pass'])<12
            assert checks==[bool(int(q['passed'])) for q in g]
    print('9 readout boundaries and 1320 control cells verified from aggregates')
if __name__=='__main__':main()

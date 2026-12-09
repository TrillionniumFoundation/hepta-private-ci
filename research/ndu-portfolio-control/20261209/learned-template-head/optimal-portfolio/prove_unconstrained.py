"""Check whether .70's safe deployment attains the unconstrained inverse-value optimum exactly."""
import csv,hashlib,json,sys
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main(d,out):
    a=d/'strict410-root-mixture-actual-v1';o=d/'oracle64-complete-arithmetic-v1/payload'
    rows=json.loads((a/'COEFFICIENTS.json').read_bytes())['rows'];safe=json.loads((a/'absolute/conditional-0.7-safe.json').read_bytes());target=json.loads((o/'inputs/POSTERIOR.json').read_bytes())['groups']
    assert h(o/'actual_decimal/GRAM.csv')=='7a21de8c42faaad9c2c5615e751dd55201bc56716fcb4b5fa134b760e28f2715'
    dist={}
    for r in csv.DictReader(open(o/'actual_decimal/GRAM.csv')):
        i,j=int(r['i']),int(r['j']);dist[i,j]=dist[j,i]=F(r['squared_distance'])
    cases=[]
    for r,t in zip(rows,safe['table'],strict=True):
        i=r['index'];assert r['public_sha256']==t['public_sha256']
        n=t['arm1_count'];w0,w1=r['W0'],r['W1'];lab='unresolved'
        if n==0 and w0[1]<w1[0]:lab='zero_strict_interval'
        if n==2**48 and w1[1]<w0[0]:lab='one_strict_interval'
        if lab=='unresolved':
            q={a['representative_config_id']:F(*map(int,a['weight'])) for a in target[i]['observable_law']}
            def signature(j):
                hist=defaultdict(F)
                for k,u in q.items():hist[dist[j,k]]+=u
                return tuple(sorted(hist.items()))
            sig=signature(int(next(iter(r['p1']))))
            if all(signature(int(j))==sig for j in r['p0']):lab='exact_functional_tie'
        cases.append([i,n,lab])
    robust=json.loads((a/'FALLBACK_ROBUST_RESULT.json').read_bytes())['summary']['conditional/0.7']
    Rupper=F(robust['whole_R'][1])
    result=dict(source=h(Path(__file__)),rows=len(cases),case_proofs=cases,counts={k:sum(kind==k for _,_,kind in cases) for k in sorted({x[-1] for x in cases})},risk_upper=str(Rupper),
                proof='W is affine in each independent root coin. A selected endpoint with strictly lower W is pointwise optimal. Equal exact target distance histograms give identical z and W, hence every coin is pointwise optimal there. Any remaining row is flagged unresolved.',
                exact_zero_regret_on_fallback_event=(all(x[-1]!='unresolved' for x in cases) and Rupper<=F(7,10)),scope='continuous per-public-input two-frozen-head box with identical fixed policy on remaining 150 inputs',
                table_sha256=h(a/'absolute/conditional-0.7-safe.json'),coefficients_sha256=h(a/'COEFFICIENTS.json'))
    out.write_text(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n');print(json.dumps({k:result[k] for k in ('counts','exact_zero_regret_on_fallback_event','risk_upper')}));print(h(out))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))

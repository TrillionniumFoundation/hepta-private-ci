"""Independent finite check of both the rational witness and the possible cut positions."""
from pathlib import Path
from fractions import Fraction
import csv,json,hashlib
D=Path(__file__).resolve().parent
N=10**9
def need(value,reason):
    if not value:raise ValueError(reason)

def intervals(rows):
    # Combine inequalities by their last height. Test all 1,540 distinct ranges.
    bounds={}
    for first in range(1,56):
        prior=[];lower=Fraction(0);upper=None
        for last in range(first,56):
            for h,sec,start,end in rows[last]:
                for _,second,left,right in prior:
                    need(start>right and sec>=second,'ordered windows')
                    lower=max(lower,Fraction((sec-second-1)*N,end-left))
                    cap=Fraction((sec-second+1)*N,start-right)
                    upper=min(upper,cap)if upper is not None else cap
                prior.append((h,sec,start,end))
            bounds[first,last]=(lower,upper)
    need(len(bounds)==1540,'all height ranges')
    return bounds
def allow(spec,bounds,a,b):
    available=[bounds[k][a,b]for k in bounds if spec==k or spec.startswith('common')]
    if spec=='common_partition_and_rate':
        available=[(max(v[0]for v in available),min((v[1]for v in available if v[1]is not None),default=None))]
    return all(end is None or begin<end for begin,end in available)
def run(spec,rows,bounds,case):
    evidence=case['greedy_witness']
    expected=1
    for item in evidence:
        a,b=item['first'],item['last']
        need(a==expected and a<=b and allow(spec,bounds,a,b),'cover with a legal interval')
        rates=set()
        for k in rows:
            if spec!=k and not spec.startswith('common'):continue
            proof=item['parameters'][k];r=Fraction(*proof['rate']);c=Fraction(*proof['intercept'])
            rates.add(r);count=0
            for h in range(a,b+1):
                for _,s,L,U in rows[k][h]:
                    need(r>0 and c+r*L/N<s+1 and c+r*U/N>=s,'nonempty preimage of integer second')
                    count+=1
            need(count==proof['samples'],'sample cardinality')
        if spec=='common_partition_and_rate':need(len(rates)==1,'same slope')
        if b<55:need(not allow(spec,bounds,a,b+1),'a cut required somewhere in disjoint [a,b]')
        expected=b+1
    need(expected==56 and len(evidence)==case['minimum'],'matching lower and upper certificates')
    # Independently enumerate all optimal cut masks using forward shortest suffix lengths.
    cost={56:0}
    for a in range(55,0,-1):
        cost[a]=1+min(cost[b+1]for b in range(a,56)if allow(spec,bounds,a,b))
    def visit(a,cuts):
        if a==56:
            yield frozenset(cuts);return
        for b in range(a,56):
            if 1+cost[b+1]==cost[a] and allow(spec,bounds,a,b):
                yield from visit(b+1,cuts+([b]if b<55 else []))
    masks=set(visit(1,[]))
    need(cost[1]==len(evidence)and len(masks)==case['optimal_partitions'],'all optimal cuts')
    need(sorted(frozenset.intersection(*masks))==case['required_cuts_after'],'necessary')
    need(sorted(frozenset.union(*masks))==case['possible_cuts_after'],'possible')
    return len(masks)

def main():
    payload=json.loads((D/'segments.json').read_text())
    need(hashlib.sha256((D/'windows.csv').read_bytes()).hexdigest()==payload['table_sha256'],'input table')
    total=0
    for mode in ['activation','all_explicit']:
        rows={t:{h:[] for h in range(1,56)}for t in ['first','second']}
        with (D/'windows.csv').open()as f:
            for row in csv.DictReader(f):
                if not row['explicit_second']or (mode=='activation'and row['stage']!='activation'):continue
                h=int(row['height'])
                rows[row['process']][h].append((h,int(row['explicit_second']),int(row['relative_start_ns']),int(row['relative_end_ns'])))
        bounds={t:intervals(trace)for t,trace in rows.items()}
        for spec in ['first','second','common_partition','common_partition_and_rate']:
            total+=run(spec,rows,bounds,payload['cases'][mode][spec])
    print('PASS',8,'cases;',total,'case-specific optimal cut sets')
if __name__=='__main__':main()

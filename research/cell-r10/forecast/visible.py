"""Issue at clock 77 or later, so every scale observation through 71 has matured even at delay 6."""
import csv,itertools,hashlib,json,sys
from pathlib import Path
import intervals as q
p=Path(__file__).resolve().parent
def make_source():
    src=q.source
    assert src.count('t<72')==1 and src.count('u>=72+h')==1
    return src.replace('t<72','t<77').replace('u>=72+h','u>=77+h')
def verify(rows,datasets):
    for name in datasets:
        counters={}
        for i,(key,data) in enumerate(sorted(datasets[name].items())):
            for h,d in itertools.product([1,6,24],[0,6]):
                # All warm-up observations have matured by the first issue.
                assert max(u for u,y in data if u<72)<=77-d
                counters[i,h,d]=sum(u>=77+h for u,y in data)
        for r in rows:
            if r[0]!=name:continue
            assert r[5]==counters[tuple(r[1:4])]
            assert 100*r[13]<=102*r[12]
            if r[4]=='joint':assert r[7]==0 and r[11]<=1050*r[5]
def main():
    ns=dict(q.ns);src=make_source()
    exec(src,ns);q.sim=ns['simulate']
    tables={k:json.loads((p/(k+'.json')).read_text())for k in ['colab','kaggle','m4']}
    rows=q.run(tables)
    assert len(rows)==4200
    verify(rows,tables)
    with (p/'visible.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow((p/'panels.csv').read_text().splitlines()[0].split(','));w.writerows(rows)
    summary=q.summary(rows)
    for k in summary['summary']:
        b=[r for r in rows if r[4]==k]
        summary['summary'][k].extend([sum(r[11]<1000*r[5]for r in b),sum(r[11]>1000*r[5] for r in b),sum(r[7]>0 for r in b)])
    result=json.dumps(summary,sort_keys=True);(p/'visible.json').write_text(result)
    print(summary['summary']['joint'])
    print('point prediction',sum(r[13]<r[12]for r in rows if r[4]=='joint'),sum(r[13]>r[12]for r in rows if r[4]=='joint'))
if __name__=='__main__':main()

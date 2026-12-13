import collections,csv,json,itertools
from pathlib import Path
from intervals import summary,Limit
p=Path(__file__).resolve().parent
def check():
    # Each state holds pending reservations, choose any issue/settlement next.
    count=0
    for units,free in itertools.product(range(0,61),[0,1,50,8950,9450,9949,9950,13100]):
        for width in (None,0,1,500,999,1000,1999):
            for error in (None,0,1,500,999,1001):
                s=Limit(True,True);s.n=20+units
                s.reserved=0;s.err=2;s.cost=s.n*1050-free
                r=s.send(width,1000)
                assert (r is not None)==(width is not None and width<1000 and units>=9 and free>=8950+width)
                s.settle(r,error,1000)
                assert s.hold==s.reserved==0 and s.cash()>=0 and s.left()>=0
                count+=1
    return count
rows=[[x if i in [0,4]else int(x)for i,x in enumerate(r)]for r in list(csv.reader((p/'panels.csv').open()))[1:]]
assert len(rows)==4200 and summary(rows)==json.loads((p/'summary.json').read_text())
a=json.loads((p/'stage1.json').read_text())
assert summary([r for r in rows if r[4]in a['summary']])==a
out=[]
for mode,g in itertools.groupby(sorted(rows,key=lambda x:x[4]),key=lambda x:x[4]):
    group=list(g)
    for r in group:
        assert 100*r[13]<=102*r[12] and r[8]+r[6]<=r[5]
        if mode in ['cap90','cap95','cap99','adapt_cap','filtered','joint']:assert r[7]==0 and 10*r[6]<=r[5]
        if mode=='joint':assert r[11]<=1050*r[5]
    for dataset in ('all','colab','kaggle','m4'):
        z=[r for r in group if dataset=='all' or r[0]==dataset]
        win=sum(r[11]<r[5]*1000 for r in z);draw=sum(r[11]==r[5]*1000 for r in z)
        out.append([mode,dataset,len(z),win,draw,len(z)-win-draw,sum(r[7]>0 for r in z),sum(r[11]>r[5]*1050 for r in z),max(round(r[11]/(1000*r[5]),5)for r in z)])
with (p/'outcomes.csv').open('w')as f:
    w=csv.writer(f,lineterminator='\n');w.writerow('method subset panels wins ties losses risk_violation cost_violation worst'.split());w.writerows(out)
print(check(),'boundary cases')

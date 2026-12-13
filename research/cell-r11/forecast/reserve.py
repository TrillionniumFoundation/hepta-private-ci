"""Add a fixed-excess constraint to every prefix on the original 420 panels."""
import sys,itertools,collections,json,csv
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'cell-r10/prediction2'))
import replay as q
CAPS=[0,9000,9500,9999,19998,None]
class Fixed(q.Ledger):
    def __init__(self,limit):
        super().__init__(3)
        self.limit=limit
        self.maximum=self.peak_excess=self.alone=0
    def difference(self):
        return self.cost-1000*self.n+self.hold+50*self.pending
    def audit(self):
        super().audit()
        if self.limit is not None: assert self.difference()<=self.limit
        self.peak_excess=max(self.peak_excess,self.cost-1000*self.n)
        self.maximum=max(self.maximum,self.difference())
    def reserve(self,r,s):
        if r is not None and r<s and self.limit is not None:
            w=q.price(r,s)
            if self.difference()+9000+w>self.limit:
                if 10*self.err+9*(self.pending+1)<=min(self.n,self.n-self.review+30) and self.cost+self.hold+8950+w<=1050*self.n:
                    self.alone+=1
                return None, True
        return super().reserve(r,s)
def build():
    q.verify_files(q.SOURCE,'inputs.sha256')
    ref={}
    for r in csv.DictReader(open(q.ROOT/'results.csv')):
        if r['allow']=='3':ref[(r['set'],int(r['seq']),int(r['h']),int(r['delay']),r['method'])]=r
    for tag in q.TAGS:
        for i,(_,raw) in enumerate(sorted(json.loads((q.SOURCE/(tag+'.json')).read_text()).items())):
            data=dict(raw)
            for h,d in itertools.product((1,6,24),(0,6)):
                panel=q.Panel(h,d)
                panel.ledgers={(k,j):Fixed(k)for k in CAPS for j in range(4)}
                for t in range(max(data)+d+1):
                    panel.resolve(t-d,data.get(t-d))
                    if t>=77:panel.issue(t)
                for u in sorted(panel.wait):panel.resolve(u,None,False)
                for (limit,j),v in panel.ledgers.items():
                    which=q.METHODS[j]
                    assert not v.pending and not v.hold
                    p=ref[(tag,i,h,d,which)]
                    assert int(p['arrived'])==v.n
                    if limit is None:
                        assert (v.review,v.err,v.cost)==tuple(int(p[key])for key in ('reviewed','misses','cost_milli'))
                    if limit==0:assert v.review==v.n and v.err==0
                    assert v.cost==1000*v.review+v.width+10000*v.err
                    yield [tag,i,h,d,which,limit if limit is not None else 'uncapped',v.n,v.n-v.review,v.err,v.cost,v.peak_excess,v.maximum,v.alone]
def summarize(data):
    bags=collections.defaultdict(list)
    for r in data:
        bags[(r[4],r[5])].append(r[6:])
    assert len(bags)==24
    for key,rows in bags.items():
        assert len(rows)==420
        n,issued,lost,cost,peak,bound,extra=zip(*rows)
        dif=[c-1000*m for c,m in zip(cost,n)]
        yield [*key,sum(n),sum(issued),sum(lost),sum(cost),sum(x>0 for x in dif),max(dif),max(peak),max(bound),sum(a==0 for a in issued),sum(extra)]
def save(name,keys,rows):
    with (HERE/name).open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(keys.split());w.writerows(rows)
if __name__=='__main__':
    data=list(build())
    save('panels.csv','source number horizon delay rule cap count issued misses cost peak peak_with_reserved extra_blocks',data)
    agg=list(summarize(data))
    save('summary.csv','rule cap count issued misses cost worse worst_terminal peak peak_with_reserved full_review extra_blocks',agg)
    print(*agg,sep='\n')

"""Admit at most K additive misses on the finite-interval substream."""
import sys,inspect,json,csv,itertools
from pathlib import Path
import intervals as q
from visible import make_source
p=Path(__file__).resolve().parent
class Conditional(q.Limit):
    def __init__(self,allow):
        super().__init__(True,True)
        self.allow=allow
        self.peak=0;self.stopped=0
    def left(self):
        return min(super().left(),self.n-self.reviews+10*self.allow-10*self.err-9*self.reserved)
    def settle(self,r,error,scale):
        super().settle(r,error,scale)
        self.peak=max(self.peak,10*self.err-self.n+self.reviews)
        assert self.peak<=10*self.allow
        if self.n-self.reviews+10*self.allow-10*self.err<9 and self.reserved==0:self.stopped=1

def test():
    ctx=dict(q.ns)
    exec(make_source(),ctx);q.sim=ctx['simulate']
    body=inspect.getsource(q.panel)
    body=body.replace('    values=[0]',"""    gates.update({str(k):Conditional(k) for k in [0,1,3,10]})
    modes.extend(['0','1','3','10'])
    values=[0]""").replace('        openq[u]=','        proposed.extend([radii[4]]*4)\n        openq[u]=')
    body=body.replace('s.cost,saved,spent]','s.cost,saved,spent,getattr(s,"peak",0),getattr(s,"stopped",0)]')
    ns=dict(vars(q));ns['Conditional']=Conditional;exec(body,ns);q.panel=ns['panel']
    tables={k:json.loads((p/(k+'.json')).read_text())for k in ['colab','kaggle','m4']}
    rows=q.run(tables);v=[r[:14]for r in rows if not r[4].isdigit()]
    assert q.summary(v)['sha256']==json.loads((p/'visible.json').read_text())['sha256']
    trials=[r for r in rows if r[4].isdigit()];assert len(trials)==1680
    with (p/'selective.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n');w.writerow((p/'visible.csv').read_text().splitlines()[0].replace('method','allow').split(',')+['peak_direct_excess_x10','stopped']);w.writerows(trials)
    for k in (0,1,3,10):
        d=[r for r in trials if r[4]==str(k)]
        assert all(r[7]==0 and r[11]<=1050*r[5] and r[14]<=10*k for r in d)
        print(k,sum(r[5]-r[8]for r in d),sum(r[6]for r in d),sum(r[15]for r in d),sum(r[5]==r[8]for r in d),sum(r[11]for r in d)/1000,sum(r[11]>1000*r[5]for r in d))
if __name__=='__main__':test()

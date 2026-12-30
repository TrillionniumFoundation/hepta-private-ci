"""Visible-only five-tick coordinate execution. No target, scorer or trainer dependency."""
import sys,json,math,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import world_coords as c
import numpy as np
from world_parser import plan,direct
from world_roles import read
class Clock:
    def __init__(self,scale='0.1B',erase=False):
        self.scale=scale;self.erase=erase
        self.f=c.recover(HERE/'world_coords.json',scale)
        self.n=self.diff=self.axes=self.hi=self.changed=0
        self.sign=hashlib.sha256()
    def commands(self,items):
        out=[]
        for start in range(0,len(items),512):
            piece=items[start:start+512]
            raw=np.asarray([z[2]for z in piece],dtype='i8')
            c.check(raw.shape==(len(piece),3,4)and raw.min()>=-512 and raw.max()<=511,'clock shape')
            u=raw.reshape(-1,4)%1024
            o=np.asarray([z[1]for z in piece],dtype='i8')
            c.check(o.min()>=0 and o.max()<len(self.f),'op')
            scores=c.native_scan(u,self.scale,self.f,self.erase)
            digits=np.rint(scores).astype('i8')
            target=c.truth(u)
            self.hi=max(self.hi,float(abs(scores-(0 if self.erase else target)).max()))
            if self.erase:c.check(not digits.any(),'reset')
            else:c.check(np.array_equal(digits,target),'nonintegral')
            self.diff+=int(np.count_nonzero(digits!=target))
            self.axes+=len(digits)
            self.n+=len(piece)
            linked=digits[np.arange(len(u)),np.repeat(o,3)].reshape(-1,3)
            codes=np.column_stack([[e[0]for e in piece],linked]).astype('<i4')
            self.sign.update(codes.tobytes())
            for cmd,z in zip(piece,codes.tolist(),strict=True):
                a=[z[0]]+[k/256 for k in z[1:]]
                self.changed+=int(a!=direct(cmd))
                out.append(a)
        return out
    def receipt(self):
        return dict(scale=self.scale,erased=self.erase,n=self.n,axes=self.axes,ports=self.axes*len(self.f),
           mismatched_ports=self.diff,command_changes=self.changed,peak=self.hi,sha=self.sign.hexdigest())
def replace(b,a):
    i=a[0]
    c.check(len(a)==4 and type(i)is int and i in range(len(b))and
      all(type(x)in(float,int)and math.isfinite(x)and abs(x)<=16 for x in a[1:]),'action')
    return [p if j!=i else a[1:]for j,p in enumerate(b)]
def run_ind(rows,project,execute):
    return execute([project(r)for r in rows])
def run_seq(programs,project,execute):
    boards=[p['initial']for p in programs];out=[[]for _ in programs]
    for t in range(max((len(p['events'])for p in programs),default=0)):
        active=[i for i,p in enumerate(programs)if t<len(p['events'])]
        inp=[dict(programs[i]['events'][t],board=boards[i])for i in active]
        picks=run_ind(inp,project,execute)
        for i,a in zip(active,picks,strict=True):
            boards[i]=replace(boards[i],a)
            out[i].append(a)
    return out
def check_train(root):
    from world_data import TYPES,group_rows
    from world_train import draft
    from world_metric import score
    seq=[s for group in TYPES for s in group_rows(root,group,'train')]
    g=read(HERE/'role_direct.json')
    inputs=[r for s in seq for t in s['steps']for r in t['rows']]
    progs=[dict(initial=s['initial'],events=[{k:t['rows'][0][k]for k in ('side','decoration','text')}
                for t in s['steps']]if s['complete']else[])for s in seq]
    p=lambda r:plan(r,g)
    items=[p(r)for r in inputs];pred={};sessions={}
    for scale,drop in [(k,False)for k in c.SPECS]+[('0.1B',True)]:
        key='erase'if drop else scale
        k=Clock(scale,drop)
        actions=k.commands(items)
        chains=run_seq(progs,p,k.commands)
        j=0;z=[]
        for s,line in zip(seq,chains,strict=True):
            end=j+sum(len(t['rows'])for t in s['steps'])
            z.append(dict(independent=actions[j:end],chain=line))
            j=end
        c.check(j==len(actions),'mapping')
        sessions[key]=k.receipt()
        pred[key]=z
    pred['linear']=draft(seq,g,'field')
    for sk in c.SPECS:c.check(pred[sk]==pred['linear'],'numerical check')
    v=score(seq,{k:pred[k]for k in ['0.1B','erase']},['0.1B/erase'])
    return dict(runs=sessions,score=v)
if __name__=='__main__':sys.stdout.buffer.write(c.canonical(check_train(Path(sys.argv[1]))))

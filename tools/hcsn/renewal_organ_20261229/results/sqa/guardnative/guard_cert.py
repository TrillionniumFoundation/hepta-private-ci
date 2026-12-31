"""Zero-omission certificate. Acts only on current numeric decisions."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,subprocess,tempfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from guard_replay import prepare,validate,need,sha,read,INPUT,G6,PINS,SAFE,GUARD
from guard_native import build,FUNCS,COMPILER
FULL='8f2bcb23b0a0bd0a1cdff1abb51d60521804370be0778283ab9e635059214caa'
E=4095
def pad(x,n):
    need(len(x)<=n,'input shape')
    return x+[0]*(n-len(x))
def brute(entries,j,d):
    eligible=[]
    for i,(s,m,r,pos,col,spans,_)in enumerate(entries):
        z=d*((m>>j)&1)
        if s+z>0:eligible.append((-(r+z),pos,col,i))
    used=set();chosen=set()
    for *_,i in sorted(eligible):
        spans=entries[i][5]
        if used.isdisjoint(spans):
            chosen.add(i);used.update(spans)
    return chosen
def bitmask(f):
    return tuple(sum(1<<j for j in range(12)if f(j,d))for d in(-4,4))
class Gate:
    def __init__(self,deps,td,verify=True):
        self.api={};self.metadata={};self.calls=Counter();self.checks=Counter();self.verify=verify
        for f in FUNCS:self.api[f],self.metadata[f]=build(deps,td,f)
    def invoke(self,k,*x):
        self.calls[k]+=1;r=self.api[k](*x)
        need(r[-1]==0,'parameters '+k)
        return r[:-1]
    def ranking(self,z):
        s,m=z[:2];n=len(s)
        if not n:return (0,0)
        fields=z[1:];e=fields[1]if len(fields)==2 else[0]*n
        args=pad([a for v in zip(s,m,e,strict=True)for a in v],30)
        winner,*out=self.invoke('sortgate',n,*args)
        if self.verify:
            need(winner==s.index(max(s)),'initial top')
            for i,mask in enumerate(fields):
                def changes(j,d):
                    return max(range(n),key=lambda k:s[k]+d*((mask[k]>>j)&1))!=winner
                need(bitmask(changes)==tuple(out[i*2:i*2+2]),'rank certificate')
                self.checks['ranked_edits']+=24
        return tuple(out[:2*len(fields)])
    def signs(self,g):
        args=pad([x for row in g for x in row],36)
        z=self.invoke('signgate',*args)
        if self.verify:
            for i,rows in enumerate((g[:1],g[1:2],g[2:])):
                def flips(j,d):
                    return any(e and (s>0)!=(s+d*((m>>j)&1)>0)for s,m,e in rows)
                need(bitmask(flips)==z[2*i:2*i+2],'eligibility sign')
                self.checks['sign_edits']+=24
        return z
    def greedy(self,entries):
        accepted={i for i,x in enumerate(entries)if x[-1]}
        minus=plus=0
        for i,(s,m,r,p,c,u,isold)in enumerate(entries):
            neg,pos=self.invoke('anchors',s,m)
            if isold:
                minus|=E^neg;plus|=E^pos
                continue
            for a in accepted:
                _,v,t,q,k,z,_=entries[a]
                if set(u).isdisjoint(z):continue
                nm,pp=self.invoke('edgegate',m,v,t-r,int((q,k,a)<(p,c,i)))
                neg&=E^nm;pos&=E^pp
            minus|=neg;plus|=pos
        if self.verify:
            need(brute(entries,0,0)==accepted,'baseline evidence')
            need(bitmask(lambda j,d:brute(entries,j,d)!=accepted)==(minus,plus),'greedy')
            self.checks['anchor_edits']+=24
        return minus,plus
    def decide(self,x):
        what,unit,equal,gate,entries=x
        u,v,w,y,p,q=self.signs(gate)
        return [*self.ranking(what),*self.ranking(unit),*self.ranking(equal),u,v,*self.greedy(entries),w,y,p,q]
def apply(deps,src,inp,g6,safe,guard,full_path):
    expected=json.loads(read(full_path,FULL))
    read(inp,INPUT);read(g6,G6)
    with tempfile.TemporaryDirectory(dir=HERE)as work:
        td=Path(work);prepare(td,src)
        (td/'guard_features.cjs').write_bytes((HERE/'guard_features.cjs').read_bytes())
        gate=Gate(deps,td)
        proc=subprocess.Popen(['node',td/'guard_walk.cjs',inp,g6,'native'],text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        out=None
        try:
            for line in proc.stdout:
                request=json.loads(line)
                if isinstance(request,dict):out=request;break
                data=gate.decide(request)
                proc.stdin.write(json.dumps(data)+'\n');proc.stdin.flush()
            need(proc.wait()==0 and out,'native replay')
        finally:
            if proc.poll()is None:proc.kill();proc.wait()
    got=validate(out['result'],safe,guard)
    categories=defaultdict(Counter);tot=Counter();same=0
    for old,new in zip(expected['details'],got['details'],strict=True):
        operation,s,h=new
        need(operation==old[0] and h==old[2],'whole trace')
        need(all(s[k]==v for k,v in old[1].items()if not k.startswith('new')),'branch replay')
        categories[operation[0]].update(s);tot.update(s);same+=int(got['base']==h)
    return dict(summary=tot,groups=categories,unchanged_streams=same,trace=out['trace_sha'],
       calls=gate.calls,checks=gate.checks,programs=gate.metadata,compiler=COMPILER,dependencies=PINS,
       full_sha256=FULL,existing=[SAFE,GUARD],details=got['details'])
if __name__=='__main__':
    need(len(sys.argv)==8,'DEPS SRC INPUT G6 SAFE_TRIALS1 GUARD_TRIALS1 FULL')
    print(json.dumps(apply(*map(lambda q:Path(q).resolve(),sys.argv[1:])),sort_keys=True,separators=(',',':')))

"""Post hoc stronger controls and lossless runtime compression; no target access."""
from pathlib import Path
from collections import Counter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pizza_autolex as a
import pizza_machine as m
import pizza_scope as s
from pizza_autorun import read,verify,unpack,pack,write,sha
FIT='c7f3f29554e4b315ef4731594d41d1e9c14857de6507fd111b45797f665e4dfa'

class Compiled:
    """Coarse context -> (possible, rich). Optional fine contexts -> proper submask."""
    def __init__(self,index):
        full=0
        for k in a.ROLES:full|=1<<k
        self.coarse={}
        self.narrow={}
        for q,row in index.items():
            if q[0]:continue
            rich=sum(1<<k for k,v in row.items()if len(v)>=2)&full
            if rich:self.coarse[q[1:]]=(sum(1<<k for k in row),rich)
        for q,row in index.items():
            if not q[0] or sum(map(len,row.values()))<2:continue
            key=q[2:]if q[0]==1 else q[1:3]
            if key not in self.coarse:continue
            possible=sum(1<<k for k in row)
            superset=self.coarse[key][0]
            if possible&~superset:raise ValueError('not nested')
            if possible!=superset:self.narrow[q]=possible
    def vote(self,keys):
        if keys[0][1:]not in self.coarse:return None
        p,r=self.coarse[keys[0][1:]]
        p&=self.narrow.get(keys[1],p)
        p&=self.narrow.get(keys[2],p)
        if p&r and p&(p-1)==0:return p.bit_length()-1
        return None
    def blob(self):return pack([list(self.coarse.items()),list(self.narrow.items())])

def post(d):
    pins=verify(d)
    observed=read(d/'blind/observe.json',pins['observe'])
    query=read(d/'blind/query.json',pins['query'])
    old=read(d/'blind/protected.json',pins['protected'])
    models=unpack(d,FIT)
    patch=models['guard']
    lex=patch.lex
    compiled=Compiled(patch.anchors)
    steps=0;unknown=0;voted=0;b=compiled.blob()
    for t in observed+query+old:
        row=m.lex(t,lex)
        for i,tok in enumerate(row[:-1]):
            steps+=1
            unknown+=int(a.candidate(tok,lex)is not None)
            q=a.features(row,i)
            k=compiled.vote(q)
            voted+=int(k is not None)
            if k!=a.unique_vote(patch.anchors,q):raise ValueError('compression mismatch')
    rec=dict(comment='post hoc diagnostic only',fit=FIT,driver=sha(Path(__file__).read_bytes()),
        compile=dict(bytes=len(b),sha=sha(b),coarse=len(compiled.coarse),fine=len(compiled.narrow),
            all_positions=steps,candidates=unknown,eligible=voted,differences=0),outputs={},rows={})
    banned={a.candidate(tok,lex)for t in old for tok in m.lex(t,lex)}
    W=s.weights()
    for k in ('majority','lexvote'):
        edits={w:r for w,r in models[k].edits.items()if w not in banned}
        op=a.Patch(lex,patch.anchors,edits,{})
        for local in (False,True):
            arm=k+('_guard'if local else '_protected')
            rows=op.rows(query+old,local)
            out=s.streams(rows,lambda ix:W[ix])
            events=[[[z,' '.join(p)] for z,p in row]for row in rows]
            rec['outputs'][arm]=write(d/'blindresult'/(arm+'.json'),[events,out])
            rec['rows'][arm]=len(edits)
    print(write(d/'pizza_autopost.json',rec))
if __name__=='__main__':post(Path(sys.argv[1]))

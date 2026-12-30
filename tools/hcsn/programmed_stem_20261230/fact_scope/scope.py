"""Hand-authored relation requirements and extra coordinates. Never read an answer or chain."""
import sys,json,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'fact_path'))
from model import Reader,Dictionary,Native,Cell,words,manual,pack,sha,temporal
from collections import Counter
from itertools import chain
def read(name):
    for row in (HERE/name).read_text().splitlines():
        if row:yield row.split('|')
def supplements():
    for x,subjects in read('sports.txt'):
        for s in subjects.split(','):yield s,'P641',x
    for i,x,subjects in read('entities.txt'):
        for s in subjects.split(','):yield s,'P'+i,x
def clauses():
    # One proposition per cue family. Ambiguous triggers share the row as alternatives.
    vocab={}
    for terms,triggers in read('clauses.txt'):
        ids=tuple(sorted(map(int,terms.split())))
        for t in triggers.split(','):
            w=words(t)
            assert w and w not in vocab
            vocab[w]=ids
    return vocab
class Demand:
    def __init__(self):
        self.vocab=clauses()
        self.n=max(map(len,self.vocab))
        self.rows={k:1<<j for j,k in enumerate(sorted(set(self.vocab.values())))}
        self.positive={}
        for ids,bit in self.rows.items():
            for i in ids:self.positive[i]=self.positive.get(i,0)|bit
    def see(self,q):
        w=words(q)
        mask=0
        at=0
        while at<len(w):
            for n in range(min(self.n,len(w)-at),0,-1):
                hit=self.vocab.get(w[at:at+n])
                if hit:
                    mask|=self.rows[hit]
                    at+=n
                    break
            else:at+=1
        return mask
    def support(self,path):
        u=0
        for a,r,b in path:u|=self.positive.get(r,0)
        return u
class Filter(Reader):
    def __init__(self,lex,cell,kernels):
        super().__init__(lex,cell,kernels)
        self.demand=Demand()
        self.active=0
        self.tested=0
        self.held=0
    def lookup(self,a):
        valid=[]
        for t in super().lookup(a):
            self.tested+=1
            if self.active&~self.demand.support(t):self.held+=1
            else:valid.append(t)
        return valid
    def read(self,q):
        self.active=0
        z,n,t=self.query(q,('field','flat'))
        self.active=self.demand.see(q)
        f,_,c=self.query(q,('field','flat')) if self.active else (z,n,t)
        def pick(v,k):return v[k][0] if v.get(k) else None
        # Read out a conservative agreement only when two scores share the same path.
        both=f.get('field') and f.get('flat') and f['field'][1]==f['flat'][1]
        x=dict(plain=pick(z,'field'),flat=pick(z,'flat'),
               gate=pick(f,'field'),quiet=pick(f,'flat'),
               agree=pick(f,'field') if both else None,
               double=pick(f,'field') if both and self.active.bit_count()>=2 else None,
               veto=pick(z,'field') if f.get('field')==z.get('field') else None)
        return x,(self.active.bit_count(),n,t,c),f.get('field')

def run(deps,requests,questions,folder):
    requests=sorted(set(map(tuple,requests)))
    base=list(manual())
    extra=list(supplements())
    clock=temporal()
    stats={}
    predictions=[]
    with tempfile.TemporaryDirectory() as work:
        op=Native(deps,Path(work))
        models=[]
        for name,addition in [('base',[]),('extra',extra)]:
            lex=Dictionary([*base,*requests,*addition])
            parent,_=lex.encode(base)
            sr,_=lex.encode(addition)
            writes,skip=lex.encode(requests)
            # Never overwrite a pre-existing prior row with a new heuristic.
            allow={k:v for k,v in sr.items() if k not in parent and k not in writes}
            author=Cell(parent,op)
            old=author.snapshot()
            first,m=author.patch(allow)
            secondary=author.snapshot()
            clean=author.fork()
            second,k=clean.patch(writes)
            new=clean.snapshot()
            reader=Filter(lex,clean,clock)
            models.append((name,reader,author,first,second,old,secondary,new))
            stats[name]=dict(lex=lex.digest,vocab=len(lex.ids),added=m,modified=k,
                     before=sha(old),after_supplement=sha(secondary),after_edit=sha(new),
                     rows=len(clean.weights),clashes=clean.clashes,skipped=skip)
        for i,q in enumerate(questions):
            allpred={}
            diagnostics={}
            for name,r,*_ in models:
                out,counts,trace=r.read(q)
                allpred.update({name+'_'+k:v for k,v in out.items()})
                diagnostics[name]=[counts,trace]
            predictions.append((allpred,diagnostics))
            if (i+1)%3000==0:print(i+1,len(questions),flush=True)
        for name,r,a,first,second,old,secondary,new in models:
            assert r.cell.snapshot()==new and a.snapshot()==secondary
            r.cell.undo(second)
            assert r.cell.snapshot()==secondary
            a.undo(first)
            assert a.snapshot()==old
            stats[name].update(tested=r.tested,inhibited=r.held,rollback=True)
        raw=pack(predictions)+b'\n'
        report=dict(models=stats,program=sha(pack([*extra])),clauses=len(clauses()),edits=sha(pack(requests)),
                  prompts=sha(pack(questions)),count=len(questions),prediction=sha(raw),native=op.meta,calls=op.calls)
        folder.mkdir(exist_ok=True)
        for key,b in [('predicted.json',raw),('receipt.json',pack(report)+b'\n')]:
            file=folder/key
            if file.exists():assert file.read_bytes()==b
            else:
                with file.open('xb') as f:f.write(b)
        print(json.dumps(report,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    home=Path(sys.argv[2])
    run(Path(sys.argv[1]).resolve(),json.loads((home/'requests.json').read_bytes()),
        json.loads((home/'questions.json').read_bytes()),Path(sys.argv[3]))

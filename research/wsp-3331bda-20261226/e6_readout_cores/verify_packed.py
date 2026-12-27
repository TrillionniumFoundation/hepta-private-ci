"""Independent exhaustive two-color checker. No numerical optimization runs here."""
from access import *
from rapid import confirm
from hashlib import sha256
from base64 import b85decode
from lzma import decompress

class Reader:
    def __init__(self,tasks,stream):
        self.tasks=tasks
        self.stream=stream
        self.pos=0
        self.nodes=0
        self.leaves=0
        self.terms=0
        self.peak=0
        self.seen=set()
        self.digest=sha256()
        self.low=None
        self.phase=Counter()
    def next(self):
        v=0
        for k in range(20):
            b=self.stream[self.pos]
            self.pos+=1
            v|=(b&127)<<(7*k)
            if not b&128:return v
        raise ValueError('oversize unsigned value')
    def read_proof(self):
        count=self.next()
        assert 1<=count<=40
        self.phase[count]+=1
        shift=self.next()
        assert 0<=shift<=40
        stages=[]
        for _ in range(count):
            n=self.next()
            assert 1<=n<=5000
            self.terms+=n
            pos=0
            terms=[]
            for _ in range(n):
                pos+=self.next()
                terms.append([pos,self.next()<<shift])
            stages.append(terms)
        return stages
    def visit(self,a,b,last):
        depth=len(a)+len(b)
        assert depth<=len(self.tasks)
        value=self.next()
        if value==0:
            assert last in (1,2)
            ids=a if last==1 else b
            assert ids
            steps=self.read_proof()
            rr=confirm([self.tasks[i] for i in ids],steps)
            assert rr is not None and rr<0
            self.low=-rr if self.low is None else min(self.low,-rr)
            self.digest.update(tag([list(ids),steps,str(rr)]).encode())
            self.leaves+=1
            return
        j=value-1
        assert 0<=j<len(self.tasks) and j not in a+b
        self.seen.add(j)
        self.peak=max(self.peak,depth)
        self.nodes+=1
        self.digest.update(tag([list(a),list(b),j]).encode())
        self.visit(a+(j,),b,1)
        if depth:
            self.visit(a,b+(j,),2)
    def finish(self,report):
        self.visit((),(),None)
        assert self.pos==len(self.stream)
        assert self.digest.hexdigest()==report['digest']
        assert self.nodes==self.leaves==report['stats']['nodes']==report['stats']['exact']
        assert self.peak==report['peak'] and self.terms==report['terms']
        assert sorted(self.seen)==report['tasks']
        assert report['negative'] is True
        return dict(world=tag([t.key for t in self.tasks]),internal=self.nodes,leaves=self.leaves,
              min_negative_magnitude=str(self.low),lengths={str(k):v for k,v in self.phase.items()},
              digest=self.digest.hexdigest(),used=len(self.seen))

def loadstream():
    report=get('packed.json')
    assert 1<=report['parts']<=200
    data=b''.join((OUT/('proof%02d.txt'%i)).read_bytes().strip() for i in range(report['parts']))
    assert len(data)==report['bytes'] and sha256(data).hexdigest()==report['encoded']
    return report,decompress(b85decode(data))

if __name__=='__main__':
    tasks,_=data()
    report,stream=loadstream()
    t=clock()
    result=Reader(tasks,stream).finish(report)
    print(result,float(F(result['min_negative_magnitude'])),(clock()-t)/1.e9,flush=True)
    save('verified.json',result,sys.argv[1])

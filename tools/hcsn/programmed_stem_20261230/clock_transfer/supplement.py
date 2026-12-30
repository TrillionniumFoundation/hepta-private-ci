"""Post-hoc diagnostics only. Frozen run.py and bench.py remain unchanged."""
from run import frozen,make,generator,cases,rename,random,Forest,P,I,permutation,json,sweep,np,ALL,ThetaMemory
from model import FEATURE,BIT
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bench import timed

class Cached(Forest):
    def set(self,t,a):
        cache=self.prepared
        work=super().set(t,a)
        if cache is not None:
            for level in range(work+1):
                index=t>>level
                cache[level][1][index]=FEATURE[self.tree[level][index]]
            self.prepared=cache
        return work

    def attend(self,j,i,beta):
        keys,values=self.prepared[j]
        if not self.local:return super().attend(j,i,beta)
        lo=max(0,i-1)
        hi=min(len(keys),i+2)
        z=np.array([[2*i*beta,beta]])@keys[lo:hi].T
        ex=np.exp(z-z.max())
        return int((((ex/ex.sum())@values[lo:hi])[0]>.5)@BIT)

def evaluate(data,queries):
    f=Cached()
    for v in data:f.add(v)
    f.prepare()
    n=len(data)
    expected=[sweep(data,l,r,x) for l,r,x in queries]
    def read():
        return [f.read(l,r,x,'attention') for l,r,x in queries]
    def modify():
        for i in [n//7,n//3,n//2,0,n-1]:
            for value in (data[i]^1,data[i]):f.set(i,value)
    result={}
    for local in (False,True):
        f.local=local
        y=read()
        assert y==expected
        result['local' if local else 'dense']=sum(a==b for a,b in zip(y,expected,strict=True))
        result['local_us' if local else 'dense_us']=timed(read,len(queries))
    shadow=data.copy()
    for i in [n//7,n//3,n//2,0,n-1]:
        for value in (data[i]^1,data[i]):
            f.set(i,value)
            shadow[i]=value
            assert f.tree==make(shadow).tree
            assert all(np.array_equal(v,FEATURE[np.asarray(r,dtype=int)]) for (_,v),r in zip(f.prepared,f.tree,strict=True))
            for local in (False,True):
                f.local=local
                assert f.read(i,n,0,'attention')==sweep(shadow,i,n,0)
    result['incremental_edit_us']=timed(modify,10)
    return result

def erased():
    swap=permutation([0,2,1])
    mem=ThetaMemory(backend='hia')
    for a,b in ((I,swap),(I,I)):
        mem.step(.5*ALL[[a,b]].reshape(2,9),dt=.27)
    after=0
    identical=None
    while np.any(mem._state):
        mem.step(np.zeros((2,9)),dt=.27)
        after+=1
        if identical is None and np.array_equal(mem._state[0],mem._state[1]):identical=after
        assert after<=1<<23
    assert identical is not None
    p=[I,I]+[0]*after
    q=[swap,I]+[0]*after
    answers=[make(v).read(0,2,1) for v in [p,q]]
    assert answers==[2,4] and np.array_equal(mem._state,np.zeros((2,9,27)))
    return dict(first_equal_after_zero_steps=identical,all_zero_after_zero_steps=after,
        prefix_query_length=2,outputs=answers,hia_calls=mem.native_calls,
        state_values_each=243,history_length=2+after)

def run():
    frozen()
    panels=[]
    for n in [31,257,4093]:
        for mixed in (False,True):
            r=random.Random(947+n)
            p=[r.choice(P) for _ in range(n+1)]
            tape=generator(n,mixed)
            questions=cases(n)
            shifted=[rename(v,p[i],p[i+1]) for i,v in enumerate(tape)]
            mapped=[(a,b,p[a][x]) for a,b,x in questions]
            panels.append(dict(n=n,mixed=mixed,plain=evaluate(tape,questions),renamed=evaluate(shifted,mapped)))
    return dict(post_hoc=True,panels=panels,erased=erased())
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=1))

"""Integer reference, enumerative stress, cross-version compatibility and ABI checks."""
from pathlib import Path
import sys,random,itertools,ctypes as C,hashlib,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from room_native import Kernel,WIDTHS,N,M,pack_array,load_at,PINS
from room_generate import LIMITS,offset,B,comb
import room_memory as ref

def plain(state):
    last,p=state
    return last+sum(x<<(4*i) for i,x in enumerate(p,1))
def alternative(state):
    last,p=state
    return last+10*sum((x-int(x>i))*9**(i-1) for i,x in enumerate(p,1))
def archive(r):
    if r<=9:return 0
    if r<offset(2):return r-9
    k=max(i for i in range(2,10) if r>=offset(i))
    width=B(9-k)
    a,b=divmod(r-offset(k),width)
    return offset(k,True)+(a//k)*width+b
def inspect(K,code):
    last,p=ref.unrank(9,code)
    assert ref.rank((last,p))==code
    expected=[(code,y) for y in (last,*p)]
    queries=[(10,i)for i in range(10)]
    for mode in ('room31','fast31'):
        assert K.run(mode,code,queries)==expected,(mode,code)
    for seed in ((2*code-1,2*code) if code else (0,)):
        answers=[(seed,y)for y in (last if seed%2 else 0,*p)]
        for mode in ('room32','fast32'):
            assert K.run(mode,seed,queries)==answers,(mode,code)
    frozen=archive(code)
    f=[(frozen,y)for y in p]
    assert K.run('roomfreeze',code,queries[1:])==f
    assert K.run('roomread',frozen,queries[1:])==f
def cases():
    points={0,1,8,9,10,11,N-2,N-1,*[offset(i)+j for i in range(2,10) for j in (-2,-1,0,1,2)]}
    csets=0
    for k in range(2,10):
        L=offset(k)
        step=k*B(9-k)*(k-1)**k
        for c in range(comb(9,k)):
            csets+=1
            points.update((L+step*c,L+step*(c+1)-1,L+step*c+step//2))
        # Force every chain-length boundary, every possible last index,
        # extremes of the digit code and of the subset ordinal.
        n=9-k
        heads=[0];z=1
        for t in range(2,n+1):
            heads.append(z);z+=ref.perm(n,t);heads.append(z-1)
        assert z==B(n)
        for a in [0,(k-1)**k*comb(9,k)-1]:
            for last in range(k):
                for h in heads:
                    points.add(L+(a*k+last)*B(n)+h)
    z=10
    for t in range(2,10):
        points.add(z);z+=ref.perm(9,t);points.add(z-1)
    assert z==offset(2)
    return sorted(points),csets
def exhaustive(K):
    states=ref.bfs(5,'skip')
    embed=lambda st:(st[0],st[1]+(0,0,0,0))
    ranks={s:ref.rank(embed(s))for s in states}
    cases=0
    for st,r in ranks.items():
        last,p=embed(st)
        archive_rank=archive(r)
        assert K.run('roomread',archive_rank,[(10,i) for i in range(1,10)])==[(archive_rank,y) for y in p]
        for y in range(6):
            move=ref.step(st,y)
            d=ranks[move]
            query=1+(y%5)
            assert K.step('room31',r,y,query)==(d,move[1][query-1])
            for marker in ((1,0) if r else (0,)):
                seed=2*r-marker
                assert K.step('fast32',seed,y,0)==(2*d-int(y!=0),y)
            cases+=1
    return dict(full_states=len(ranks),edges=cases,all_frozen_outputs=9*len(states))
def debruijn(size,n):
    a=[0]*(size*n+1);out=[]
    def gen(t,p):
        if t>n:
            if n%p==0:out.extend(a[1:p+1])
        else:
            a[t]=a[t-p];gen(t+1,p)
            for j in range(a[t-p]+1,size):
                a[t]=j;gen(t+1,t)
    gen(1,1)
    return out+out[:n-1]
def trace(K,rng):
    w=debruijn(11,4)
    assert len(set(tuple(w[j:j+4])for j in range(len(w)-3)))==11**4
    symbols=[0,10,0,1,1,0,0,1,10,2,0,2]+w+[rng.randrange(11)for _ in range(32768)]
    cmds=[(y,i%10)for i,y in enumerate(symbols)]
    outputs={key:K.run(key,0,cmds)for key in WIDTHS if key not in ('roomread','roomfreeze')}
    state=ref.init(9)
    first_dense=None
    current=0
    for i,(event,target) in enumerate(cmds):
        if event!=10:
            current=event
            state=ref.step(state,event)
        last,p=state
        expected=p[target-1] if target else last
        full=p[target-1] if target else current
        rank=ref.rank(state)
        if rank>=offset(9) and first_dense is None:first_dense=i
        if first_dense is not None:assert rank>=offset(9)
        for key in ('room31','fast31'):
            assert outputs[key][i]==(rank,expected),(i,key,rank,expected,outputs[key][i])
        for key in ('room32','fast32'):
            assert outputs[key][i]==(2*rank-int(current!=0),full),(i,key)
        raw=plain(state)
        assert outputs['plain40'][i]==(raw,expected)
        assert outputs['plain41'][i]==(2*raw-int(current!=0),full)
        assert outputs['radix32'][i]==(alternative(state),expected)
    assert first_dense is not None
    for key,rows in outputs.items():
        # Streaming resume after arbitrary chunk boundaries.
        begin=seed=0
        while begin<len(rows):
            end=min(len(rows),begin+rng.randrange(1,300))
            chunk=K.run(key,seed,cmds[begin:end])
            assert chunk==rows[begin:end]
            begin=end;seed=chunk[-1][0]
    return dict(rows=len(cmds),covered_event_4grams=11**4,first_dense_index=first_dense,
              comparisons=len(outputs)*len(cmds),chunked_replay=True)
def invalid(K):
    fail=0
    for mode,limit in LIMITS.items():
        for seed,y,q in [(limit,10,1),((1<<64)-1,10,1)]:
            try:K.step(mode,seed,y,q)
            except ValueError:fail+=1
            else:raise AssertionError((mode,seed))
        x=(C.c_uint64*2)(0,26);dest=(C.c_uint64*2)()
        for ins,outs in [(8,0),(16,0),(16,7),(15,7),(16,16)]:
            assert K.fn[mode](x,ins,dest,outs)==1;fail+=1
        for value in (11,16*10,1<<63):
            x[1]=value
            assert K.fn[mode](x,16,dest,8)==1;fail+=1
    for name in ('roomfreeze','roomread'):
        for y,q in ((0,1),(1,1),(10,0)):
            try:K.step(name,0,y,q)
            except ValueError:fail+=1
            else:raise AssertionError('frozen mode accepts update')
    return fail
def main():
    K=Kernel(sys.argv[1]);rng=random.Random(202612290911)
    points,n=cases()
    for r in points:inspect(K,r)
    print('partition boundaries',len(points),n,flush=True)
    for _ in range(4096):
        r=rng.randrange(N)
        inspect(K,r)
        st=ref.unrank(9,r)
        y=rng.randrange(10);t=rng.randrange(1,10)
        move=ref.step(st,y);d=ref.rank(move)
        assert K.step('fast31',r,y,t)==(d,move[1][t-1])
        assert K.step('fast32',2*r,y,t)==(2*d-int(y!=0),move[1][t-1])
    print('random states',4096,flush=True)
    extreme=[(1,0)]*131071
    assert K.run('fast32',0,extreme)==[(1,1)]*len(extreme)
    report=dict(elf=PINS,N=N,M=M,dense_first=offset(9),all_C_subsets=n,
                partition_witnesses=len(points),random_states=4096,max_call=len(extreme),
                invalid_requests=invalid(K),small=exhaustive(K),stream=trace(K,rng))
    packed={}
    for mode,width in WIDTHS.items():
        codes=[0,LIMITS['roomread' if mode=='roomfreeze' else mode]-1]+[
            rng.randrange(LIMITS['roomread' if mode=='roomfreeze' else mode])for _ in range(4094)]
        buffer=pack_array(codes,width)
        assert all(x==load_at(buffer,width,i) for i,x in enumerate(codes))
        packed[mode]=len(buffer)
    report['bytes_for_4096']=packed
    report['sources']={f:hashlib.sha256((HERE/f).read_bytes()).hexdigest()for f in
                       ('room_validate.py','room_native.py','room_memory.py','room_generate.py','room9.hepta')}
    print(json.dumps(report))
    (HERE/'room_validation.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()

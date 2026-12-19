"""Inline a one-test receiver into a 21-bit device program; no additional reads."""
from trees import *
from intent import SETS,device,inject
from fuse import INITIAL,MEANING
from collections import Counter
import re
MASK=(1<<21)-1
BADCODES=3<<16
def meaning(i):
    return ((i%2)<<14)|(1<<(17,15,16)[i//2])
def compile_tree(model,original):
    assert model['groups']==4
    raw=original.decode().splitlines()
    rows=['hia-asm.v1 hepta.hia.program.v6 circuit']+raw[1:4]
    def emit(s,ty='u32'):
        name='v'+str(len(rows)-4)
        rows.append(f'  {name}:{ty} = {s}')
        return name
    def value(n):return emit('const() '+json.dumps(dict(value=int(n)),separators=(',',':')))
    def mask(n):return emit('bit.and(x,'+value(n)+')')
    def eq(a,v):return emit('compare.eq('+a+','+value(v)+')','bool')
    def mux(b,u,v):return emit('select('+b+','+u+','+v+')')
    def encode_tree(t):
        if type(t)==int:return value(meaning(t))
        bit,left,right=t
        assert bit in (0,12)
        return mux(eq(mask(1<<bit),0),encode_tree(left),encode_tree(right))
    label=mask(3<<14)
    intent=encode_tree(model['forest'][3])
    for j in (2,1,0):
        intent=mux(eq(label,j<<14),encode_tree(model['forest'][j]),intent)
    v=emit('bit.or('+mask(MASK^MEANING)+','+intent+')')
    v=mux(eq('x',INITIAL),'x',v)
    # Inputs with nonzero reserved slots or high bits must yield zero.
    bad=(2**32-1)^(MASK^BADCODES)
    v=mux(eq(mask(bad),0),v,value(2**21))
    offset=len(rows)-4
    for row in raw[4:]:
        row=re.sub(r'\bv(\d+)\b',lambda m:'v'+str(int(m[1])+offset),row)
        rows.append(re.sub(r'\bx\b',v,row))
    return ('\n'.join(rows)+'\n').encode()

def check(fn,actor_table,model):
    x=np.arange(1<<21)
    intent=np.zeros(len(x),np.int64)
    for tag,t in enumerate(model['forest']):
        idx=((x>>14)&3)==tag
        if type(t)==int:intent[idx]=meaning(t)
        else:intent[idx]=np.where(x[idx]>>t[0]&1,meaning(t[2]),meaning(t[1]))
    index=(x&~MEANING)|intent
    index[INITIAL]=INITIAL
    correct=actor_table[index]
    correct[(x&BADCODES)!=0]=0
    answer=np.fromiter(map(fn,range(1<<21)),dtype=np.int64,count=len(x))
    assert np.array_equal(answer,correct)
    for j in (2**21,2**31,2**32-1):
        assert fn(j)==0
    return hashlib.sha256(answer.astype('<u2').tobytes()).hexdigest()

def verify(s,actor,fn,model):
    # Unlike the standalone channel, the fused program reads the post-reseat state.
    # Only bit 0 and bit 12 are used; compare these to the initial state on every trace.
    totals={}
    for group in ('train','test','extra'):
        for shift in (False,True):
            c=Counter()
            for k in s.groups[group]:
                extra=SETS[s.goal(k)[0]] if shift else ()
                first=sensors(s,k,shift)
                for code in range(4):
                    dest,reads=apply(model['forest'][code],first)
                    w=inject(s,k,extra)
                    seq,n=device(w,GOALS[dest],actor)
                    ref=s.score(w,k)
                    other=inject(s,k,extra)
                    obs=[]
                    def drive(x):
                        if x==INITIAL:return fn(x)
                        assert x&MEANING==1<<17
                        assert all(first[j]==(x>>j&1) for j in (0,12))
                        obs.append(x)
                        return fn((x&~MEANING)|(code<<14))
                    out,m=device(other,GOALS[0],drive)
                    assert seq==out and m==n and ref==s.score(other,k) and len(obs)<=1
                    c.update(paths=1,early=int(not obs),success=int(ref),writes=len(seq),reads=n)
            totals[group+('/joint' if shift else '/original')]=dict(c)
            print(group,shift,c,file=sys.stderr,flush=True)
    return totals
def program(tau,hepta,folder):
    s=Suite(tau)
    src=(T/'evidence/merged.hia').read_bytes()
    rows=json.loads((D/'balanced.json').read_bytes())['models']
    chosen=json.loads((D/'chosen.json').read_bytes())['choices']['kept0']
    assert chosen=='1x1'
    model=rows['1/-1']['rules']['4x1']
    out={}
    with tempfile.TemporaryDirectory() as work:
        tmp=Path(work)
        build=compiler(hepta,tmp)
        actor,h=build(tmp/'actor.so',src)
        assert h==json.loads((HERE/'evidence/results.json').read_bytes())['machine']
        table=np.fromiter(map(actor,range(1<<21)),np.int64)
        compiled=compile_tree(model,src)
        if folder:(Path(folder)/'inline.hia').write_bytes(compiled)
        else:assert compiled==(D/'inline.hia').read_bytes()
        fn,d=build(tmp/'inline.so',compiled)
        out.update(decoder=chosen,machine=d,exhaustive=2**21,
            outputs=check(fn,table,model),program_sha256=hashlib.sha256(compiled).hexdigest())
        out['paired']=verify(s,actor,fn,model)
    return out
if __name__=='__main__':
    print(json.dumps(program(sys.argv[1],sys.argv[2],sys.argv[3] if len(sys.argv)>3 else None),indent=2,sort_keys=True))

"""Synthetic controls, independent of questions, reference predictions and scores."""
from pathlib import Path
import sys,tempfile,json,operator,random,itertools
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from peer_code import tails,encode,decode,peers
from typed_replay import TYPED,G6,need,value,read,build

def score(w,k,m):return sum(z for i,z in enumerate(w[k]) if m&(1<<i))
def pack(a):return sum(1<<x for x in a)
def state(x,n):return {i for i in range(n)if x&(1<<i)}
def reference(w,x):
    n=x[0];rows=set(range(n))
    old,prior,common,union,orig,valid=[state(v,n)for v in x[1:7]]
    a,either,implied,these,compare,implicit,same,other,excl,exc,opened,neg,ext=x[7:20]
    op,dir,listed,metric,floor,threshold,zero,defined,after,missing,vflag,mark,sign,numeric=x[20:34]
    groups,ranks,rounds=[x[i::3][:n]for i in range(34,37)]
    rel=(union if either or not common else common)if a else rows
    flags=[implied,these,compare,implicit,same,not a,len(old)==1,a,a and bool(old&rel),other or excl,opened and not these,True]
    use=pack(j for j,v in enumerate(flags)if v)
    partial=bool(old and old!=rows)
    subset=bool(partial and score(w,'use',use)>0 and (not a or old&rel))
    older=len(prior)>len(old) and bool(old&prior)
    scope=(prior if older else rows)if other or excl else(old if subset else rows)
    ans=(rel&scope or rel)if a else scope
    stages=[rel,scope,ans]
    if neg and a and op==3 and not ext:ans=scope-ans
    stages.append(ans)
    if (other or excl)and not same:ans=scope-ans if a and exc else ans-old
    stages.append(ans)
    expand=bool(same and (a and rel or partial))
    peers=set();recover=False
    if expand:
        src=rel if a else old
        keys={groups[i]for i in src}-{0}
        peers={i for i in rows-src if groups[i]in keys}
        if peers:ans=peers
        elif not(a or other or excl):ans=old;recover=True
    stages.append(ans)
    if op!=3:
        f={-2:operator.le,-1:operator.lt,0:operator.eq,1:operator.gt,2:operator.ge}[op]
        v=rounds if floor else ranks
        ans={i for i in ans if ranks[i]and f(v[i],threshold)!=neg}
    elif ext and ans and not same:
        peak=max if dir==1 else min
        ranked={i for i in ans if ranks[i]}
        if listed or not metric or not ranked:ans={peak(ans)}
        else:
            threshold=peak(ranks[i]for i in ranked)
            ans={i for i in ranked if ranks[i]==threshold}
    elif not same and not a:
        if (defined or after)and missing and score(w,'valid',vflag)>0 and not opened:
            ans=ans-valid if neg else ans&valid
        elif mark and numeric:
            ans={i for i in ans if ranks[i]and ((ranks[i]>zero)-(ranks[i]<zero))==sign}
    final=ans or (old if old and not a and not compare else orig or rel or rows)
    return tuple(map(pack,stages))+(int(expand),int(bool(peers)),int(recover),int(subset),int(older),use,pack(ans),pack(final))

def partitions(n,p=()):
    if len(p)==n:yield p;return
    for i in range(max((0,*p))+2):yield from partitions(n,p+(i,))
def base(n):
    z=[0]*124
    z[0]=n;z[20]=3;z[25]=z[26]=1
    return z
def run(deps,prior,typed):
    w={**json.loads(read(prior,G6))['weights'],**json.loads(read(typed,TYPED))['weights']}
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        api={}
        for key in ['typedrow','typedfilter','typedunit','typedanswer','typedpair']:
            api[key]=build(deps,tmp,key,w)[0]
        def evaluate(x):
            a=value(api['typedrow'],*x)
            b=value(api['typedfilter'],*x,a[0],a[5])
            need((*a,*b)==reference(w,x),'independent rows')
            return (*a,*b)
        counts=Counter();bell={}
        # Restricted-growth strings, with class 0 reserved for missing.
        for n in range(1,7):
            codebook={};tests=0
            for tags in partitions(n):
                sig=[];word=encode(tags);parsed=decode(n,word);tests+=1
                x=base(n);x[7]=x[13]=1
                for i,t in enumerate(tags):x[34+3*i]=t
                for m in range(1,1<<n):
                    x[3]=x[4]=m
                    actual=evaluate(x)
                    want={i for i in range(n)if i not in state(m,n) and tags[i] and
                          any(tags[j]==tags[i] for j in state(m,n))}
                    need(actual[5]==(pack(want)or m),'peer class')
                    counts['equality_partitions_and_sources']+=1
                    need(want==peers(parsed,state(m,n)),'partition decode')
                    if m&(m-1)==0:sig.append(actual[5]if actual[7]else 0)
                need(codebook.setdefault(word,tuple(sig))==tuple(sig),'ambiguous')
            size=tails(n,0)
            need(tests==tails(n+1,0) and len(set(codebook.values()))==len(codebook)==size,'Bell')
            bell[n]=dict(tagged=tests,distinct=size,bits=(size-1).bit_length())
        # All current and prior masks crossed with anchors and exclusions on three rows.
        for old,prior,source in itertools.product(range(8),repeat=3):
            for flags in range(32):
                x=base(3);x[1:5]=[old,prior,source,source];x[7]=int(bool(source))
                for j,i in enumerate((9,13,14,16,18)):x[i]=(flags>>j)&1
                x[34],x[37],x[40]=1,1,2
                evaluate(x);counts['scope_grid']+=1
        # Conditions independent of natural text reachability, legal finite input domain.
        rng=random.Random(158731)
        bit=lambda:rng.randrange(2)
        for rep in range(6000):
            n=1+rep%30;z=base(n)
            z[1:7]=[rng.randrange(1<<n)for _ in range(6)]
            z[4]|=z[3]
            z[7:20]=[bit()for _ in range(13)]
            z[20]=rng.randrange(-2,4);z[21]=rng.choice([-1,1])if z[19]else 0
            z[22:25]=[bit()for _ in range(3)]
            z[25:27]=[rng.randrange(1,64)for _ in range(2)]
            z[27:30]=[bit()for _ in range(3)]
            z[30:34]=[rng.randrange(4096),bit(),rng.randrange(-1,2),bit()]
            for i in range(n):
                y=rng.randrange(64);z[34+3*i:37+3*i]=[rng.randrange(n+1),y,rng.randrange(y+1)]
            evaluate(z);counts['numeric_mixed']+=1
            n=rep%10+1
            unit=[(rng.randrange(4096),rng.randrange(84),rng.randrange(4096))for _ in range(10)]
            ans=[(rng.randrange(4096),rng.randrange(4096),bit(),rng.randrange(-36,36))for _ in range(10)]
            pair=[rng.randrange(4096)for _ in range(10)]
            us=[score(w,'unit',m)+b for m,b,q in unit]
            es=[score(w,'eq',q)+4*(q&1)-(0 if q&8 else 40)for m,b,q in unit]
            vs=[score(w,'what',m)+c*score(w,'owner',u)+b for m,u,c,b in ans]
            def peak(v):return max(range(n),key=v.__getitem__)
            need(value(api['typedunit'],n,*itertools.chain(*unit))==(peak(us),peak(es),*us,*es),'unit')
            need(value(api['typedanswer'],n,*itertools.chain(*ans))==(peak(vs),*vs),'answer')
            selected=pack(i for i,m in enumerate(pair[:n])if i==peak(vs) or
                           score(w,'pair',m)>0 and (m&128 or (m&11)==3))
            need(value(api['typedpair'],n,peak(vs),*pair)==(selected,),'pair')
            counts['column_triples']+=1
        # Two explicit insufficiency witnesses. In the first, merging unequal IDs
        # changes the whole final set. In the second, collapsing adjacent ranks
        # changes a strict maximum into a tie.
        x=base(3);x[7]=x[13]=1;x[3]=x[4]=1
        x[34],x[37],x[40]=1,2,2
        before=evaluate(x)[-1];x[37]=1;after=evaluate(x)[-1]
        y=base(3);y[19]=y[21]=y[23]=1;y[35]=1;y[38]=2;y[41]=3
        a=evaluate(y)[-1];y[41]=2;b=evaluate(y)[-1]
        need((before,after,a,b)==(1,2,4,6),'lossy witnesses')
        for i,v in [(0,0),(0,31),(1,8),(4,-1),(18,2),(20,4),(21,2),(26,0),(30,4096),(34,31),(35,64),(36,-1)]:
            x=base(3);x[i]=v
            out=api['typedrow'](*x)
            need(out[-1]==1 and not any(out[:-1]),'rejection')
            counts['invalid_contracts']+=1
        size=tails(30,0)
        for z in [0,1,size-2,size-1]+[rng.randrange(size)for _ in range(4096)]:
            need(encode(decode(30,z))==z,'large roundtrip')
            counts['large_roundtrips']+=1
        bell[30]=dict(distinct=size,bits=(size-1).bit_length())
        return dict(peer_capacity=bell,seed=158731,counts=counts,coarsen_labels=[before,after],coarsen_ranks=[a,b])
if __name__=='__main__':
    need(len(sys.argv)==4,'DEPS G6_WEIGHTS TYPED_WEIGHTS')
    print(json.dumps(run(*[Path(s).resolve()for s in sys.argv[1:]]),sort_keys=True,separators=(',',':')))

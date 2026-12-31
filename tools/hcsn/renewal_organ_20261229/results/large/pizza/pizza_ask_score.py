"""Independent set enumeration of hidden role candidates and reachability. Aggregates only."""
from pathlib import Path
from collections import defaultdict,Counter
import hashlib,json,sys,itertools
INPUT='46c20effbe1e468dfd8e273744c45ec59218aed1dfebf0a35e3b9f4a8546989a'
SEAL='42d4ecb6b877108028c283ebfea0dc5f3f9dc2dc3c41c7ae44e539f5c68e94f1'
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok):
    if not ok:raise ValueError('verification')
def read(path,pin):
    b=path.read_bytes();require(sha(b)==pin)
    return json.loads(b)
def serial(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
ROLE=(5,4,9,7)
AXES=((5,4),(5,9))
def expected(case,method,what,tr,alternate,n):
    alive={k:0 for j,k in enumerate(ROLE)if what>>j&1}
    tolerance=int(method in ('robust2','two_full'))
    successes=[];cost=bits=0
    limit=0 if method=='none'else 1 if method in ('one_full','active1','fixed')else 2
    for t in range(1,limit+1):
        if method in ('one_full','two_full'):axis=None
        elif method in ('fixed_twice','fixed'):axis=set(AXES[0])
        else:
            def peak(c):return max(len(set(c)&set(alive)),len(set(alive)-set(c)))
            axis=set(min(AXES,key=peak))
        cost+=1;bits+=1+int(axis is None)
        if case=='silent'or case=='miss'+str(t)or case=='quarter'and (n//(4**(t-1)))%4==0:continue
        if case in ('vague','other_word','stale')or(case=='replay'and t==2):
            return (0,cost,bits)
        truth=alternate if case=='joint'else tr
        flip=case=='flip'+str(t)
        if axis is None:compatible={alternate if flip else truth}
        else:
            half=(truth in axis)!=flip
            compatible=axis if half else set(ROLE)-axis
        alive={k:v+(k not in compatible)for k,v in alive.items()if v+(k not in compatible)<=tolerance}
        if not alive:break
        if method=='active2'and len(alive)==1:break
    return (next(iter(alive))if len(alive)==1 else 0,cost,bits)
def capacity():
    # Enumerate all depth-two trees of the two binary attributes, including repeat branches.
    # At most one bit flip. Erasures leave the candidate unchanged and cannot improve this upper bound.
    report={}
    groups=list(itertools.combinations(ROLE,2))+[ROLE]
    for values in groups:
        clean=robust=0
        for a,b,c in itertools.product(AXES,repeat=3):
            valid=Counter()
            votes=defaultdict(set)
            for u in values:
                for flip in (0,1,2):
                    x=int((u in a)!=(flip==1))
                    y=int((u in (c if x else b))!=(flip==2))
                    votes[x,y].add(u)
                    if flip==0:valid[x,y]+=1
            clean=max(clean,len(valid))
            robust=max(robust,sum(n for sig,n in valid.items()if len(votes[sig])==1))
        report.setdefault(str(len(values)),[]).append([clean,robust])
    require(all(tuple(x)==(2,2)for x in report['2'])and report['4']==[[4,0]])
    return report
def evaluate(d):
    source=read(d/'pizza_ask_input.json',INPUT)
    seal=read(d/'pizza_ask_seal.json',SEAL)
    require(seal['inputs']==INPUT)
    x=read(d/'visible.json',source['visible'])
    y=read(d/'private/predictions.json',seal['predictions'])
    truth=read(d/'private/key.json',source['oracle'])
    require(x==[v[0]for v in truth])
    empirical=defaultdict(set)
    for q,k,alt,j in truth:
        empirical[serial(q)].add(k)
        require(k!=alt and q['possible']&(1<<ROLE.index(k))and q['possible']&(1<<ROLE.index(alt)))
    require(len(empirical)==192 and Counter(map(len,empirical.values()))=={2:96,4:96})
    stats={};checked=0
    for case in source['environments']:
        methods={}
        for name in source['policies']:
            output=y[case][name]
            require(len(output)==len(x))
            counts={'2':Counter(),'4':Counter(),'all':Counter()}
            for i,(word,key,alt,n)in enumerate(truth):
                k,c=output[i]
                ref,price,cap=expected(case,name,word['possible'],key,alt,n)
                require(k==ref and price==c.get('requests',0) and cap==c.get('capacity',0))
                checked+=1
                if name in ('robust2','two_full')and case!='joint':require(k in (0,key))
                for mode in ('all',str(word['possible'].bit_count())):
                    counts[mode].update(n=1,correct=int(k==key),wrong=int(k!=key and k!=0),empty=int(k==0),
                                        asks=price,max_bits=cap,silent=c.get('silent',0),rejected=c.get('malformed',0),
                                        received=c.get('received_capacity',0))
            methods[name]={g:[v[k]for k in ('n','correct','wrong','empty','asks','max_bits','silent','rejected','received')]for g,v in counts.items()}
        stats[case]=methods
    require(checked==seal['episodes']==55296)
    return dict(sha=sha(Path(__file__).read_bytes()),checked=checked,seal=SEAL,comparisons=stats,observation_groups=len(empirical),
                limits=capacity(),columns=['n','correct','wrong','empty','requests','requested_max_bits','silent_requests','bad_frames','received_max_bits'])
if __name__=='__main__':
    d=Path(sys.argv[1]);z=evaluate(d)
    b=serial(z)
    with (d/'pizza_ask_score.json').open('xb')as f:f.write(b)
    print(sha(b),z['limits'])
    for name,item in z['comparisons'].items():
        print(name,' '.join(k+':'+str(v['all'][1:3])for k,v in item.items()))

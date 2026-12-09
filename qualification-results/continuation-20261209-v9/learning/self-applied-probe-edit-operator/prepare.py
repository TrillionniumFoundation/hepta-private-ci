"""Generate bounded worlds and an exact table of real software outcomes available equally to all arms."""
import itertools,json,math,random,sys,time
from pathlib import Path
from functions import run
from game import TRAIN,TEST,digest,encoded,features,save,seed_from
S=Path(__file__).resolve().parent

def inputs(r):
    a=r.choice([-4,-3,-2,-1,1,2,3,4]);b=r.choice([-3,-1,0,1,3]);n=r.randint(3,6)
    pool=[[],[a],[0],[a]*r.randint(2,5),[0]*r.randint(2,5),list(range(b,b+n)),list(reversed(range(b,b+n))),
          [a,b,a],[b,a],[0,b,0,a],[b,-b,0],[a,-a,a,-a],[a,b,0,b],r.choices(range(-4,5),k=n)]
    return r.sample(pool,6),r.choice(pool)
def prepare(out,part):
    out.mkdir();private=out/'owner';private.mkdir();public=out/'public';public.mkdir()
    seed=(S/(part+'-SEED.bin')).read_bytes();r=seed_from(seed,'public-objects');rr=seed_from(seed,'private-operators')
    panels=[];pub={};own={};calls=0
    start=time.perf_counter_ns();after=time.process_time_ns()
    for f in TRAIN if part.startswith('dev') else TEST:
        for e in range(1 if part.startswith('dev') else 8):
            panel={'family':f,'episode':e}
            for stage,k in [('cal0',4),('cal1',4),('eval',8)]:
                ids=[]
                for i in range(k):
                    ident=f+'-'+str(e)+'-'+stage+'-'+str(i)
                    args,q=inputs(r);named=r.sample(range(6),5);target=rr.choice(named)
                    table=[[run(f,h,a) for h in named] for a in args];qo=[run(f,h,q) for h in named];calls+=35
                    pub[ident]=dict(family=f,probes=args,query=q,named=named,public_probe_table=table,public_query_table=qo,
                                    features=[features(a,row,qo) for a,row in zip(args,table,strict=True)])
                    own[ident]=dict(family=f,probes=args,query=q,hidden_impl=target)
                    ids.append(ident)
                panel[stage]=ids
            panels.append(panel)
    p=save(public/'WORLDS.json',pub);h=save(private/'WORLD-OWNERS.json',own);f=save(out/'PANELS.json',panels)
    return dict(seed_commitment=digest(seed),public=p,private=h,panels=f,public_reference_operations=calls,worlds=len(pub),reference_cpu_ns=time.process_time_ns()-after,prepare_wall_ns=time.perf_counter_ns()-start)
if __name__=='__main__':print(prepare(Path(sys.argv[1]),sys.argv[2]))

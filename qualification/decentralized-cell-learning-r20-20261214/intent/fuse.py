"""Share observations across two native Cell programs in one local turn."""
from intent import (np, argparse, GOALS, Suite, HERE, T, Path, json, hashlib, device, inject,
                    SETS, run, compiler, tempfile)
from edge import BOOK, load
from repair import features
from world import observe, ACTIONS
from collections import Counter

INITIAL=(1<<1)|(1<<19)
MEANING=15<<14

def pack(x):
    return (x&((1<<14)-1))|((x>>18)<<14)

def read(x):
    return sum(int(b)<<j for j,b in enumerate(x.values()))

def combined(z,code,decoder,actor):
    if not 0<=code<4:raise ValueError('bad message')
    seen=[]
    class Proxy:
        def __getattr__(self,k):return getattr(z.user_tools,k)
        def check_network_status(self):
            v=z.user_tools.check_network_status()
            seen.append('Connection: connected' in v)
            return v
    class Host:
        tools=z.tools
        user_tools=Proxy()
        def sync_tools(self):z.sync_tools()
    obs=[]
    def joint(x):
        if x==INITIAL:
            assert len(seen)==1
            return actor(x)
        assert len(seen) in (1,2) and x&MEANING==1<<17
        initial=(x & ~(1<<18))|(int(seen[0])<<18)|(int(len(seen)==2)<<1)
        msg=decoder(4*pack(initial)+code)
        assert 0<=msg<6 and BOOK[msg]==code
        obs.append((pack(initial),msg))
        goal,foreign=GOALS[msg]
        semantic=(int(foreign)<<14)|(1<<dict(data=15,mms=16,service=17)[goal])
        return actor((x&~MEANING)|semantic)
    seq,n=device(Host(),GOALS[0],joint)
    return seq,n,obs

def test(s,decoder,actor,parts):
    summary={}
    for part in parts:
        for shift in (False,True):
            counts=Counter()
            digest=hashlib.sha256()
            for k in s.groups[part]:
                idx=SETS[s.goal(k)[0]] if shift else ()
                z=inject(s,k,idx)
                initial=pack(read(features(GOALS[0],observe(z))))
                for code in range(4):
                    msg=decoder(4*initial+code)
                    # Run the previous standalone decoder with a fresh device.
                    w=inject(s,k,idx)
                    snapshot=pack(read(features(GOALS[0],observe(w))))
                    assert initial==snapshot
                    seq,n=device(w,GOALS[msg],actor)
                    ok=s.score(w,k)
                    world=inject(s,k,idx)
                    seq2,m,obs=combined(world,code,decoder,actor)
                    assert seq==seq2 and n==m and ok==s.score(world,k),(k,shift,code)
                    if obs:assert obs==[(initial,msg)],(k,obs,initial,msg)
                    counts.update(trials=1,device_reads=n,retired_reads=13,
                        decoded=int(bool(obs)),early_return=int(not obs),success=int(ok),
                        writes=len(seq),after_reseat=int('reseat_sim_card' in seq and bool(obs)))
                    digest.update(json.dumps([seq,n,ok],separators=(',',':')).encode()+b'\n')
            summary[part+('/joint' if shift else '/original')]=dict(counts,sha256=digest.hexdigest())
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('tau')
    p.add_argument('hepta')
    p.add_argument('parts',nargs='+',choices=['train','test','extra'])
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        build=compiler(a.hepta,tmp)
        dec,digest=build(tmp/'decoder.so',(HERE/'native/decoder.hia').read_bytes())
        fn,sha=build(tmp/'merged.so',(T/'evidence/merged.hia').read_bytes())
        pins=json.loads((HERE/'native/native.json').read_bytes())
        assert sha==pins['device_sha256'] and digest==pins['decoder_sha256']
        results=test(Suite(a.tau),dec,fn,a.parts)
    print(json.dumps(results,sort_keys=True,indent=2))

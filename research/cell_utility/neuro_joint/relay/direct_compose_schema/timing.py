import sys
from prefix import DOMAINS,encoded
from ..direct_compose_patch.timing import timed,summary
from .run import env,prerequisites,inputs,json,HERE,check
from .codec import Codec,MODES,schema


def benchmark(archive):
    source,docs,control = prerequisites()
    report = json.loads((HERE/"results.json").read_bytes())
    check(report["source"]==source,"source")
    out = dict(source=source,repeats=5,domains={})
    for d in DOMAINS:
        engine = env(archive,d)
        samples,_,public = inputs(archive,d,engine,*(v[d] for v in docs),False)
        modes = {k:{v:[] for v in ("encode","copy","decode","total")} for k in MODES}
        setup = []
        for rep in range(-1,5):
            book,t = timed(lambda:schema(engine.base))
            check(public==book,"book")
            peers,s = timed(lambda:tuple(Codec(book) for _ in range(4)))
            if rep>=0:
                setup.append({k:t[k]+s[k] for k in s})
            a,b = peers[:2]
            n = (rep*3)%len(MODES)
            for kind in MODES[n:]+MODES[:n]:
                frames,c1 = timed(lambda:[a.encode(body,kind) for body in samples])
                expected = report["domains"][d]["modes"][kind]["frames"]["payload"]
                check(sum(map(len,frames))==expected,"payload")
                received,c2 = timed(lambda:[bytes(memoryview(f)) for f in frames])
                def decode():
                    for data,body in zip(received,samples,strict=True):
                        check(b.decode(data,kind,len(body))==body,"recover")
                _,c3 = timed(decode)
                if rep>=0:
                    total = {k:c1[k]+c2[k]+c3[k] for k in c1}
                    for tag,clocks in zip(("encode","copy","decode","total"),(c1,c2,c3,total),strict=True):
                        modes[kind][tag].append(clocks)
        out["domains"][d] = dict(setup=summary(setup),modes={k:{t:summary(v) for t,v in m.items()}
                                                               for k,m in modes.items()})
    return out


if __name__=="__main__":
    print(encoded(benchmark(sys.argv[1])).decode())

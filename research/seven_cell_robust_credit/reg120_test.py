"""Replay immutable forecasts without labels. Check *all* ties against uncentered costs."""
from collections import Counter
from hashlib import sha256
from itertools import permutations,product
import json,sys
from pathlib import Path
from lineage_source import check,wire
from reg120_assign import Assignment,ORDER,Q,BAD,RADIX,HERE,encode

PINS={"carry":"03fb84bcb3599b131a4a3e4074b2c380c632fa80d0a1c539604ba1afe4556932","resetM":"1c1935160b919adb7f7ee8b191714b9d0683b055b7dd8bfe62fc556016c881e0","resetU":"e46a44f01856937737e3c820b14749576f2bcc2c489c05cab3d3142d98b44303","resetBoth":"4e3694077cf15f5ff5a3151b2445acc7a318150a0ccd4ade3b83570d316ec74c","noVeto":"4b0daa1be0f2b9a91615b39be65a5b77858b52d4e382b19c79a495cb39da0cd1","uniform":"6451d90aaa1ef0f0453c5e7630547ead2e2785093b75c4e1b59598d2a6896248","individual":"525058952ebe7386ed94fc24cea57481e29a083a5bfa09bb5eae0cb92c0f4e6d","pooled":"cb674d1c4b25d7813c764675ae324072999b1203ca4a322e14bbbfb3a083c456","isotonic":"d9267a898a488103105be2dc19dcd704a84a4ce9bb106a68e37d154494e94cf2","nearest":"52d4e293ab01356be762ebffd376af74fc76e34fe37e276530620b5c78b3d2cd","one":"2c4cea47f1e222714f1bddf3efc1b3a39f4727c98390777f2c067b19b6c0683b","mean":"064e590bf5bc3c36ef86d0b14e626343cb7e162f55009a2894603a7ecd77ea6a","logistic":"a591985707c36c43187593c698903dd5237b19dbd94d54998845aafac81aa33c","trees":"53d49667e03d8a6329e7189fc9769c90ff2946894a3a2f27adca42f8cec7b4b8"}
RANK={p:j for j,p in enumerate(ORDER)}


def reference(g):
    n=len(g)
    best=-1
    ties=0
    chosen=None
    for p in permutations(range(n)):
        y=sum(g[i][j] for i,j in enumerate(p))
        if y>best:
            chosen=p
            best=y
            ties=0
        if y==best:
            ties|=1<<RANK[p+tuple(range(n,4))]
    return best,ties,chosen


def replay(engine):
    methods={}
    log=sha256()
    for tag,digest in PINS.items():
        raw=(HERE/("reg112_"+tag+".json")).read_bytes()
        check(sha256(raw).hexdigest()==digest)
        report=json.loads(raw)
        check(report["method"]==tag and len(report["trace"])==6)
        totals=Counter()
        for frame in report["trace"]:
            for which,sets in [("B",[(g,None) for g in frame["b"]]),("panel",frame["panels"])]:
                for rows,stored in sets:
                    actual=[]
                    for i in range(0,len(rows),4):
                        g=rows[i:i+4]
                        result=engine.solve(g)
                        check(result==reference(g))
                        actual.extend(result[-1])
                        totals[which+"_groups"]+=1
                        totals[which+"_tied"]+=int(result[1].bit_count()>1)
                        totals[which+"_rows"]+=len(g)
                        log.update(wire([tag,which,g,result]))
                    if stored is not None:
                        check(actual==stored)
                        totals["published_choices"]+=len(actual)
        methods[tag]=dict(totals)
    return dict(methods=methods,transcript=log.hexdigest())


def edges(engine):
    legal=Counter()
    log=sha256()
    def compare(g,group):
        result=engine.solve(g)
        check(result==reference(g))
        log.update(wire(result))
        legal[group]+=1
    for n in range(1,5):
        for bits in range(1<<(n*n)):
            g=[[Q*((bits>>(i*n+j))&1) if j<n else Q for j in range(4)] for i in range(n)]
            compare(g,"binary"+str(n))
    for i in range(4096):
        n=1+i%4
        seq=sha256(wire(["reg120",i])).digest()
        options=[0,1,Q//2-1,Q//2,Q//2+1,Q-1,Q]
        g=[[options[seq[4*r+c]%len(options)] for c in range(4)] for r in range(n)]
        compare(g,"edges")
    for vector in product((0,4*Q),repeat=9):
        args=[x+RADIX*y for x,y in zip(vector[:-1:2],vector[1::2])]+[vector[-1]]
        values=[sum(vector[3*i+j] if j<3 else 2*Q for i,j in enumerate(p[:3])) for p in ORDER]
        best=max(values)
        mask=sum(1<<k for k,v in enumerate(values) if v==best)
        check(engine.kernel(*args)==best*Q+mask)
        legal["raw_vertices"]+=1
    refused=Counter()
    for i in range(9):
        for z in (4*Q+1,RADIX-1):
            args=[0]*5
            args[i//2]=z*RADIX**(i%2)
            check(engine.kernel(*args)==BAD)
            refused["digit"]+=1
    for i in range(5):
        for z in (RADIX**2,BAD-1,BAD):
            args=[0]*5
            args[i]=z
            check(engine.kernel(*args)==BAD)
            refused["word"]+=1
    for g in ([],[[0]*4]*5,[[0]*3],[[0]*5],[[True]*4],[[-1]*4],[[Q+1]*4],[[1.0]*4]):
        try:
            encode(g)
        except ValueError:
            refused["host"]+=1
        else:
            raise AssertionError("invalid host input")
    return dict(legal=dict(legal),refused=dict(refused),vector_log=log.hexdigest())


def run(folder):
    engine=Assignment(folder)
    try:
        history=replay(engine)
        historical_calls=engine.calls
        tests=edges(engine)
        return dict(history=history,historical_calls=historical_calls,tests=tests,valid_groups=engine.calls)
    finally:
        engine.close()


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))

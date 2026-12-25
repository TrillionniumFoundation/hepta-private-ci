"""One stage of exact nonnegative quotient checking. Three stages cover 24 bits."""
import json

LIMIT=2**48
REFUSE=LIMIT+1
WORD=2**64


def shrink(n,q):
    return q if 0<=n<=LIMIT and q==n//256 else REFUSE


def workload():
    n=[0,1,2,127,128,254,255,256,257,511,512,513,2**16-1,2**16,2**24,2**32,
       2**40,2**44,2**46-1,LIMIT-257,LIMIT-256,LIMIT-255,LIMIT-2,LIMIT-1,
       LIMIT,LIMIT+1,LIMIT+255,WORD//2,WORD-2,WORD-1]
    cases=[]
    for x in n:
        p=x//256
        for q in (0,1,2,(p-2)%WORD,(p-1)%WORD,p,p+1,p+2,2**40-1,2**40,
                  2**40+1,p+2**56,p+2**57,WORD//2,WORD-1):
            cases.append(dict(function="shrink",arguments=[x,q],
                              expected=dict(status="returned",values=[shrink(x,q)])))
    if len(cases)!=450:
        raise ValueError("size")
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=="__main__":
    print(json.dumps(workload(),separators=(",",":")))

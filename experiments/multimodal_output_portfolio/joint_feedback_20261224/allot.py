"""Per-head lot conservation and cumulative partner ledger."""
import json

LIMIT=15*2**20
REFUSE=LIMIT+1
U=2**32


def allot(previous,due,home,peer):
    return previous+peer if (0<=previous<=LIMIT and 0<=due<=LIMIT and
        min(home,peer)>=0 and home+peer==due and previous+peer<=LIMIT) else REFUSE


def workload():
    cases=[]
    for due in (0,1,2,3,4,5,31,255,256,1023,2**20,2**22,LIMIT-1,LIMIT,LIMIT+1):
        for previous in (0,1,LIMIT//2,LIMIT-1,LIMIT,U-1):
            for home,other in ((0,due),(due,0),(due//2,due-due//2),(U-1,due+1),(due,1)):
                v=[previous,due,home,other]
                cases.append(dict(function="allot",arguments=v,expected=dict(status="returned",values=[allot(*v)])))
    if len(cases)!=450:
        raise ValueError("workload")
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=="__main__":
    print(json.dumps(workload(),separators=(",",":")))

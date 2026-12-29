"""Check every opposite-repository comparison without pruning or symbol labels."""
from selection import load,HERE,masked,similarity,ARMS,check


def run():
    by=[]
    for repo in ARMS:
        by.append({k:masked(v) for k,v in load(HERE/'data'/(repo+'.json')).items() if v and len(v)>=8})
    audit=load(HERE/'data/audit.json')
    for i in range(2):
        for name,pattern in by[i].items():
            expected=max((similarity(pattern,v),k) for k,v in by[1-i].items())
            given=audit[ARMS[i]][name]['other']
            check((given['score'],given['closest'])==expected,'opposite-panel mismatch')
    print('unpruned cross comparisons',len(by[0])*len(by[1])*2)


if __name__=='__main__':
    run()

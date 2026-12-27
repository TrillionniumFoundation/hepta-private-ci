"""Run this file from the folder containing result.json, cross.json and recover.json."""
import sys,json
from hashlib import sha256
from pathlib import Path
def read(name,digest):
    b=Path(name).read_bytes()
    assert sha256(b).hexdigest()==digest
    return json.loads(b)
def main(root):
    sys.path.insert(0,str(Path(root).resolve()))
    from replay import experiment,compare
    from search import searcher,measure
    x=read('cross.json','8295eda9bda74d5d117ce5b2ecba1cb5d0c3f133496d0486276e7ea35e847802')
    y=read('recover.json','4b592dd12a4eace57db0f4687c847fd96e87c927829998481a386e4e2c981b28')
    d=read('result.json','0d5fe1c1d5e8a9d01f02ee90d866b5978678d587698075eea06146861501db2b')
    table=[d['groups'][n] for n in sorted(d['groups'])]
    k=[[a[0] for a in r['points']] for r in table]
    p=[[a[1] for a in r['points']]+[r['mix']] for r in table]
    with searcher() as (solve,program,binary):
        (v,stats),timing=measure(solve,k)
        assert v==p and stats==y['stats']
    r=experiment(k,p,expected=x['receipts'][0]['receipt']['counts'])
    compare(r,x)
    print(stats['calls'],r['mutations'],len(r['receipts']),timing['median_ns'])
if __name__=='__main__':
    assert __debug__
    main(sys.argv[1])

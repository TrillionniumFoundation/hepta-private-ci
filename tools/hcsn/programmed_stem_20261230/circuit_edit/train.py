from edit import HERE,compile_models,json,sha
from prepare import Path,REV,REPO,BLOBS
from certificate import check
from argparse import ArgumentParser

def lock():
    paths=['../clock_transfer/model.py','../hia_theta.py','prepare.py','certificate.py',
        'train.py','edit.py','score.py','PROTOCOL_ZH.md']
    return dict(repo=REPO,revision=REV,inputs=BLOBS,
                files={p:sha((HERE/p).read_bytes()) for p in paths})
def locked():assert lock()==json.loads((HERE/'LOCK.json').read_bytes())
def run(folder):
    locked()
    report=compile_models(folder)[2]
    report['certificate']=check()
    report['lock']=sha((HERE/'LOCK.json').read_bytes())
    return report
if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--freeze',action='store_true')
    a=p.parse_args()
    print(json.dumps(lock() if a.freeze else run(a.data),sort_keys=True,indent=1))

"""Replay integer transitions in both the HIA interpreter and native backend after issue."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys
from pm import HERE,N,SCALE,centered,row,sha,np,check
from pm_score import readback

WRAPPER='24621c3c82c5a32d8763a627e8c74d036241fa8dc0d92d0d4bdf0282b94ddaea'


def replay(repo,inputs,private,receipt):
    sys.path.insert(0,str(repo.resolve()))
    sys.path.insert(0,str(HERE.parent/'int01_qpair_20261229'))
    import qpair
    check(sha(Path(qpair.__file__).read_bytes())==WRAPPER,'VM cross-checker')
    info,record,_,_,_,p=readback(inputs,private,receipt)
    native=info['native']
    masses=sha256()
    predicted=sha256()
    initial=row([1]*12)[0]
    lanes=[initial]*3
    with TemporaryDirectory() as d:
        api=qpair.Coupled(repo,Path(d))
        check(api.winfo==native['write'] and api.rinfo==native['read'],'compiled artifacts')
        for t in range(N):
            for i in range(3):
                w=record[t,i,12:24]
                q=row(np.maximum(2.**-80,w))[0]
                lanes[i]=api.move(lanes[i],q)
                value=api.read(lanes[i],centered(p[t,i,:12]))
                check(.5+value/SCALE==p[t,i,18],'issued value')
                masses.update(np.asarray(lanes[i],dtype='<u8').tobytes())
                predicted.update(np.asarray(value,dtype='<i8').tobytes())
            if t%250==0 or t+1==N:print('verified',t+1,file=sys.stderr,flush=True)
        check(masses.hexdigest()==info['digest']['masses'] and predicted.hexdigest()==info['digest']['native'],'trace')
        check(dict(api.stats)==native['update'],'updates')
        api.stats.clear()
        for i,prior in enumerate(lanes):
            lanes[i]=api.move(prior,initial)
        check(lanes==[initial]*3 and dict(api.stats)==native['restore'],'restore')
        evidence=api.evidence()
        check(evidence['counts']['reads']==3*N and
              evidence['counts']['writes']==native['update']['calls']+native['restore']['calls'],'counts')
        return dict(issue=sha(receipt.read_bytes()),implementation=WRAPPER,evidence=evidence,
                    restored=3,masses=masses.hexdigest(),prediction=predicted.hexdigest(),
                    reran_backbone=False,reran_credit_fit=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','inputs','private','receipt'):cli.add_argument(name,type=Path)
    a=cli.parse_args()
    print(json.dumps(replay(a.repo,a.inputs,a.private,a.receipt),indent=2,sort_keys=True,allow_nan=False))

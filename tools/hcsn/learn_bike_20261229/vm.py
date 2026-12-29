"""Post-seal HIA VM and native replay over all issued Bike masses and signed inputs."""
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from assess import unpack
from bike import N, HERE, SCALE, centered, check, np, row, sha


def replay(repo,inputs,private,receipt):
    sys.path.insert(0,str(repo.resolve()))
    sys.path.insert(0,str(HERE.parent/'int01_qpair_20261229'))
    from qpair import Coupled
    import qpair
    meta,z,_,_,p=unpack(inputs,private,receipt)
    old=meta['native']
    start=row([1.]*12)[0]
    lanes=[start]*21
    masses=sha256()
    predictions=sha256()
    with TemporaryDirectory() as d:
        api=Coupled(repo,Path(d))
        check(old['read']==api.rinfo and old['write']==api.winfo,'emitted artifacts')
        for j in range(N):
            q=z[j,...,12:24].reshape(21,12)
            x=p[j,...,:12].reshape(21,12)
            h=np.empty(21,'<i8')
            for i in range(21):
                target=row(np.maximum(q[i],2.**-80))[0]
                lanes[i]=api.move(lanes[i],target)
                h[i]=api.read(lanes[i],centered(x[i]))
            check(np.array_equal(.5+h.astype(float)/SCALE,p[j,...,18].ravel()),'native forecast')
            masses.update(np.asarray(lanes,dtype='<u8').tobytes())
            predictions.update(h.tobytes())
            if j%100==0 or j+1==N:
                print('checked',j+1,file=sys.stderr,flush=True)
        check(masses.hexdigest()==meta['digest']['masses'] and predictions.hexdigest()==meta['digest']['native'],
              'integer receipt')
        check(dict(api.stats)==old['update'],'issued calls')
        api.stats.clear()
        for i,v in enumerate(lanes):lanes[i]=api.move(v,start)
        check(lanes==[start]*21 and dict(api.stats)==old['restore'],'restored calls')
        evidence=api.evidence()
        check(evidence['counts']['reads']==N*21 and
              evidence['counts']['writes']==old['update']['calls']+old['restore']['calls'],'all calls')
        return dict(receipt=sha(receipt.read_bytes()),evidence=evidence,recovered=len(lanes),
                    masses=masses.hexdigest(),predictions=predictions.hexdigest(),
                    implementation=sha(Path(qpair.__file__).read_bytes()),predeployment=True,
                    reran_backbone=False,reran_history_fit=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','inputs','private','receipt'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(replay(x.repo,x.inputs,x.private,x.receipt),indent=2,sort_keys=True,allow_nan=False))

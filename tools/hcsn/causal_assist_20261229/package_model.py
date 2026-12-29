"""Offline provenance check for the portable standard-library posterior."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ONLINE = HERE.parent/'causal_online_20261229'


def verify(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('source drift '+path.name)


def exported():
    lock = ONLINE/'FREEZE.sha256'
    verify(lock,'9e3255117c43c76c28e2a4280ee71b099d39c6bb0a4f3f50c9d4ee11499d29b9')
    for row in lock.read_text().splitlines():
        digest,name = row.split('  ',1)
        verify(ONLINE/name, digest)
    sys.path.insert(0,str(ONLINE))
    import online
    from controller import COEFF,PRIOR
    selected = json.loads((ONLINE/'selected.json').read_bytes())['winner']
    if (selected['eta'],selected['share']) != (1.,.05):
        raise ValueError('configuration')
    return dict(schema='hepta.local-compare.posterior.v1',experts=online.EXPERTS,
                selected=selected['prior'],share=selected['share'],prior=PRIOR.tolist(),
                da=COEFF[3][:,6:].tolist(),ra=COEFF[4][:,6:].tolist(),
                train=[[[k,y] for _,k,y in v] for v in online.read('train').values()],
                upstream_freeze=sha256(lock.read_bytes()).hexdigest())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--emit', action='store_true',help='write only the training export to stdout')
    args = ap.parse_args()
    payload = (json.dumps(exported(),sort_keys=True,separators=(',',':'))+'\n').encode()
    if args.emit:
        sys.stdout.buffer.write(payload)
        return
    if (HERE/'posterior.json').read_bytes()!=payload:
        raise ValueError('different model export')
    from posterior import Posterior
    import numpy as np
    import online
    verify(ONLINE/'data/test-events.json','852143af5dc3611724fe1ca6f9a2ac206a60094c92a0480c19af48c43ef650ad')
    forecasts = ONLINE/'results/forecasts.npz'
    verify(forecasts,'c6296bd146c87252b3edf486420aab64494fccd0803f17c06a7f999a29eced7e')
    keys,answers,probs=[],[],[]
    files = online.read('test')
    for events in files.values():
        model=Posterior()
        for _,key,y in events:
            keys.append(key)
            probs.append(model.predict(key))
            answers.append(y)
            model.observe(key,y)
    with np.load(forecasts,allow_pickle=False) as archive:
        if not (np.array_equal(archive['keys'],keys) and np.array_equal(archive['answers'],answers)):
            raise ValueError('event alignment')
        direct = archive['direct']
    p = np.asarray(probs)
    peak = float(abs(p-direct).max())
    first = int((p.argmax(1)!=direct.argmax(1)).sum())
    top_two = int((np.argsort(-p,axis=1,kind='stable')[:,:2]!=
                   np.argsort(-direct,axis=1,kind='stable')[:,:2]).any(axis=1).sum())
    if not peak<1e-12 or first:
        raise ValueError('posterior difference')
    print(json.dumps(dict(schema='hepta.local-compare.replay.v1',files=len(files),events=len(p),
          probability_peak=peak,top_one_changes=first,ordered_top_two_changes=top_two,
          primary='direct',export_sha256=sha256(payload).hexdigest(),test_used_in_export=False,
          training_files=len(exported()['train']),training_events=sum(map(len,exported()['train'])),
          user_actions=0),indent=2))


if __name__=='__main__':
    main()

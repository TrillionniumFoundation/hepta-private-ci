"""Purely synthetic adversarial checks. Keep private receipts out of stdout."""
from pathlib import Path
from tempfile import TemporaryDirectory
from itertools import product
import sys,copy,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import six_pack as pack,six_score as score,six_local as local

def deny(func):
    try:func()
    except (KeyError,ValueError,TypeError):return 1
    raise AssertionError('accepted corrupted claim')

def test():
    seen=set()
    for i,y in enumerate(product(*(range(k) for k in pack.SIZES))):
        code=pack.packed(y)
        score.need(pack.expand(code)==list(y) and code not in seen)
        score.need(pack.bind(0,y)==64000+i)
        seen.add(code)
    with TemporaryDirectory() as td:
        folder=Path(td)/'batch'
        predictions=pack.synthetic(32)
        # Repetition and boundary probes among the synthetic messages.
        predictions[0]=[0]*6;predictions[1]=[k-1 for k in pack.SIZES]
        predictions[2]=predictions[0]
        ids=pack.prepare(predictions,folder)
        phases,seconds,build=local.run(folder)
        r=score.verify(folder,phases,android=False)
        restored=score.recover(folder,phases,android=False)
        score.need(restored==[([-1]*6 if -1 in x else x) for x in predictions])
        # Same predictions can be consistently wrong. A reference-free readback
        # proves transport only. These controlled perturbations never reach the app.
        reference=[([0]*6 if -1 in y else y[:]) for y in predictions]
        reference[0][5]=1
        reference[1][3]=0
        diagnostic=score.metrics(restored,reference)
        score.need((diagnostic['four_exact'],diagnostic['six_exact'])==(r['accepted']-1,r['accepted']-2))
        count=0
        for phase in pack.PHASES:
            for key in ('status','phase','packet','order','private_read','state','counts'):
                altered=copy.deepcopy(phases)
                value=altered[phase][key]
                altered[phase][key]=('X' if value[0]!='X' else 'Y')+value[1:]
                count+=deny(lambda:score.verify(folder,altered,False))
        count+=deny(lambda:score.verify(folder,dict(list(phases.items())[1:]),False))
        meta=json.loads((folder/'private.json').read_text())
        pos=meta['order']
        a,b=pos.index(0),pos.index(1)
        pos[a],pos[b]=pos[b],pos[a]
        (folder/'private.json').write_text(json.dumps(meta))
        count+=deny(lambda:score.recover(folder,phases,False))
        for bad in ([],[[True]*6],[[0]*5],[[0]*7],[[-2]*6],[[4,0,0,0,0,0]],[[0.]*6]):
            count+=deny(lambda:pack.prepare(bad,Path(td)/'bad'))
        r.update(encoding_count=len(seen),diagnostic_targets=diagnostic,denied_corruptions=count,
                 stage_seconds=seconds,javac_seconds=build,private_scope='synthetic_only',
                 writer_exit_before_commit='pending_preserved',total_bytes=sum(ids['bytes']))
        return r
if __name__=='__main__':print(json.dumps(test(),indent=1,sort_keys=True))

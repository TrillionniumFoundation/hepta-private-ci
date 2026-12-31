"""Non-deployed reference selection for future regressions, using only the restored parent program."""
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E/'quantity_language'))
from batch import assess,freeze
def h(x):return hashlib.sha256(x).hexdigest()
def reference(w):
    a=json.loads((D/'RESTORE.json').read_bytes())
    results=json.loads((E/'quantity_fresh/RESULTS.json').read_bytes())
    assert results['model']==h((D/'MODEL.sha256').read_bytes()) and not results['joint_pass']
    assert h((E/'quantity_fresh/SUBMITTED.json').read_bytes())==results['predictions']
    assert a['image']==h((w/'qlang2/image10.u8').read_bytes())
    assert a['protected_scores']==h((w/'qlang2/scores10.f32').read_bytes())
    assert a['qualified'] is False and a['device_authority']=='DENY_ALL'
    return a
def answer(w,questions):
    a=reference(w)
    output,stats=assess(w,questions,'10','primary')
    assert stats['image']==a['image']
    return output
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1]);a=reference(w)
    p=json.loads((w/'binding/heldout.json').read_bytes())
    raw=freeze(answer(w,p))
    assert h(raw)==a['expected_answer']
    marker=(D/'RESTORE.json').read_bytes()
    f=w/'binding/research_reference.json'
    if not f.exists():
        with f.open('xb') as out:out.write(marker)
        f.chmod(0o444)
    assert f.read_bytes()==marker
    print(json.dumps(dict(count=len(p),restored_predictions=h(raw),policy=h(marker),uses_candidate=False),indent=1,sort_keys=True))

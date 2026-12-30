"""Recompute training from raw projections and verify all deterministic checks."""
from diagnose import run as diagnose
from evaluate import *
from compact import load
if __name__=='__main__':
    path=Path(sys.argv[1])
    bank=load()
    assert train(path)==bank
    assert prepare(path,bank)==json.loads((HERE/'DECISIONS.json').read_bytes())
    old=HERE/'WEIGHTS.json'
    expected=pack(bank)
    if old.exists():assert old.read_bytes()==expected
    else:dump(old,bank)
    assert pack(run(path))==(HERE/'RESULTS.json').read_bytes()
    assert pack(diagnose(path))==(HERE/'DIAGNOSE.json').read_bytes()
    for p in [HERE/'LOCK.json',old,HERE/'DECISIONS.json',HERE/'SAMPLES.json',HERE/'RESULTS.json',HERE/'DIAGNOSE.json']:
        print(p.name,sha(p.read_bytes()))

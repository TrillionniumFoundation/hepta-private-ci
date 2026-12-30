"""Verify the deployed F32 banks locally. --deps additionally recompiles and runs both HIA v9 programs."""
from pathlib import Path
import argparse,json,tempfile,sys
from encode import BASE,OLD,digest,generate
from runtime import Native,Bank
from proof import exact,physical
from replay import raw,records
from sessions import experiment
def verify(deps=None):
    for p in (BASE,OLD,OLD.parent/'policy_guard',OLD.parent/'policy_teacher'):
        for n,s in json.loads((p/'MANIFEST.json').read_bytes()).items():
            assert digest((p/n).read_bytes())==s
    assert generate()==(BASE/'head.hepta').read_bytes()
    report=json.loads((BASE/'RECORD.json').read_bytes())
    assert exact()==report['inverse_bound']
    versions=records()['reports']
    heads=json.loads((BASE/'HEADS.json').read_bytes())
    sys.path.insert(0,str(OLD.parent/'policy_teacher'))
    for lane,(name,ref) in enumerate((('legacy','s5'),('threshold','dual'))):
        data=raw(heads[name])
        assert data==raw(versions[ref]['bank'])
        from teach import load
        wanted=tuple(load(versions[ref]['bank']))
        margin=physical(Bank(lane,0,data),wanted,True)
        assert round(margin,6)==report['replay']['events'][ref]['min_abs']
    print('Recorded heads matched legacy HCSN inference and the coefficient bound',flush=True)
    if deps is None:return
    from head_trials import execute,packed
    for n,v in execute(deps).items():assert packed(v)==(BASE/n).read_bytes(),n
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        result=experiment(Native(deps,tmp))
        assert packed(result)==(BASE/'SESSIONS.json').read_bytes()
    print('Native compiler, exhaustive column census and context snapshots matched exactly',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--deps',type=Path)
    verify(p.parse_args().deps)

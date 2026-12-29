"""Check actual restricted-target teacher against the unified audit reference.

Reuses all training publics and learned tables; performs no encoder forward.
"""
from collections import Counter
from fractions import Fraction as F
import argparse, gzip, hashlib, json, sys, time
from pathlib import Path
import numpy as np


def load(path):
    raw=path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--ls159-root',type=Path,required=True)
    parser.add_argument('--run-root',type=Path,required=True)
    args=parser.parse_args()
    SRC,RUN=args.ls159_root,args.run_root
    start=time.process_time()
    protocol=load(RUN/'PROTOCOL.json')
    for name,expected in protocol['sources'].items():
        raw=(SRC/name).read_bytes()
        assert len(raw)==expected['bytes'] and hashlib.sha256(raw).hexdigest()==expected['sha256']
    sys.path.insert(0,str(SRC))
    import context, worlds
    raw=(RUN/'MODEL.private.json.gz').read_bytes()
    assert len(raw)==protocol['model']['bytes'] and hashlib.sha256(raw).hexdigest()==protocol['model']['sha256']
    model=load(RUN/'MODEL.private.json.gz')
    assert 'nominal_raw' not in model
    ctx,actor,own,enumeration=context.load_model_context(model)
    rows=[]
    for number,public in enumerate(load(RUN/'TRAIN_PUBLICS.json')):
        states,law,posterior,_=worlds.graph(ctx,actor,own,enumeration,public,model)
        augmented=worlds.risk.augment(law,states,Counter())
        phi=np.zeros((len(augmented['keys']),53))
        for n,(i,fee) in enumerate(augmented['keys']):
            phi[n,51]=float(worlds.risk.terms(fee,F(protocol['eta']))[1])
        restricted,_,rroot,_=worlds.restricted_teacher(law,posterior,augmented,F(protocol['eta']),phi,Counter())
        unrestricted,_,uroot=worlds.risk.teacher(law,posterior,augmented,F(protocol['eta']),Counter())
        rp=worlds.risk.policy_pmf(law,posterior,augmented,restricted,Counter())
        up=worlds.risk.policy_pmf(law,posterior,augmented,unrestricted,Counter())
        rows.append({'world':number,'action_differences':sum(a!=b for a,b in zip(restricted,unrestricted)),
            'root_equal':rroot==uroot,'calls_equal':rp['calls']==up['calls'],
            'payoff_PMF_equal':rp['payoff']==up['payoff']})
    result={'passed':all(r['root_equal'] and r['calls_equal'] and r['payoff_PMF_equal'] for r in rows),
        'worlds':rows,'all_actions_equal':all(r['action_differences']==0 for r in rows),
        'encoder_forwards':0,'new_worlds':0,'test_records_loaded':False,'parameter_writes':0,
        'CPU_seconds':time.process_time()-start,
        'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    with (Path(__file__).parent/'TEACHER_EQUIVALENCE.json').open('x') as stream:
        json.dump(result,stream,sort_keys=True,indent=2)
        stream.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='worlds'}))

if __name__=='__main__':main()

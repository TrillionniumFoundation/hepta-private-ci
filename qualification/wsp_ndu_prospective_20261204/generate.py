"""Generate two worlds only after plan/source/candidate freeze; never evaluate a model."""
if not __debug__:
    raise RuntimeError('Assertions are required; optimized Python is not supported.')

import json
import os
from pathlib import Path
import sys
import time

from common import ROOT, encode, plan, save, sha


def main():
    cfg, digest = plan()
    frozen = json.loads((ROOT/'FREEZE.json').read_bytes())
    assert cfg['status'] == 'FROZEN_FOR_ONCE_PROSPECTIVE_DRAW' and frozen['plan_sha256'] == digest
    out = ROOT/'generated'
    out.mkdir(exist_ok=False)
    sys.path.insert(0, str(ROOT/'sources'))
    from hcsn.digital_joint_20261102 import joint_data as data, joint_law as law
    import numpy as np
    import scipy
    from threadpoolctl import threadpool_info
    original = json.loads((ROOT/'sources/hcsn/digital_joint_20261102/joint_protocol.json').read_bytes())
    # The only explicit entropy draw used as a world seed is after all input pins.
    nonce = os.urandom(32)
    seed = int.from_bytes(bytes.fromhex(sha(b'hepta-v2-prospective-v1\0'+nonce+bytes.fromhex(digest))), 'big')
    save(out/'SEED.json', {'schema':'hepta.prospective-seed.v1','plan_sha256':digest,
        'candidate_sha256':cfg['models']['v2'],'nonce_hex':nonce.hex(),'seed_base':str(seed),
        'draw_wall_time_ns':time.time_ns(),'draw_monotonic_ns':time.monotonic_ns(),
        'explicit_world_seed_entropy_draws':1,
        'historical_seed_novelty_cryptographically_authenticated':False})
    protocol = dict(original, confirmation_seed_base=seed)
    assert {k for k in original if original[k] != protocol[k]} == {'confirmation_seed_base'}
    save(out/'CHALLENGE_PROTOCOL.json', protocol)
    env = law.IndependentLaw(protocol['truth_raw'], protocol['n_grid'])
    history = json.loads((ROOT/'sources/KNOWN_SCHEDULE13_UNION.json').read_bytes())
    known = set(history)
    assert len(history) == len(known) == 17076
    fields = cfg['schedule_fields']
    worlds = []
    for split in ('iid','ood'):
        manifest = data.cohort(out, split, 53, 1, protocol, env, cfg['generator_commit'])
        record = manifest['records'][0]
        old = Path(record['folder'])/'public.json'
        public = json.loads(old.read_bytes())
        schedule = {k:public[k] for k in fields}
        fingerprint = sha(json.dumps(schedule, sort_keys=True, separators=(',',':'), allow_nan=False).encode())
        public['id'] = cfg['challenge_namespace']+'/'+public['id']
        path = out/(split+'_PUBLIC.json');save(path, public)
        worlds.append({'split':split,'public_path':str(path.relative_to(ROOT)),
            'public_sha256':sha(path.read_bytes()),'original_generated_public_sha256':sha(old.read_bytes()),
            'schedule13_sha256':fingerprint,'overlap_known_history':fingerprint in known,
            'cohort':manifest})
    collision = any(w['overlap_known_history'] for w in worlds) or len({w['schedule13_sha256'] for w in worlds}) != 2
    pools = threadpool_info()
    assert pools and all(pool['num_threads'] == 1 for pool in pools)
    result = {'schema':'hepta.prospective-worlds.v1','status':'COLLISION_STOP' if collision else 'DRAW_COMPLETE',
        'plan_sha256':digest,'seed_receipt_sha256':sha((out/'SEED.json').read_bytes()),'worlds':worlds,
        'known_historical_schedules':len(known),'missing_original_schedules':512,
        'all_history_unseen_proved':False,'new_model_calls':0,'new_training_steps':0,
        'numpy':np.__version__,'scipy':scipy.__version__,'threadpools':pools,
        'affinity':sorted(os.sched_getaffinity(0))}
    save(out/'GENERATION.json', result)
    print(json.dumps({k:v for k,v in result.items() if k!='worlds'}))


if __name__ == '__main__':
    main()

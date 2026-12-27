"""Shared fixed-input arithmetic and IO; no sampler or production integration."""
import gzip
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
from fractions import Fraction as F

import frozen_precision_v91 as p


def initialize(cfg, stage, cpu, wall):
    os.umask(0o077)
    os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu+1))
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4*1024**2, 4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def expire(*unused):
        raise TimeoutError('fixed '+stage+' process budget')
    signal.signal(signal.SIGALRM, expire)
    signal.signal(signal.SIGXCPU, expire)
    signal.alarm(wall)
    sys.set_int_max_str_digits(0)
    root = Path(cfg['output_root'])
    p.need(root.parent == Path('/tmp') and root.name == 'wsp601614-v92-rn32-margin-20261220', 'isolated output root')
    if stage == 'solve':
        root.mkdir(mode=0o700)
    p.OUT = root/stage
    p.OUT.mkdir(mode=0o700)
    import numpy as np
    import scipy
    p.need(sys.version == cfg['runtime']['python'] and np.__version__ == cfg['runtime']['numpy']
           and scipy.__version__ == cfg['runtime']['scipy'], 'same original scientific runtime')
    return np


def dataset(cfg, np):
    root = Path(cfg['dataset_root'])
    d = p.load(root/cfg['dataset']['file'], cfg['dataset'])
    p.need(d['worlds'] == len(d['cases']) == 177 and d['states'] == 76984
           and len(d['targets']) == 101 and d['confirmation_data_used'] is False, 'original development dataset')
    a = {}
    for name, dtype, shape in (('out', '<f8', (76984,4)), ('scores', '<f8', (76984,6)),
                               ('actions', 'u1', (76984,)), ('masks', 'u1', (76984,6))):
        entry = d['global_arrays'][name]
        a[name] = np.frombuffer(p.read(root/entry['file'], entry), dtype=dtype).reshape(shape)
    a['masks'] = a['masks'].astype(bool)
    a['bad'] = {}
    for law, entry in cfg['bad_masks'].items():
        a['bad'][law] = np.frombuffer(gzip.decompress(p.read(root/entry['file'], entry)), dtype='u1').reshape(76984,6).astype(bool)
        p.need(not (a['bad'][law] & ~a['masks']).any(), 'BAD masks legal')
        p.need(not a['bad'][law][np.arange(76984),a['actions']].any(), 'parent all-state safe')
    p.need(set(a['bad']) == {'learned','independent'}, 'both laws')
    a['union'] = a['bad']['learned'] | a['bad']['independent']
    a['H'] = np.concatenate([np.load(io.BytesIO(p.read(root/c['features']['file'], c['features'])), allow_pickle=False) for c in d['cases']])
    p.need(a['H'].shape == (76984,49) and np.isfinite(a['H']).all()
           and np.max(np.abs(a['H'])) <= 1 and np.all(a['H'][:,48] == 1), 'bounded original H49')
    a['theta0'] = np.frombuffer(p.read(root/cfg['parent_theta']['file'],cfg['parent_theta']),dtype='<f8').reshape(3,49)
    s = max(sum((abs(F(float(x))) for x in row),F(0)) for row in a['theta0'])
    p.need(s == F(35994432251,8589934592), 'exact parent row L1 bound')
    return d,a


def parent(cfg, np):
    mr = Path(cfg['materials_root'])
    manifest = p.load(mr/'MATERIALS_MANIFEST.json',cfg['materials_manifest'])
    identity = manifest['confirmation_models/e6.json.gz']
    raw = p.read(mr/'confirmation_models/e6.json.gz',identity)
    model = json.loads(gzip.decompress(raw))
    p.need(set(model['network']) == {'w1','b1','w2','b2'}, 'exact network fields')
    p.network_values(model,np)
    return model,raw,manifest


def scores(out,np):
    belief = 1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    return np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))


def finalize(result, counts, cpu, wall):
    stage = p.OUT.name
    cpu_limit, wall_limit = {'solve':(20,30),'evaluation':(90,120)}[stage]
    def within_budget():
        return time.process_time() <= cpu_limit and time.monotonic()-wall <= wall_limit
    try:
        for path,entry in p.READS.items():
            p.need(list(p.token(Path(path).lstat())) == entry['stat_token'], 'final input identity')
        result['all_observed_inputs_unchanged'] = True
    except BaseException as error:
        result.update(completed=False,final_input_error=repr(error),eligible=False)
    result.update(counts=dict(counts),io_counts=dict(p.COUNTS),CPU_seconds=time.process_time()-cpu,
                  whole_process_CPU_seconds=time.process_time(),
                  wall_seconds=time.monotonic()-wall,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    result['input_reads'] = p.save('INPUT_READS.json',p.READS)
    result['artifacts_before_result'] = p.OUTPUTS.copy()
    if not within_budget():
        result.update(completed=False,eligible=False,finalization_budget_exceeded=True)
    result_receipt = p.save('RESULT.json',result)
    final = {'schema':'wsp-v92-required-finalization-v1','result':result_receipt,
             'whole_process_CPU_seconds':time.process_time(),
             'wall_seconds_from_program_start':time.monotonic()-wall,
             'CPU_limit_seconds':cpu_limit,'wall_limit_seconds':wall_limit,
             'completed':bool(result['completed'] and within_budget()),
             'eligible':bool(result.get('eligible',False) and within_budget()),
             'science_after_RESULT':False}
    p.save('FINALIZATION.json',final)
    if not within_budget():
        result.update(completed=False,eligible=False)
        p.save('LATE_FINALIZATION_FAILURE.json',{'eligible':False,'completed':False,
                                               'reason':'inner budget exceeded while committing final receipt'})
        raise SystemExit(2)
    signal.alarm(0)
    print(json.dumps({k:result.get(k) for k in ('completed','eligible','classification','termination_reason','error','counts','CPU_seconds','wall_seconds')},sort_keys=True),flush=True)

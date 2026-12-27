"""Offline WeightBench TR04-GRAFT-001 generator using the pinned upstream trainer."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import types

import numpy as np

COMMIT = '8b6c71790a189a5f3482e10f3c270d0d74dd2723'
FILES = {
    'model': '81624db845636c1d8f1bc6722ae5e11a226ea24e03b7a83303fd42bbfa7cee98',
    'graft': '37c918715245713bc4c79a0d389b6b225a5b59eb3c664b1cecde0fdb8aeb5828',
    'jobs': '80d3d9d64f07417a110ddd6064351e2fdaa6e09ab4b5976b4cdfede55b2f8897',
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(src, reference=False):
    """Import only upstream files checked against the pinned SHA-256 values."""
    root = 'wb_pinned_graft'
    pkg = types.ModuleType(root)
    pkg.__path__ = []
    sys.modules[root] = pkg
    for name, digest in FILES.items():
        if name != 'model' and not reference:
            break
        path = Path(src) / (name + '.py')
        raw = path.read_bytes()
        require(sha(raw) == digest, 'source mismatch ' + name)
        spec = importlib.util.spec_from_file_location(root + '.' + name, path)
        part = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = part
        setattr(pkg,name,part)
        exec(compile(raw, str(path),'exec'),part.__dict__)
    return pkg


def seed_for(seed, part):
    # The public tr04_go_lib/spec.py sub_seed, called by tr04_graft.py.
    return int(np.random.default_rng([seed,part]).integers(1 << 31))


def teacher_table(seed):
    return np.random.default_rng(seed_for(seed,13)).integers(0,10,(10,10))


def identity(tensors):
    dig = hashlib.sha256()
    for name,value in sorted(tensors.items()):
        require(value.dtype == np.float32 and np.isfinite(value).all(), 'invalid tensor')
        dig.update(json.dumps([name,list(value.shape)],separators=(',',':')).encode())
        dig.update(np.ascontiguousarray(value,'<f4').tobytes())
    return dig.hexdigest()


def save(path,tensors):
    with path.open('xb') as handle:
        np.savez(handle,**tensors)
    with np.load(path,allow_pickle=False) as f:
        digest = identity(dict(f))
    require(digest == identity(tensors), 'reload')
    return digest


def build(model, out, seed, levels):
    import torch
    out.mkdir(parents=True,exist_ok=True)
    start = time.process_time()
    table = teacher_table(seed)
    donor = model.train_donor(table, seed_for(seed,12))
    i,j = np.indices((10,10))
    hits = int((model.donor_forward(donor,i,j).argmax(-1) == table).sum())
    common = dict(seed=seed,commit=COMMIT,torch=str(torch.__version__),numpy=np.__version__,
                  donor=save(out/f'd{seed}.npz',donor),donor_correct=hits,
                  donor_cpu_s=round(time.process_time()-start,4))
    print(json.dumps(common,sort_keys=True),flush=True)
    for level in levels:
        start = time.process_time()
        host = model.train_host(seed_for(seed,11),distract=model.distractor(level))
        digest = save(out/f'h{seed}_{level}.npz',host)
        print(json.dumps(dict(seed=seed,level=level,host=digest,
                              host_cpu_s=round(time.process_time()-start,4)),sort_keys=True),flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src', type=Path, help='directory containing the pinned model.py')
    parser.add_argument('out', type=Path)
    parser.add_argument('--seeds', type=int, nargs='+',default=[0])
    parser.add_argument('--levels', type=int, nargs='+',choices=(0,1,2),default=[0,1,2])
    args = parser.parse_args()
    model = load(args.src).model
    for seed in args.seeds:
        build(model,args.out,seed,args.levels)

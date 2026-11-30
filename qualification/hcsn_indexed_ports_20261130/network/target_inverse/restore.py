"""Recreate a selected full checkpoint exactly by restoring the deterministic frozen matrices."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np
from train import parameters

ORDER=['finance_direct','finance_block','finance_all','brownian_direct','identity_direct']

def save_or_restore(source,destination,seed,restore):
    with np.load(source) as pack:
        frozen=parameters(seed);arrays={}
        for name in ORDER:
            for i,p in enumerate(frozen):
                key=f'{name}_{i}'
                if restore:arrays[key]=pack[key] if key in pack else p
                elif not np.array_equal(pack[key],p):arrays[key]=pack[key]
        np.savez_compressed(destination,**arrays)
    return hashlib.sha256(destination.read_bytes()).hexdigest()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('destination',type=Path)
    p.add_argument('seed',type=int);p.add_argument('--restore',action='store_true');k=p.parse_args()
    print(save_or_restore(k.source,k.destination,k.seed,k.restore))
"""Exhaust all balanced one-bit readouts of a known, previously observed endpoint."""
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from past_index import evaluate


def codebook():
    codes = np.zeros((6435,16))
    for j, rest in enumerate(itertools.combinations(range(1,16),7)):
        codes[j,[0,*rest]] = 1
    return codes


def score(rho,codes):
    params=evaluate(rho,96)
    means=np.asarray(params['packing'][-1]['conditional_means'])[:,[0,2]]
    totals=np.array(params['continuous_endpoint_explained_variance'])[[0,2]]
    # Each code gives two equally probable conditional means.
    group_means=codes@means/8
    variance=(group_means-means.mean(0))**2
    return variance/totals


def main():
    codes=codebook()
    train=score(-.5,codes)
    sign=tuple(range(8))
    absolute=(0,1,2,3,12,13,14,15)
    def index(bits):
        return next(j for j,row in enumerate(codes) if tuple(np.flatnonzero(row))==bits)
    selected={'direction':index(sign),'outer_half':index(absolute),
              'fit_completed':int(np.argmax(train[:,0])),'fit_future':int(np.argmax(train[:,1])),
              'fit_maximin':int(np.argmax(train.min(axis=1)))}
    stored={}
    for rho in [-.5,-.65,-.35]:
        utility=score(rho,codes)
        simultaneous=int(np.argmax(utility.min(axis=1)))
        stored[str(rho)]={
            'fixed_codes':{key:utility[i].tolist() for key,i in selected.items()},
            'refit_individual_oracle':utility.max(axis=0).tolist(),
            'refit_maximin_oracle':utility[simultaneous].tolist(),
            'refit_maximin_bins':np.flatnonzero(codes[simultaneous]).tolist()
        }
        assert np.all(utility>=0) and np.max(utility)<1.
    out=dict(candidate_count=len(codes),canonical_code_sets={
        key:np.flatnonzero(codes[i]).tolist() for key,i in selected.items()},
        targets=['first window retrospectively','following window prospectively'],results=stored)
    Path(sys.argv[1]).write_text(json.dumps(out,indent=2)+'\n')
    for rho,r in stored.items():print(rho,r['fixed_codes'],flush=True)

if __name__=='__main__':
    main()

"""Reciprocal disjoint-writer experiments using both official UCI Optdigits files."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from sklearn.utils import Bunch
from threadpoolctl import threadpool_limits
from feature_ablation import quadratic_exp
from matched_time import LEVELS,run_method

SEEDS=(68023,72019,75011)
DIGESTS=('e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd',
         '6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')
NAMES=('direct_fisher','bp_random','bp_after_fisher','generic_direct','linear_discriminant','nearest','rbf_svm')


class Views:
    def __init__(self,raw,fit):
        self.raw=raw
        train=raw[fit]/16.
        self.mean=train.mean(axis=0)
        self.sd=np.maximum(train.std(axis=0),.10)
        self.cache={}

    def __getitem__(self,ids):
        key=id(ids)
        if key not in self.cache:
            self.cache[key]=(self.raw[ids]/16.-self.mean)/self.sd
        return self.cache[key]


def split(source,target,y,seed):
    rng=np.random.default_rng(seed)
    tr,va=[],[]
    for c in range(10):
        ids=rng.permutation(source[y[source]==c])
        cutoff=int(.8*len(ids))
        tr.extend(ids[:cutoff]);va.extend(ids[cutoff:])
    return rng,(np.array(tr),np.array(va),target)


def simple(method,seed,ds,src,tst):
    start=perf_counter()
    _,(tr,va,te)=split(src,tst,ds.target,seed)
    clf=KNeighborsClassifier(n_neighbors=1,algorithm='brute',n_jobs=1) if method=='nearest' else SVC(C=10.,gamma='scale')
    clf.fit(ds.data[tr]/16.,ds.target[tr])
    acc=float(clf.score(ds.data[va]/16.,ds.target[va]))
    elapsed=perf_counter()-start
    start=perf_counter()
    target=float(clf.score(ds.data[te]/16.,ds.target[te]))
    return dict(method=method,records=[dict(step=0,dev=acc,time=elapsed,test=target)],
                test_prediction_s=perf_counter()-start)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--price-dir',type=Path,default=Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201'/'deep-native-direct')
    p.add_argument('--train-file',type=Path,required=True);p.add_argument('--test-file',type=Path,required=True)
    p.add_argument('--output',type=Path,default=Path('writer_results.json'))
    a=p.parse_args()
    sys.path.insert(0,str(a.price_dir.resolve()))
    from native_graph import prices
    vals=[]
    for path,sha in zip((a.train_file,a.test_file),DIGESTS):
        assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
        vals.append(np.loadtxt(path,delimiter=',',dtype=int))
    full=np.vstack(vals);ds=Bunch(data=full[:,:64],target=full[:,-1])
    ids=np.arange(5620); uci_train,uci_test=ids[:3823],ids[3823:]
    results=[]
    for direction,source,target in (('13_to_30',uci_test,uci_train),('30_to_13',uci_train,uci_test)):
        def prepare(seed,ds):
            rng,parts=split(source,target,ds.target,seed)
            return rng,parts,Views(ds.data,parts[0])
        with threadpool_limits(limits=1):
            for j,seed in enumerate(SEEDS):
                for method in np.roll(list(NAMES),2*j):
                    if method in ('nearest','rbf_svm'):
                        row=simple(method,seed,ds,source,target)
                    elif method=='generic_direct':
                        row=run_method('direct_fisher',seed,ds,quadratic_exp,prepare)
                        row['method']=method
                    else:
                        row=run_method(method,seed,ds,prices,prepare)
                    row['first']={str(l):next((r for r in row['records'] if r['dev']>=l),None) for l in LEVELS}
                    results.append(dict(direction=direction,seed=seed,**row))
                print(f'{direction} {seed} completed.',flush=True)
    a.output.write_text(json.dumps(dict(seeds=SEEDS,levels=LEVELS,source_sha256=DIGESTS,
                                       records=results),indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()

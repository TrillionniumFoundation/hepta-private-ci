"""Preregistered paired world bootstrap, recomputing pooled tail risk."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw)


def main(root):
    started, cpu = time.monotonic(), time.process_time()
    protocol, result = load(root/'PROTOCOL.json'), load(root/'RESULT.json')
    raw=Path(__file__).read_bytes()
    assert protocol['sources']['statistics.py']=={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    records = load(root/'TEST_PMF_RECORDS.private.json.gz')
    n = len(records)
    assert n == protocol['test_worlds'] == result['test_worlds']
    config = protocol['statistics']
    b = config['bootstrap_replicates']
    rng = np.random.default_rng(config['bootstrap_seed'])
    weights = rng.multinomial(n,np.full(n,1/n),size=b)/n
    report = {'schema':'hepta-original-head147-paired-world-statistics-v3','worlds':n,'protocol':config,
              'resamples':b,'resample_weights_sha256':hashlib.sha256(weights.astype('<f8').tobytes()).hexdigest(),
              'scope':'pointwise approximate bootstrap intervals; exact finite-mixture points; no simultaneous superiority claim',
              'laws':{}}
    for law in ('learned','independent'):
        boot, points, world_means, world_calls = {}, {}, {}, {}
        labels = protocol['report_all']
        for label in labels:
            rows = [row['laws'][law][label] for row in records]
            support = sorted({F(r) for row in rows for r,p in row['payoff'] if F(p)})
            positions = {r:i for i,r in enumerate(support)}
            mass = np.zeros((n,len(support)))
            for i,row in enumerate(rows):
                assert sum((F(p) for r,p in row['payoff']),F(0))==1
                for reward,probability in row['payoff']:
                    mass[i,positions[F(reward)]] += float(F(probability))
            values = np.asarray([float(r) for r in support])
            means = np.asarray([float(F(row['mean'])) for row in rows])
            calls = np.asarray([float(F(row['calls'])) for row in rows])
            assert np.max(abs(mass@values-means))<1e-12
            world_means[label],world_calls[label] = means,calls
            all_weights = np.vstack((np.full((1,n),1/n),weights))
            mixed = all_weights@mass
            cumulative = np.cumsum(mixed,axis=1)
            take = np.minimum(mixed,np.maximum(.05-(cumulative-mixed),0))
            cvar = -np.sum(take*values,axis=1)/.05
            avgmean,avgcalls = all_weights@means,all_weights@calls
            total = {'mean':avgmean,'pooled_CVaR95':cvar,'calls':avgcalls,
                     'J':avgmean-cvar/4-avgcalls/100}
            points[label] = {key:float(array[0]) for key,array in total.items()}
            for key,point in points[label].items():
                exact = result['metrics'][law][label][key]
                assert exact['lower']-1e-11 <= point <= exact['upper']+1e-11
            boot[label] = {key:array[1:] for key,array in total.items()}
        report['laws'][law] = {'contrasts':{}}
        for first,second in config['contrasts']:
            contrast = {}
            for key in ('mean','pooled_CVaR95','calls','J'):
                differences = boot[first][key]-boot[second][key]
                point = points[first][key]-points[second][key]
                lo,hi = np.quantile(differences,[.025,.975])
                contrast[key] = {'point':point,'pointwise_percentile95':[float(lo),float(hi)]}
            for key,array,width in [('mean',world_means[first]-world_means[second],8.),
                                    ('calls',world_calls[first]-world_calls[second],12.)]:
                half = width*math.sqrt(math.log(40)/(2*n))
                point=float(np.mean(array))
                contrast[key]['Hoeffding95'] = [max(-width/2,point-half),min(width/2,point+half)]
                contrast[key]['paired_stddev'] = float(np.std(array,ddof=1))
            report['laws'][law]['contrasts'][first+' minus '+second] = contrast
    report['CPU_seconds'],report['wall_seconds'] = time.process_time()-cpu,time.monotonic()-started
    target=root/'STATISTICS.json'
    with target.open('x') as stream:
        json.dump(report,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write('\n')
    print(json.dumps({'completed':True,'worlds':n,'bootstrap':b,'CPU_seconds':report['CPU_seconds']}))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,required=True)
    main(parser.parse_args().root)

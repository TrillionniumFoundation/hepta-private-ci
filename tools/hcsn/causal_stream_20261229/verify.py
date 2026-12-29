"""Public arithmetic and identity audit, no downloads and no private corpus."""
from pathlib import Path
import json,hashlib,math,sys
HERE=Path(__file__).resolve().parent
BD=HERE.parent/'causal_bounded_20261229'
POOL=HERE.parent/'causal_pool_20261229'/'results'
sys.path.insert(0,str(BD))
from bounded import regret_bound


def read(p):
    return json.loads(p.read_bytes())


def require(v):
    if not v:raise ValueError('identity or statistics mismatch')


def main():
    b=read(BD/'RESULT.json')
    exact={r['id']:r for r in read(POOL/'integer.json')['records']}
    n=components=restores=0
    for size in ['0.1B','0.5B','1B']:
        a=read(HERE/(size+'.json'))
        pool=read((POOL if size=='0.1B' else POOL/size)/'authors.json')
        require(a['size']==size and a['state_bytes']==6)
        require(a['implementation']==hashlib.sha256((HERE/'stream.py').read_bytes()).hexdigest())
        require(a['native']['source_sha256']==b['artifacts']['bounded.hepta'])
        require(a['native']['artifact_sha256']==b['hia']['artifact_sha256'])
        rows=a['records']
        require(len(rows)==len(pool)==21 and set(r['id'] for r in rows)==set(pool))
        for r in rows:
            k=r['id']
            require(r['float_nll']==pool[k][-1]['scores']['sequential']['nll'])
            require(math.isfinite(r['nll']) and r['difference']==r['nll']-r['float_nll'])
            if size=='0.1B':require(r['difference_exact']==r['nll']-exact[k]['nll'])
            require(r['n']==2048 and r['restores']==2048//37)
            require(0<=r['peak']<=float(regret_bound(2048,converted_f64=True)))
        require(a['total_bound']==float(regret_bound(2048,converted_f64=True)))
        require(a['max_delta']==max(abs(r['difference']) for r in rows))
        require(a['peak']==max(r['peak'] for r in rows))
        require(a['total_bytes']==sum(r['n'] for r in rows))
        require(a['components_checked']==a['total_bytes']*256)
        require(a['restores']==sum(r['restores'] for r in rows))
        n+=a['total_bytes']
        restores+=a['restores']
        components+=a['components_checked']
    print(json.dumps(dict(forecasts=n,components=components,restores=restores,reran_streams=False)))


if __name__=='__main__':main()

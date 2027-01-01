"""Predeclared equal-world mixture-tail analysis of immutable saved payoff PMFs."""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import sys
import time


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bound(value):
    scale=10**12
    low=F(value.numerator*scale//value.denominator,scale)
    return dict(display=float(value),lower_exact=str(low),upper_exact=str(low+F(1,scale)))


def cvar(payoff, tail=F(1,20)):
    if sum(payoff.values(),F(0))!=1 or any(m<0 for m in payoff.values()):
        raise ArithmeticError('Invalid complete PMF')
    remain,total=tail,F(0)
    for reward,mass in sorted(payoff.items()):
        take=min(remain,mass)
        total-=reward*take
        remain-=take
        if not remain:
            return total/tail
    raise ArithmeticError('Incomplete tail')


def main(args):
    sys.set_int_max_str_digits(500000)
    start,cpu=time.monotonic(),time.process_time()
    root=args.source
    manifest_raw=(root/'OUTPUT_MANIFEST.json').read_bytes()
    pins={x['name']:x for x in json.loads(manifest_raw)}
    source_result=json.loads((root/'RESULT.json').read_text())
    if not source_result['completed']:
        raise ValueError('Incomplete source evaluation')
    worlds=sorted(k.split('/')[0] for k in pins if k.endswith('/EXACT_DETAILS.json.gz'))
    if len(worlds)!=64:
        raise ValueError('Requires the complete fixed64')
    mixtures={};world_risk=defaultdict(lambda:F(0));world_mean=defaultdict(lambda:F(0))
    per_world=[]
    for world in worlds:
        name=world+'/EXACT_DETAILS.json.gz';raw=(root/name).read_bytes()
        if identity(raw)!={k:pins[name][k] for k in ('bytes','sha256')}:
            raise ValueError('Source mismatch: '+name)
        detail=json.loads(gzip.decompress(raw))
        record={'world':world,'arms':{}}
        for law,arms in detail.items():
            for arm,values in arms.items():
                payoff={F(v['payoff']):F(v['mass']) for v in values['payoff']}
                risk=cvar(payoff);mean=sum((x*p for x,p in payoff.items()),F(0))
                if mean!=F(values['values'][0]):
                    raise ArithmeticError('Saved distribution/value disagreement')
                key=(law,arm)
                if key not in mixtures:mixtures[key]=defaultdict(lambda:F(0))
                for x,p in payoff.items():mixtures[key][x]+=p/F(64)
                world_risk[key]+=risk/F(64);world_mean[key]+=mean/F(64)
                record['arms'][law+'/'+arm]={'mean':str(mean),'CVaR95_loss':str(risk)}
        per_world.append(record)
    pooled={key:cvar(pmf) for key,pmf in mixtures.items()}
    for key in pooled:
        if pooled[key]<world_risk[key]:
            raise ArithmeticError('Mixture tail below mean of per-world tails')
    output={'schema':'hepta.fixed64-pooled-risk.v1','worlds':64,'source_manifest':identity(manifest_raw),
        'source_code':identity(Path(__file__).read_bytes()),'scope':'predeclared equal-weight prospective fixed64 mixture; no fitting, population claim, or production NDU profile',
        'tail_mass':'1/20','calling_cost_inside_tail':False,'production_adoption':False,'laws':{}}
    exact={}
    for (law,arm),risk in pooled.items():
        base=(law,'e6');key=(law,arm)
        data={'mean_utility_delta':world_mean[key]-world_mean[base],
              'pooled_CVaR95_loss':risk,'pooled_CVaR95_loss_delta':risk-pooled[base],
              'mean_per_world_CVaR95_loss':world_risk[key],
              'mean_per_world_CVaR95_loss_delta':world_risk[key]-world_risk[base],
              'mixture_minus_mean_per_world_risk':risk-world_risk[key]}
        output['laws'].setdefault(law,{})[arm]={k:bound(v) for k,v in data.items()}
        exact[law+'/'+arm]={k:str(v) for k,v in data.items()}
    output.update(completed=True,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,
                  checked_world_arm_distributions=len(mixtures)*64,checked_mixture_distributions=len(mixtures))
    args.output.mkdir(parents=True,exist_ok=False)
    (args.output/'RESULT.json').write_text(json.dumps(output,sort_keys=True,indent=2)+'\n')
    (args.output/'EXACT.json.gz').write_bytes(gzip.compress(json.dumps({'aggregates':exact,'per_world':per_world},sort_keys=True).encode(),mtime=0))
    print(json.dumps({k:output[k] for k in ('completed','CPU_seconds','wall_seconds','checked_world_arm_distributions')}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    main(parser.parse_args())

"""Run exact frozen primary endpoints, a flexible hazard, and official-spike sensitivity."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np
from scipy.stats import binomtest
from real_counts import diff


def paired(x,y):
    ids=list(x);z=diff([x[d] for d in ids],[y[d] for d in ids]);d=np.array([x[s]-y[s] for s in ids]);nz=d!=0
    z.update(donors=len(d),lower=int((d<0).sum()),higher=int((d>0).sum()),sign_two_sided=float(binomtest((d[nz]<0).sum(),nz.sum()).pvalue) if nz.any() else 1.)
    return z


def concordance(raw):
    c0=c1=both=zero=0;delays=[];n=0;sp=off=0;windows=0
    for v in raw.values():
        for r in v['rows']:
            a,b=r[5:7];sp+=len(a);off+=len(b);windows+=1
            if a and b:both+=1;delays.append(b[0]-a[0])
            elif a:c0+=1
            elif b:c1+=1
            else:zero+=1
            n+=int(len(a)!=len(b))
    dt=np.array(delays)
    return dict(windows=windows,physical_spikes=sp,official_spikes=off,both_first=both,physical_only=c0,official_only=c1,neither=zero,
                unequal_count=n,official_minus_crossing_median_ms=float(np.median(dt)) if both else None,
                first_within_ms={str(t):int((abs(dt)<=t).sum()) for t in (1,3,10)})


def main():
    a=argparse.ArgumentParser();a.add_argument('--data',type=Path,required=True);a.add_argument('--output',type=Path,required=True)
    z=a.parse_args();read=lambda p:json.loads(Path(p).read_text());raw=read(z.data);results={}
    historical=json.loads(Path('sweep_fitted.json').read_text())['fitted']['fold']
    if set(historical)&set(raw):raise ValueError('outer test and fitting donors overlap')
    with TemporaryDirectory() as temp:
        tmp=Path(temp);heads=['--pricing','pricing.py','--pde-component','physical_backward.py','--debt','true_debt_fitted.json','--gamma','gamma_fitted.json']
        for label in ('crossing','official'):
            if label=='official':
                raw2={d:dict(v,rows=[row[:5]+[row[6],row[6],row[7]] for row in v['rows']]) for d,v in raw.items()}
                src=tmp/'official.json';src.write_text(json.dumps(raw2,separators=(',',':')))
            else:src=z.data
            tasks={'sweep':['sweep_calibration.py',*heads,'--reset','count_fitted.json','--limited','post_spike_fitted.json','--frozen','sweep_fitted.json'],
                'time':['martingale_fit.py',*heads,'--prices','price_fitted.json','--frozen','martingale_time_fitted.json'],
                'flex':['flexible_onset.py','--folds','sweep_fitted.json','--frozen','flexible_fitted.json']}
            outputs={}
            for key,command in tasks.items():
                dest=tmp/(key+'.json');subprocess.run([sys.executable,*command,'--data',str(src),'--output',str(dest)],check=True)
                outputs[key]=read(dest)
            p=outputs['sweep'];q=outputs['time'];f=outputs['flex'];by={}
            for d in raw:
                by[d]=dict(physical_binary=p['by']['physical_adaptive'][d]['binary'],nb_binary=p['by']['nb_adaptive'][d]['binary'],
                    logistic_binary=p['by']['logistic_adaptive'][d]['binary'],flex_binary=f['by'][d]['adaptive']['binary'],
                    physical_exact_time=q['by']['bond'][d]['joint'],power_exact_time=q['by']['power'][d]['joint'],
                    loglogistic_exact_time=q['by']['loglogistic'][d]['joint'],flex_exact_time=f['by'][d]['exact_time'])
            pairs={}
            for metric,x,bs in [('binary','physical_binary',['nb_binary','logistic_binary','flex_binary']),('time','physical_exact_time',['loglogistic_exact_time','flex_exact_time','power_exact_time'])]:
                for y in bs:pairs[x+'_minus_'+y]=paired({d:v[x] for d,v in by.items()},{d:v[y] for d,v in by.items()})
            results[label]=dict(paired=pairs,by=by,physical_baselines=p['summary'],time=q['summary'],flex=f['summary'])
    z.output.write_text(json.dumps(dict(concordance=concordance(raw),donors=len(raw),results=results),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()

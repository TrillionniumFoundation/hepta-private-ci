"""Score exact wall events, controls and integration stability on both reserved stimulus panels."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np
from fit import ARMS,Kernel,Native,OLD,ROOT,Weights,hard_counts,read_data,sha,write
from model import filter_design

# Load the original implementation separately for its numerically identical data preparation.
def legacy(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m
    spec.loader.exec_module(m);return m
wave_metrics=legacy('bound_voltage_evaluation',OLD/'evaluate.py')


def extra_data():
    # Private module namespace only changes where this reader finds its independent source files.
    reader=legacy('second_voltage_panel_reader',OLD/'model.py');reader.ROOT=ROOT
    return reader.read_data('external')


def compare(a,b):
    keys=sorted(a);d=np.asarray([a[k]-b[k] for k in keys]);n=len(d)
    signs=(np.arange(1<<n)[:,None]>>np.arange(n))%2*2.-1
    leave=(d.sum()-d)/(n-1)
    return dict(donors=n,mean_full_minus_control=float(d.mean()),full_lower=int(sum(d<0)),exact_sign_flip_p=float(np.mean(abs(signs@d)>=abs(d.sum())-1e-12)),
                leave_one_out_range=[float(leave.min()),float(leave.max())])


def shift_control(d,u,rest):
    pred=true=matched=0
    for a,b in zip(d.edges[:-1],d.edges[1:]):
        x=u[a:b];hits=np.flatnonzero((np.r_[rest,x[:-1]]<0)&(x>=0)); hits=hits[hits>=10]+20;hits=hits[hits<b-a]
        n=d.spikes[a:b];idx=np.flatnonzero(n[10:])+10;obs=np.repeat(idx,n[idx]);
        pred+=len(hits);true+=len(obs);matched+=wave_metrics.match(hits,obs)
    return wave_metrics.event_result(pred,true,matched)


def constant(d,rates):
    errors={}
    for a,b,row in zip(d.edges[:-1],d.edges[1:],d.sweeps):
        n=(b-a-10)//40;true=d.spikes[a+10:a+10+n*40].reshape(n,40).sum(1)
        err=true-rates[row[3]];v=errors.setdefault(row[0],[0.,0]);v[0]+=float(err@err);v[1]+=n
    group={k:float(np.sqrt(v/n)) for k,(v,n) in errors.items()};return float(np.mean(list(group.values()))),group


def run(label):
    spec=json.loads((ROOT/'seal.json').read_text());old=json.loads((OLD/'seal.json').read_text())
    for k,h in spec['training_sources'].items():
        if sha(ROOT/k)!=h:raise ValueError('sealed training source mismatch')
    d=extra_data() if label=='additional' else read_data('external' if label=='previous' else 'dev');panel=Weights(d)
    k=Kernel();baseline=Native();results={};refined={}
    for arm in (*ARMS,'voltage_only'):
        p=np.array(old['physical']['full']['params'] if arm=='voltage_only' else spec['arms'][arm]['params']);series={}
        for sub in (2,4,8):
            if arm=='voltage_only':_,_,v,u=baseline.compute(d,'full',p,substeps=sub)
            else:_,_,v,u,_=k.apply(panel,arm,p,sub=sub)
            wave=wave_metrics.metrics(d,v,u,p[4]);avg,ind=hard_counts(d,u,p[4]);e=wave['events'];series[str(sub)]={
                'count_rmse':avg,'voltage_rmse':wave['mean_donor_rmse_mV']['subthreshold'],'events':e}
            if sub==2:
                results[arm]=dict(hard_count_rmse=avg,by_donor=ind,waveform=wave,fixed_shift_100ms=shift_control(d,u,p[4]))
        refined[arm]=series
    rate,ind=constant(d,spec['constant_by_stimulus']);results['constant_rate']=dict(hard_count_rmse=rate,by_donor=ind)
    h=old['controls']['history'];results['voltage_history']=wave_metrics.metrics(d,filter_design(d,h['tau'])@np.array(h['coeff']))
    paired={arm:compare(results['full']['by_donor'],results[arm]['by_donor']) for arm in ('generic','off_put','fast_only','voltage_only','constant_rate')}
    summary=dict(panel=label,donors=len(set(p[0] for p in d.sweeps)),sweeps=len(d.sweeps),bins=len(d.response),
        binding_sha256=sha(ROOT/'seal.json'),models=results,paired=paired,refined=refined)
    write(ROOT/f'{label}-evaluation.json',summary)
    print(label,[(a,round(results[a]['hard_count_rmse'],5),results[a].get('waveform',{}).get('events')) for a in (*ARMS,'voltage_only','constant_rate')],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('panel',choices=('additional','previous','dev'));run(p.parse_args().panel)

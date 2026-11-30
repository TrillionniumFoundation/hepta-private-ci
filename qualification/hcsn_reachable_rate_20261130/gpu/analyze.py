"""Audit gate/selection, summarize fixed-budget and cold threshold endpoints from ROCm receipts."""
import ast
import hashlib
import json
from pathlib import Path
import re

import numpy as np


ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    data=ROOT/'results';journal=read(data/'campaign.json')
    assert journal==read(ROOT/'original-pty-campaign.json')
    pty=read(ROOT/'pty-summary.json')
    assert pty['exit_code']==0 and len(pty['lines'])==15
    lines={}
    for line in pty['lines']:
        seed,family,mode,step,metrics=line.split(' ',4)
        lines[(int(seed),family,mode)]=(int(step),ast.literal_eval(metrics))
    dev=read(ROOT/'device.json')
    assert dev['device']['torch_hip'] and dev['kernel_event_ms']>0 and dev['kernel_trace']['count']>0
    rows=[]
    for j in journal:
        f=data/j['name']/'result.json'
        assert sha(f)==j['result_sha256']
        r=read(f)
        key=(r['seed'],r['family'],r['mode'])
        assert lines[key]==(r['selected']['step'],r['held'])
        if r['mode']=='gate':
            candidates=[s for s in r['candidates'] if s['accuracy']>=.9 and s['nll']<=1.75]
            best=candidates[0] if candidates else r['candidates'][-1]
        else:
            max_acc=max(s['accuracy'] for s in r['candidates'])
            candidates=[s for s in r['candidates'] if s['accuracy']>=max_acc-.01-1e-12]
            best=min(candidates,key=lambda s:(s['nll'],s['elapsed_from_python_entry']))
        assert best==r['selected']
        assert j['held']==r['held']
        joint=(best['accuracy']>=.9 and best['nll']<=1.75 and r['held']['accuracy']>=.9 and r['held']['nll']<=1.75)
        assert joint==j['joint_gate']
        if r['timing_seconds']['summed_synchronized_optimizer_seconds']>0:
            assert len(r['gradient_devices'])==12 and set(r['gradient_devices'].values())=={'cuda:0'}
            assert set(r['optimizer_moment_devices'].values())=={'cuda:0'} and any(v>0 for v in r['max_training_parameter_change'].values())
        saved=data/j['name']/'held.npz'
        valid=False
        if saved.is_file() and sha(saved)==r['held_sha256']:
            with np.load(saved,allow_pickle=False) as v:
                z=v['logits'];y=v['label']
                assert np.array_equal(y,np.repeat(np.arange(10),220)) and z.shape==(2200,10)
                z=z-z.max(1,keepdims=True)
                nll=np.mean(np.log(np.exp(z).sum(1))-z[np.arange(len(y)),y])
                assert int((z.argmax(1)==y).sum())==r['held']['correct'] and abs(nll-r['held']['nll'])<1e-10
            valid=True
        rows.append(dict(**j,selected_step=best['step'],optimizer_seconds=r['timing_seconds']['summed_synchronized_optimizer_seconds'],
                         actual_gradient_device_tensors=len(r['gradient_devices']),raw_npz_recomputed=valid))
    results=dict(rows=rows,device_name=dev['device']['name'],event_milliseconds=dev['kernel_event_ms'],
                 attestation_kernel_events=dev['kernel_trace']['count'],raw_recomputed=sum(r['raw_npz_recomputed'] for r in rows))
    (ROOT/'analysis.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    print('15 SHA-pinned endpoint documents; independently scored held .npz files',results['raw_recomputed'])


if __name__=='__main__':main()

"""Independently check the stopped/deployed GPU or CPU benchmark on its result directory."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def verify(root):
    journal=json.loads((root/'campaign.json').read_text())
    dev=json.loads((root/'device.json').read_text())
    rates=set();sources=set();rows=[];seen=set();disk_by_seed_fam={}
    expected=np.repeat(np.arange(10),220)
    for j in journal:
        name=j['name'];assert name not in seen;seen.add(name)
        folder=root/name;rfile=folder/'result.json';assert digest(rfile)==j['result_sha256']
        r=json.loads(rfile.read_text());sources.add(r['source']);rates.add(r['rate'])
        assert (r['mode'],r['family'],r['seed'])==(j['mode'],j['family'],j['seed'])
        assert dev['device']['requested_device']==r['device']['requested_device']
        for c in r['candidates']:assert c['sha256']==digest(folder/c['file'])
        f=folder/'held.npz';assert r['held_sha256']==digest(f)
        with np.load(f,allow_pickle=False) as v:
            a=v['logits'];y=v['label'];assert np.array_equal(y,expected) and a.shape==(2200,10) and np.isfinite(a).all()
            correct=int((a.argmax(1)==y).sum());z=a-a.max(1,keepdims=True)
            nll=float(np.mean(np.log(np.exp(z).sum(1))-z[np.arange(len(y)),y]))
        assert r['held']['correct']==correct and abs(nll-r['held']['nll'])<=1e-10
        if r['mode']=='gate':
            g=[c for c in r['candidates'] if c['accuracy']>=.90 and c['nll']<=1.75]
            target=g[0] if g else r['candidates'][-1]
        elif r['mode']=='budget':
            a0=max(c['accuracy'] for c in r['candidates'])
            target=min((c for c in r['candidates'] if c['accuracy']>=a0-.01-1e-12),key=lambda c:(c['nll'],c['elapsed_from_python_entry']))
        else:target=r['candidates'][-1]
        assert target==r['selected']
        gate=(target['accuracy']>=.90 and target['nll']<=1.75 and correct/len(expected)>=.90 and nll<=1.75)
        assert r['joint_gate']==j['joint_gate']==gate
        used=bool(r['gradient_devices'])
        if r['device']['requested_device'].startswith('cuda') and used:
            assert all(v.startswith('cuda') for v in r['gradient_devices'].values())
            assert all(v.startswith('cuda') for v in r['optimizer_moment_devices'].values())
            assert any(v>0 for v in r['max_training_parameter_change'].values())
        rows.append({'seed':r['seed'],'family':r['family'],'mode':r['mode'],'selected_step':target['step'],
                     'cold_seconds':j['cold_seconds'],'held_accuracy':correct/len(expected),'held_nll':nll,
                     'joint_gate':gate,'on_device_optimizer_steps':used})
    assert len(sources)==len(rates)==1
    if dev['device']['requested_device'].startswith('cuda'):
        assert dev['device']['torch_hip'] not in ('None','') and dev['kernel_event_ms']>0
    return {'device':dev['device'],'kernel_event_ms':dev['kernel_event_ms'],'trace':dev['kernel_trace'],
            'source':next(iter(sources)),'completed_endpoints':len(rows),'rows':rows}


if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))

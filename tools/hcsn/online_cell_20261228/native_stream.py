"""Longer HIA path, one selected full-length public stream. Host scheduling only."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from time import monotonic
import numpy as np

from .replay import inputs,Local,SIZES
from ..renewal_evidence_20261228.native_fields import Fields
from ..renewal_evidence_20261228.native_renewal import NativeRenewal
from ..renewal_evidence_20261228.native_dense import NativeAffine


def qualified(core,affine,renew,models,drive,ledger,panel_path,size,replay,save):
    panel = json.loads(panel_path.read_bytes())
    index = next(i for i,v in enumerate(panel) if len(v['y'])==128 and len(set(v['y']))>1)
    start = monotonic()
    lane = index%4
    x = inputs(panel)[index:index+1].copy()
    pin = {r['size']:r['manifest'] for r in map(json.loads,ledger.read_text().splitlines())}[size]
    before = renew.lanes
    affine.reset()
    with Local(models/size,drive/size,pin) as model:
        ref,prior,terminal = model.forward(x)
        model.used.clear()
        model.modified.clear()
        stamp = monotonic()
        h,heads,state,peaks = core.forward(model,x,affine,renew)
        elapsed = monotonic()-stamp
        n = x.shape[1]
        if (model.used!=set(model.tensors) or model.modified!={'blocks.0.drive.weight'}
                or affine.once!=model.manifest['counts']['parameter_scalars']
                or affine.macs+affine.rows!=n*affine.once
                or renew.lanes-before!=n*model.cfg.layers*model.cfg.width):
            raise ArithmeticError('incomplete numerical path')
        def err(a,b):
            v = np.max(np.abs(a-b))
            if not np.isfinite(v):
                raise ArithmeticError('non-finite error')
            return float(v)
        errors = {k:err(heads[k],prior[k]) for k in heads}
        state_error = max(err(a,b) for p,q in zip(terminal,state,strict=True)
                          for a,b in zip(p,q,strict=True))
        actions = np.where(heads['ACT'][0,:,lane]>0,lane+1,0)
        baseline = np.where(prior['ACT'][0,:,lane]>0,lane+1,0)
        y = np.array(panel[index]['y'][8:])
        first = sum(len(s['y'])-1 for s in panel[:index])
        with np.load(replay/(size+'.npz'),allow_pickle=False) as z:
            weights,bias = z['weight'][first:first+n-1],z['bias'][first:first+n-1]
            reference_hidden = z['h'][index]
            actual = np.sum(h[0,:-1]*weights,axis=1)+bias
            expected = np.sum(reference_hidden[:-1]*weights,axis=1)+bias
        def brier(a):
            return float(((a[7:].clip(0,1)-y)**2).mean())
        record = dict(size=size,parent=model.identity,drive_manifest=pin,stream=index,
            repo=panel[index]['repo'],workflow=panel[index]['workflow'],active_lane=lane,n=n,
            panel_hash=sha256(panel_path.read_bytes()).hexdigest(),inputs=sha256(x.tobytes()).hexdigest(),
            seconds_reference_and_load=stamp-start,seconds_native_checked=elapsed,
            tensors=len(model.used),products=affine.macs,verified_rows=affine.rows,
            state_pairs=renew.lanes-before,peak_drive_clock_gate=peaks.tolist(),
            head_max=errors,hidden_error=err(h,ref),state_error=state_error,
            changed_actions=int((actions!=baseline).sum()),
            actual_forecast_flips=int(((heads['PRED'][0,7:-1,lane]>=.5)!=(prior['PRED'][0,7:-1,lane]>=.5)).sum()),
            saved_vs_reference=err(reference_hidden,ref[0]),
            host_replayed_rows=dict(count=len(actual),max_error=err(actual,expected),
                    flips=int(np.sum((actual[7:]>=.5)!=(expected[7:]>=.5))),
                    native_hidden_brier=brier(actual),saved_hidden_brier=brier(expected)))
        save.mkdir(exist_ok=True,parents=True)
        np.savez_compressed(save/(size+'.npz'),h=h,reference=ref,terminal=np.array(state),
                            reference_terminal=np.array(terminal),host=actual,**heads)
        return record


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('models','drive','ledger','panel','replay','save'):
        p.add_argument(key,type=Path)
    p.add_argument('sizes',choices=SIZES,nargs='+')
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        core,affine,renew = Fields(tmp),NativeAffine(tmp),NativeRenewal(tmp)
        for s in a.sizes:
            output = qualified(core,affine,renew,a.models,a.drive,a.ledger,a.panel,s,a.replay,a.save)
            print(json.dumps(output,allow_nan=False),flush=True)

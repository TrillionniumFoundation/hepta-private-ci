"""Freeze public PenDigits, writer-preserving splits, and native-price tables."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
from time import perf_counter
import zipfile
import zlib

import numpy as np
from scipy.integrate import solve_ivp
from sklearn.model_selection import train_test_split

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import scalar

ARCHIVE_SHA='1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64'


def sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def build(archive):
    before=perf_counter()
    raw=archive.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        train,test=[np.loadtxt(io.BytesIO(bundle.read('pendigits.'+name)),delimiter=',',dtype=np.int16) for name in ('tra','tes')]
    assert train.shape==(7494,17) and test.shape==(3498,17)
    assert np.all((train[:,:16]>=0)&(train[:,:16]<=100)) and np.all((test[:,:16]>=0)&(test[:,:16]<=100))
    assert np.all((train[:,16]>=0)&(train[:,16]<10)) and np.all((test[:,16]>=0)&(test[:,16]<10))
    read_seconds=perf_counter()-before
    before=perf_counter()
    fit_index,val_index=train_test_split(np.arange(len(train)),test_size=.1,stratify=train[:,16],random_state=64000)
    fit_x=train[fit_index,:16].reshape(-1,8,2).astype(np.float64)
    mean=fit_x.mean((0,1));std=fit_x.std((0,1))
    assert len(fit_index)==6744 and len(val_index)==750 and np.all(std>0)
    split_seconds=perf_counter()-before
    before=perf_counter()
    table=scalar.HermitePrices(1025)
    y0,y1=table.values[:-1],table.values[1:]
    d0,d1=table.slopes[:-1]*table.step,table.slopes[1:]*table.step
    delta=y1-y0
    coeff64=np.stack((y0,d0,3*delta-2*d0-d1,-2*delta+d0+d1),axis=-1)
    coeff32=coeff64.astype(np.float32)
    table_seconds=perf_counter()-before
    before=perf_counter()
    table_check,step_check=scalar.table_and_step_checks()
    grid=np.unique(np.r_[np.linspace(0,scalar.R,1025),np.linspace(.00013,scalar.R-.00013,258)])
    gold=np.stack(scalar.prices_right(grid,True),axis=1)
    coordinate=(grid.astype(np.float32)*np.float32(1024/scalar.R)).clip(0,1024)
    index=np.minimum(coordinate.astype(int),1023);t=(coordinate-index.astype(np.float32))[:,None]
    c=coeff32[index]
    value=((c[:,:,3]*t+c[:,:,2])*t+c[:,:,1])*t+c[:,:,0]
    derivative=((3*c[:,:,3]*t+2*c[:,:,2])*t+c[:,:,1])*np.float32(1024/scalar.R)
    fp32_error=dict(value_max=float(abs(value-gold[:,:2]).max()),derivative_max=float(abs(derivative-gold[:,2:]).max()))
    assert fp32_error['value_max']<2e-6 and fp32_error['derivative_max']<2e-5
    phases,drives=np.meshgrid(np.r_[np.linspace(-np.pi,np.pi,17),np.pi-1e-7,np.pi+1e-7],[-.2,-1e-6,0.,1e-6,.5,1.2])
    phases,drives=phases.ravel(),drives.ravel()
    ref_native=scalar.rk4(phases,scalar.I_CRIT+drives,4,price=table)
    ref_plain=scalar.rk4(phases,drives,4,price=table,plain=True)
    rate=float(np.sqrt(scalar.BOTTLENECK))
    def plain_rate_steps(count):
        phi=phases.copy();h=.2/count
        field=lambda value:rate*scalar.omega(value,drives,plain=True)
        for _ in range(count):
            k1=field(phi);k2=field(phi+h*k1/2);k3=field(phi+h*k2/2);k4=field(phi+h*k3)
            phi+=h*(k1+2*k2+2*k3+k4)/6
        return phi
    ref_plain_rate=plain_rate_steps(4)
    solved=solve_ivp(lambda t,phi:rate*scalar.omega(phi,drives,plain=True),(0,.2),phases,
                     method='DOP853',rtol=2e-13,atol=2e-14,max_step=.0125)
    assert solved.success
    step_check.append(dict(arm='circle_plain_rate',rate_scale=rate,phase_current_pairs=len(phases),
                           h_005_phase_max_error=float(abs(ref_plain_rate-solved.y[:,-1]).max()),
                           h_0025_phase_max_error=float(abs(plain_rate_steps(8)-solved.y[:,-1]).max())))
    check_seconds=perf_counter()-before
    arrays=dict(train_raw=train[:,:16].astype(np.uint8),train_label=train[:,16].astype(np.uint8),
                test_raw=test[:,:16].astype(np.uint8),test_label=test[:,16].astype(np.uint8),
                fit_index=fit_index.astype(np.int32),val_index=val_index.astype(np.int32),mean=mean,std=std,
                coeff64=coeff64,coeff32=coeff32,price_check_x=grid,price_check_gold=gold,
                phase_check_start=phases,phase_check_drive=drives,phase_native_reference=ref_native,
                phase_plain_reference=ref_plain,phase_plain_rate_reference=ref_plain_rate)
    before=perf_counter()
    target=HERE/'fixture.npz'
    np.savez_compressed(target,**arrays)
    fixture=target.read_bytes()
    packing_seconds=perf_counter()-before
    manifest=dict(schema='hcsn-smooth-phase-input-v1',archive_path=str(archive),archive_sha256=ARCHIVE_SHA,
                  archive_bytes=len(raw),official_source='https://archive.ics.uci.edu/static/public/81/pen%2Bbased%2Brecognition%2Bof%2Bhandwritten%2Bdigits.zip',
                  fixture_sha256=hashlib.sha256(fixture).hexdigest(),fixture_bytes=len(fixture),
                  arrays={k:dict(shape=v.shape,dtype=str(v.dtype),sha256=sha(v)) for k,v in arrays.items()},
                  constants=dict(R=scalar.R,alpha=scalar.ALPHA,beta=scalar.BETA,I_critical=scalar.I_CRIT,
                                 loss_zero=float(scalar.BASE_LOSS),right_loss_derivative_zero=scalar.DL_ZERO,
                                 near_onset_plain_rate_scale=rate),
                  input_checks=dict(table=table_check,one_token_rk4=step_check,fp32_polynomial=fp32_error),
                  preparation_seconds=dict(archive_read_verify_parse=read_seconds,split_and_normalization=split_seconds,
                                           table_construction=table_seconds,numerical_checks=check_seconds,fixture_pack=packing_seconds))
    sources=[Path(__file__),HERE/'experiment.py',HERE/'PROTOCOL.zh.md',HERE.parent/'scalar.py',
             scalar.NATIVE/'native_graph.py',scalar.NATIVE/'native_contract.py']
    manifest['source_sha256']={str(p.relative_to(HERE.parents[3])):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    payload=base64.b64encode(zlib.compress(fixture,9)).decode()
    program=(HERE/'experiment.py').read_text()+"\nPAYLOAD="+repr(payload)+"\nBUILD_META="+repr(manifest)+"\nif __name__=='__main__':\n    entry(PAYLOAD,BUILD_META)\n"
    (HERE/'benchmark.py').write_text(program)
    manifest['benchmark_sha256']=hashlib.sha256(program.encode()).hexdigest()
    manifest['benchmark_bytes']=len(program.encode())
    (HERE/'build_manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:manifest[k] for k in ['archive_sha256','fixture_sha256','fixture_bytes','benchmark_sha256','benchmark_bytes','preparation_seconds','input_checks']},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    build(args.archive)

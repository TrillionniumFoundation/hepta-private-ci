"""Full native continuous input JVP and seven heads on actual first-drive checkpoints."""
import argparse
import ctypes as ct
from hashlib import sha256
import json
import math
from pathlib import Path
import resource
import tempfile
from time import perf_counter_ns

import numpy as np

from bridge import build, check, Clock, Q, MAX_STEPS
import reference as ref
from tools.hcsn.internal_edit_20261228.local import Local
from tools.hcsn.renewal_evidence_20261228.native_fields import Fields
from tools.hcsn.renewal_evidence_20261228.native_dense import NativeAffine

S = 1 << 27
EPS = 2**-12
LENGTH = {'0.1B':17,'0.5B':5,'1B':4}


def trunc(v,d):
    return np.sign(v)*(abs(v)//d)


class RMS:
    def __init__(self,directory,frontend):
        p,self.report = build(directory,'q27_tangent',frontend)
        self.lib = ct.CDLL(str(p))
        self.fun = self.lib.q27_tangent
        self.fun.argtypes = (ct.c_void_p,ct.c_uint64)*2
        self.fun.restype = ct.c_uint64

    def row(self,h,dh):
        check(h.shape == dh.shape and h.ndim==1 and 1<=h.size<=4096
              and h.dtype == dh.dtype and h.dtype in (np.float32,np.float64)
              and np.abs(h).max() <=16 and np.abs(dh).max() <=.125, 'RMS input')
        data = np.rint(np.column_stack((h,dh)).astype(np.float64)*S).astype('<i8')
        out = np.empty_like(data)
        q,v = data.T
        mean = int(((q*q+4096)//8192).sum())//q.size
        r = math.isqrt(mean*8192+18014398509)
        check(r>=S//8, 'RMS denominator')
        z = trunc(q*S,r)
        w = trunc(v*S,r)
        check(abs(z).max() <=16*S and abs(w).max() <=S, 'RMS product bound')
        alpha = int(trunc(((z*w+S//2)//S).sum(),q.size))
        expected = w-(z*alpha+S//2)//S
        status = self.fun(data.ctypes.data,data.nbytes,out.ctypes.data,out.nbytes)
        check(status==0 and np.array_equal(out[:,0],z) and np.array_equal(out[:,1],expected),
              'Q27 normalization or tangent')
        return out/S,r/S


def sequence(n):
    rng = np.random.default_rng(91221)
    sign = rng.integers(-1,2,(n,4))
    allow = rng.integers(0,2,(n,4))
    fee = rng.integers(1,8,(n,4))/8
    direction = np.zeros_like(fee)
    direction[:,0] = .03125
    def encode(t):
        raw = np.hstack((sign,abs(sign),fee+t*direction,allow))
        return np.hstack((raw,np.sqrt(1-raw*raw)))
    x = encode(0)
    dx = np.zeros_like(x)
    dx[:,8] = direction[:,0]
    dx[:,24] = -direction[:,0]*fee[:,0]/x[:,24]
    return x,dx,encode(EPS),encode(-EPS)


def full(model, n, jet, rms, fields, affine):
    start = perf_counter_ns()
    x,dx,plus,minus = sequence(n)
    ref32 = model.forward(x[None].astype('<f4'))
    model.used.clear()
    model.modified.clear()
    affine.reset()
    d,L = model.cfg.width,model.cfg.layers
    rho = model.cfg.effective_residual_scale

    def mapped(name,h,dh,r):
        W,b = model.pair(name)
        val = affine.linear(h[None],W,b)[0]
        tangent = affine.linear(dh[None],W,np.zeros_like(b))[0]
        mat = W.astype(np.float64)
        y = r@mat.T
        y[[0,2,3]] += b
        return val,tangent,y

    h,dh,r = mapped('input_projection',x,dx,np.stack([x,dx,plus,minus]))
    rms_min = np.inf
    state_peak, hid_peak, pre_peak = np.zeros(4),np.zeros(2),np.zeros(6)
    register = sha256()
    reference_start = np.tile([.5,.5,0.,0.],(d,1))
    first_call = jet.calls
    for i in range(L):
        p = f'blocks.{i}.'
        rows, den = zip(*(rms.row(u,v) for u,v in zip(h,dh)))
        rms_min = min(rms_min,min(den))
        z,dz = np.moveaxis(np.stack(rows),2,0)
        z0,dz0 = ref.flow.normalize(r[0],r[1])
        zpm = r[2:]/np.sqrt((r[2:]*r[2:]).mean(axis=2,keepdims=True)+1e-6)
        rz = np.array([z0,dz0,*zpm])
        terms = [mapped(p+key,z,dz,rz) for key in ('drive','time','gate')]
        pre = np.stack([v[k] for k in (0,1) for v in terms],axis=-1)
        pre_peak = np.maximum(pre_peak,np.abs(pre).max(axis=(0,1)))
        refpre = np.stack([v[2][k] for k in (0,1) for v in terms],axis=-1)
        actual = []
        state = reference_start
        for pos in range(0,n,MAX_STEPS//d):
            raw = jet.window(pre[pos:pos+MAX_STEPS//d],state)
            ref.integer_check(raw,state)
            state = raw[-1,:,:4]/Q
            actual.append(raw[:,:,:6]/Q)
        values = np.concatenate(actual)
        register.update(values.tobytes())
        truth = ref.oracle(refpre,reference_start)
        state_peak = np.maximum(state_peak,np.max(abs(truth[:,:,:4]-values[:,:,:4]),axis=(0,1)))
        rmix = [truth[:,:,4],truth[:,:,5]]
        for side in (2,3):
            a = np.stack([v[2][side] for v in terms],axis=-1)
            a = np.concatenate([a,np.zeros_like(a)],axis=-1)
            rmix.append(ref.oracle(a,reference_start)[:,:,4])
        y,dy,ry = mapped(p+'out',values[:,:,4],values[:,:,5],np.stack(rmix))
        h = np.array([fields.residual(a,b,rho) for a,b in zip(h,y)])
        dh = np.array([fields.residual(a,b,rho) for a,b in zip(dh,dy)])
        r += rho*ry
        hid_peak = np.maximum(hid_peak,[abs(h-r[0]).max(),abs(dh-r[1]).max()])
    rows = {}
    for name in model.cfg.heads:
        head,der,tr = mapped('heads.'+name,h,dh,r)
        register.update(head.tobytes())
        register.update(der.tobytes())
        fd = (tr[2]-tr[3])/(2*EPS)
        rows[name] = dict(primal_F32=float(abs(head-ref32[1][name][0]).max()),
                          primal_F64=float(abs(head-tr[0]).max()), jvp_F64=float(abs(der-tr[1]).max()),
                          jvp_finite_difference=float(abs(der-fd).max()),
                          reference_finite_difference=float(abs(tr[1]-fd).max()),
                          peak_real_jvp=float(abs(tr[1]).max()))
    check(model.used == set(model.tensors) and model.modified == {'blocks.0.drive.weight'},
          'matrix coverage')
    weights = model.manifest['counts']['parameter_scalars']
    check(affine.once==2*weights and affine.macs+affine.rows==n*2*weights,
          'incomplete matrix replay')
    max_head = max(v for row in rows.values() for k,v in row.items() if k!='peak_real_jvp')
    passed = bool(max(max_head,state_peak.max(),hid_peak.max())<1.e-4)
    return dict(steps=n, layers=L, width=d, tensors=len(model.used), scalars=weights,
                parent=model.identity, edited_drive=model.m['edited'][0]['post'],
                state_pairs=n*L*d, q29_calls=jet.calls-first_call, q27_rms_rows=n*L,
                q27_residual_rows=2*n*L, q24_dot_rows=affine.rows, q24_products=affine.macs,
                rms_min=float(rms_min), maximum_state_error=state_peak.tolist(),
                maximum_hidden_error=hid_peak.tolist(), preactivation_abs_max=pre_peak.tolist(),
                heads=rows, input_sha256=sha256(x.tobytes()+dx.tobytes()).hexdigest(),
                numerical_output_sha256=register.hexdigest(),passed=passed,wall_ns=perf_counter_ns()-start)


def main():
    p = argparse.ArgumentParser()
    for name in ('second_frontend','models','installed','pins'):
        p.add_argument(name, type=Path)
    p.add_argument('sizes',nargs='+',choices=tuple(LENGTH))
    args = p.parse_args()
    pins = {r['size']:r for r in map(json.loads,args.pins.read_text().splitlines())}
    with tempfile.TemporaryDirectory() as folder:
        jet = Clock(folder,args.second_frontend,True)
        rms,fields,affine = RMS(folder,args.second_frontend),Fields(folder),NativeAffine(folder)
        for key in args.sizes:
            pin = pins[key]
            with Local(args.models/key,args.installed/key,pin['manifest']) as model:
                check(model.identity==pin['parent'],'model pin')
                row = full(model,LENGTH[key],jet,rms,fields,affine)
            row.update(size=key,install=pin['manifest'],max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       builds=dict(jet=jet.build,rms=rms.report,residual=fields.reports['q27_layers'],
                                   linear=affine.report),script_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
            print(json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
            check(row['passed'],'stack tolerance')


if __name__ == '__main__':
    main()

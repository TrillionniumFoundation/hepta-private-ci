"""Independent vectorized replay of two explicit, frozen HCSNQ001 exports.

Only fixed-format numeric arrays are read. No upstream program or pickle is loaded.
"""
import os
for variable in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[variable] = '1'
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np


def deposit(boundary):
    # Cubic cardinal B-spline stencil centered on the reset point in the new frame.
    coord = (.2-boundary)/.05-.5
    idx = np.floor(coord).astype(np.int64)
    t = coord-idx
    w = np.stack([(1-t)**3, 4-6*t*t+3*t**3, 4-6*(1-t)**2+3*(1-t)**3, t**3], -1)
    w /= w.sum(-1, keepdims=True)
    at = idx[..., None]+np.arange(-1,3)
    assert np.min(at) >= 0 and np.max(at) < 40
    return at, w


def features(x, w, reflect=False):
    sigmoid = lambda t:.5+.5*np.tanh(.5*t)
    dt, rate, tau = .0125, .5, .1
    k = (math.sqrt(.25+.0625)-.5)/.0625
    pos = (math.sqrt(.25+.0625)+.5)/.0625
    decay = math.exp(-2*(pos+k))
    share = math.exp(-2*pos)*(-math.expm1(-2*k))/(1-decay) if reflect else 0.
    hit_weight = k*decay/(pos+k*decay) if reflect else 0.
    slope = (1-share)*k-share*pos
    def psi(distance):
        deviation = (1-hit_weight)*np.expm1(-k*distance)+hit_weight*np.expm1(pos*distance)
        return 1-deviation**2
    def call(distance):
        up = np.expm1(pos*distance)/pos
        down = np.expm1(-k*distance)/(-k)
        return (distance-((1-share)*down+share*up))/rate
    grid = .05*(.5+np.arange(40))
    scale = call(2.)
    price_grid, risk_grid = call(grid)/scale,psi(grid)
    delay = np.exp(-rate*dt*(.5+np.arange(8)))
    survival = math.exp(-rate*tau)
    b = np.tile(-.45+.4*sigmoid(w[68:76]),(len(x),1))
    prob = np.zeros((*b.shape,40))
    cols, weights = deposit(b)
    np.put_along_axis(prob,cols,weights,axis=2)
    age = np.zeros((*b.shape,8))
    lost = np.zeros_like(b)
    acc = np.zeros((len(x),4))
    gains = np.logaddexp(0,w[28:44].reshape(8,2))
    direct = x @ w[:20].reshape(4,5).T
    mass = 0.
    for step in range(80):
        # All eight cells see only the prior state during this interval.
        gap = .2-b
        p = psi(gap)
        hit_value = 2*(b+.0625*slope)
        value = hit_value+call(gap)
        discounted = age @ delay
        active_cost = prob @ price_grid + (discounted*value-age.sum(2)*hit_value)/scale
        risk = ((1-survival)/(1-survival*p))*(prob @ risk_grid + p*discounted)
        position = 5*(b+.45)-1
        drive = w[20:28]+gains[:,1]*risk-gains[:,0]*active_cost+w[44:52]*position
        drive[:,:4] += direct[:,step//10]
        drive[:,4:] += position[:,:4] @ w[52:68].reshape(4,4).T
        velocity = 1.5*(-.45+.4*sigmoid(drive)-b)
        b = b+dt*velocity
        assert -.45 <= b.min() <= b.max() <= -.05
        acc += 5*(b[:,4:]+.45)-1
        # Vectorized flux form with different losses at the two endpoints.
        right = dt*(12.5+10*(-.5-velocity))
        left = dt*(12.5-10*(-.5-velocity))
        kill = dt*25
        nxt = (1-kill)*prob
        nxt[:,:,0] -= right*prob[:,:,0]
        nxt[:,:,-1] -= left*prob[:,:,-1]
        nxt[:,:,1:] += right[:,:,None]*prob[:,:,:-1]
        nxt[:,:,:-1] += left[:,:,None]*prob[:,:,1:]
        if reflect:
            nxt[:,:,-1] += kill*prob[:,:,-1]
        else:
            lost += kill*prob[:,:,-1]
        cols, weights = deposit(b)
        stencil = np.take_along_axis(nxt,cols,axis=2)+age[:,:,:1]*weights
        np.put_along_axis(nxt,cols,stencil,axis=2)
        age = np.concatenate((age[:,:,1:],kill*prob[:,:,:1]),axis=2)
        prob = nxt
        assert prob.min() >= 0 and age.min() >= 0
        mass = max(mass,float(abs(prob.sum(2)+age.sum(2)+lost-1).max()))
    return np.c_[acc/80,5*(b[:,4:]+.45)-1],mass


def logits(f, w):
    return f @ w[76:156].reshape(8,10)+w[156:]


def rebuild(read):
    root = 'codex-rs/hepta-neuron/fixtures/hcsn_qvi/'
    binary = read(root+'development_inputs.bin')
    assert len(binary)==240715 and binary.startswith(b'HCSNI01\0')
    inputs = np.frombuffer(binary,dtype='<f4',offset=20,count=1495*40).reshape(1495,8,5).astype(float)
    labels = np.frombuffer(binary,dtype='u1',offset=len(binary)-1495)
    results = {}
    for name,limit,rms_limit in [('trained_raw',3e-5,4e-6),('trained_anchored_folded',2e-4,3e-5)]:
        raw = read(root+name+'.hcsnq')
        assert len(raw)==1526 and raw.startswith(b'HCSNQ001')
        w = np.frombuffer(raw[-1328:],dtype='<f8')
        saved = np.frombuffer(read(root+name+'.torch_logits.bin'),dtype='<f4',offset=16).reshape(1495,10)
        f, mass = features(inputs,w)
        pred = logits(f,w)
        error = pred-saved.astype(float)
        maximum = float(abs(error).max())
        rms = float(np.sqrt((error*error).mean()))
        same = int((pred.argmax(1)==saved.argmax(1)).sum())
        results[name] = dict(correct=int((pred.argmax(1)==labels).sum()), torch_argmax_agree=same,
                             max_absolute=round(maximum,12), rms=round(rms,12), max_mass_error=round(mass,16),
                             within_saved_limits=maximum <= limit and rms <= rms_limit and same == 1495)
        assert mass < 1e-12 and results[name]['within_saved_limits']
        if name == 'trained_raw':
            init = read('tools/hcsn/reflected_network_20261221/fixtures/initializer.f64le')
            assert init == raw[-1328:]
            reflected, check = features(inputs,w,reflect=True)
            assert check < 1e-12
            same_body = logits(reflected,w)
            base_ce = np.logaddexp.reduce(same_body,axis=1)-same_body[np.arange(1495),labels]
            results['same_raw_parameters_reflected'] = dict(correct=int((same_body.argmax(1)==labels).sum()),
                law_disagreements=int((pred.argmax(1)!=same_body.argmax(1)).sum()),
                max_logit_delta=round(float(abs(pred-same_body).max()),12),
                mean_ce=round(float(base_ce.mean()),12),max_mass_error=round(check,16))
            for method,variant in [('ce','endpoint'),('rls','stream')]:
                folder = 'tools/hcsn/frozen_readout_'+method+'_20261222/'
                frozen = read(folder+'CANDIDATE.f64le')
                assert frozen[:608] == init[:608]
                u = np.frombuffer(frozen,dtype='<f8')
                count = int((w != u).sum())
                assert count == 90
                expected = json.loads(read(folder+'RESULTS.json'))['methods'][variant]['development']
                changed_law = logits(f,u)
                out = logits(reflected,u)
                correct = int((out.argmax(1)==labels).sum())
                loss = np.logaddexp.reduce(out,axis=1)-out[np.arange(1495),labels]
                deviation = abs(float(loss.mean())-expected['mean_ce'])
                assert correct == expected['correct'] and deviation < 1e-10
                results['readout_'+method] = dict(changed_scalars=count, retained_prefix_bytes=608,
                    correct=correct, saved_correct=expected['correct'], mean_ce=round(float(loss.mean()),12),
                    ce_delta=round(deviation,12), absorbing_correct=int((changed_law.argmax(1)==labels).sum()),
                    law_disagreements=int((changed_law.argmax(1)!=out.argmax(1)).sum()))
    return results


def main():
    from inventory import selected, HERE
    if not __debug__:
        raise RuntimeError('requires assertions')
    args = argparse.ArgumentParser()
    args.add_argument('checkout',type=Path)
    parsed = args.parse_args()
    root = parsed.checkout.resolve()
    fixed = selected()
    def read(path):
        oid,n = fixed[path]
        source = root/path
        assert source.resolve()==source and source.stat().st_size==n and n<2**20
        buf = source.read_bytes()
        assert hashlib.sha1(b'blob '+str(n).encode()+b'\0'+buf).hexdigest()==oid
        return buf
    observed = rebuild(read)
    reference = json.loads((HERE/'qvi.json').read_bytes())
    assert observed.keys()==reference.keys()
    for name,row in observed.items():
        assert row.keys()==reference[name].keys()
        for key,value in row.items():
            want = reference[name][key]
            if type(value) == float:
                assert math.isclose(value,want,abs_tol=5e-10,rel_tol=1e-10), (name,key)
            else:
                assert value==want, (name,key)
    print(json.dumps(observed,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()

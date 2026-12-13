"""Independent numerical audit of the pinned classifier snapshot; no training."""
import hashlib
import importlib.util
import json
from pathlib import Path
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / 'classifier_review_snapshot'
spec = importlib.util.spec_from_file_location('reviewed_classifier', SNAPSHOT / 'classifier.py')
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


def dense_fields(net, control):
    """Build the entire row law independently; use generic dense inverse."""
    if net.pricing == 'frozen':
        control = 0.
    h = float(net.geo['dx'])
    diffusion = .004
    drift = .48 - (.004/1.3)*control - net.geo['force']
    pe = drift*h/diffusion
    def bernoulli(z):
        out = np.ones_like(z)
        nz = z != 0
        out[nz] = z[nz]/np.expm1(z[nz])
        return out
    up = diffusion/h**2*bernoulli(-pe)
    down = diffusion/h**2*bernoulli(pe)
    up[-1] = 0.
    q = np.diag(-up-down)
    q += np.diag(up[:-1], 1) + np.diag(down[1:], -1)
    killed = np.linalg.inv(np.eye(26)-net.dt*q)
    event_probability = killed[:, 0]*net.dt*down[0]
    transition = np.zeros((26+net.age, 26+net.age))
    transition[:26,:26] = killed
    transition[:26,-1] = event_probability
    transition[26,:26] = net.geo['reset']
    for j in range(27, 26+net.age):
        transition[j,j-1] = 1.
    call_reward = np.r_[net.dt*net.geo['reward'][:,0], np.zeros(net.age)]
    event_reward = np.r_[net.z*event_probability, np.zeros(net.age)]
    solution = np.linalg.solve(np.eye(len(transition))-net.z*transition,
                               np.stack([call_reward,event_reward], axis=-1))
    return solution, float(np.max(abs(transition.sum(-1)-1)))


start = time.perf_counter()
rng = np.random.default_rng(2026120801)
x = rng.normal(0,.5,(3,8,5))
y = np.eye(10)[[1,4,7]]
rows = []
for pricing in ['live','frozen']:
    for arm in ['moving_boundary','current_control']:
        net = model.Network(arm=arm, pricing=pricing)
        p = model.initialize(139)
        # Nontrivial normalization exercises the CE head chain rule.
        p['center'] = np.linspace(.1,.8,8)
        p['scale'] = np.linspace(.5,2.,8)
        output = net.forward(p,x,y,gradient=True)
        errors = []
        for key in model.TRAINABLE:
            direction = rng.normal(size=p[key].shape)
            direction /= np.linalg.norm(direction)
            step = 2e-4 if key in ('input','initial_boundary','level') else 2e-5
            plus,minus = {k:v.copy() for k,v in p.items()}, {k:v.copy() for k,v in p.items()}
            plus[key] += step*direction
            minus[key] -= step*direction
            fd = (net.forward(plus,x,y)['loss']-net.forward(minus,x,y)['loss'])/(2*step)
            adj = float(np.sum(output['gradient'][key]*direction))
            errors.append({'parameter':key,'fd':float(fd),'adjoint':adj,
                           'absolute_error':float(abs(fd-adj)),
                           'scaled_error':float(abs(fd-adj)/(1+abs(fd)+abs(adj)))})
        dx = rng.normal(size=x.shape);dx /= np.linalg.norm(dx)
        h = 2e-4
        fd = (net.forward(p,x+h*dx,y)['loss']-net.forward(p,x-h*dx,y)['loss'])/(2*h)
        adj = float(np.sum(output['input_gradient']*dx))
        errors.append({'parameter':'input_data','fd':float(fd),'adjoint':adj,
                       'absolute_error':float(abs(fd-adj)),
                       'scaled_error':float(abs(fd-adj)/(1+abs(fd)+abs(adj)))})
        oracle = []
        for control in [-15.,0.,15.]:
            analytic,_ = net.value_fields(np.array(control),derivative=False)
            dense,mass = dense_fields(net,control)
            oracle.append({'control':control,'max_abs_value_error':float(abs(dense-analytic).max()),
                           'dense_transition_row_error':mass})
        # Cutting all interlayer edges makes upper output independent of input.
        cut = {k:v.copy() for k,v in p.items()}
        cut['level'][model.CELLS:] = 0.
        a = net.forward(cut,x,y,gradient=True)
        b = net.forward(cut,7*x+1,y)
        rows.append({'pricing':pricing,'arm':arm,'loss':output['loss'],
                     'parameter_count':sum(p[k].size for k in model.TRAINABLE),
                     'mass_error':output['mass_error'],
                     'max_gradient_error':max(t['scaled_error'] for t in errors),
                     'gradient_directions':errors,'dense_value_oracle':oracle,
                     'cut_input_effect':float(abs(a['prediction']-b['prediction']).max()),
                     'cut_input_gradient':float(abs(a['input_gradient']).max()),
                     'initial_control_gradient_norm':float(np.linalg.norm(output['gradient']['initial_control']))})

# Review findings: malformed soft-label rows pass the interface but invalidate dCE/dlogits.
net = model.Network()
p = model.initialize(139)
bad_target = 2*y
bad = net.forward(p,x,bad_target,gradient=True)
direction = np.zeros_like(p['offset']);direction[1] = 1.
h=1e-5
plus,minus={k:v.copy() for k,v in p.items()},{k:v.copy() for k,v in p.items()}
plus['offset'] += h*direction;minus['offset'] -= h*direction
bad_fd=(net.forward(plus,x,bad_target)['loss']-net.forward(minus,x,bad_target)['loss'])/(2*h)
report={'source_sha256':hashlib.sha256((SNAPSHOT/'classifier.py').read_bytes()).hexdigest(),
        'scope':'Independent finite-difference and dense-law source qualification; no data training',
        'arms':rows,'invalid_target_counterexample':{'accepted':True,'target_row_sum':2.,
        'finite_difference':float(bad_fd),'returned_adjoint':float(bad['gradient']['offset'][1]),
        'absolute_error':float(abs(bad_fd-bad['gradient']['offset'][1]))},
        'elapsed_seconds':time.perf_counter()-start}
(ROOT/'CLASSIFIER_REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['source_sha256','invalid_target_counterexample','elapsed_seconds']},indent=2))
print(json.dumps([{k:v for k,v in row.items() if k not in ['gradient_directions','dense_value_oracle']} for row in rows],indent=2))

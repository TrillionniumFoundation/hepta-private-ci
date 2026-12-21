"""Scalar pixel sums and explicit terminal histories; no original scorer."""
import math
import numpy as np
from audit_common import COSTS, FEE, METRICS, require


def pixel_error(image, clean):
    weights = [1.0+3.0*float(v) for v in clean]
    numerator = math.fsum(weights[k]*(float(image[k])-float(clean[k]))**2 for k in range(64))
    return numerator/math.fsum(weights)


def leaves():
    for route in range(5):
        for i in range(10):
            for j in (range(10) if route in (1, 2, 4) else (i,)):
                yield route, i, j


HISTORIES = tuple(leaves())


def layout(value, shape, dtype, unit=False):
    require(value.shape == shape and value.dtype == dtype and np.isfinite(value).all(), 'Saved tensor layout')
    if unit:
        require(((value >= 0) & (value <= 1)).all(), 'Saved tensor range')


def law(packed, target, labels, ids, checks, tag):
    n = len(ids)
    required = {'id','image0','image_i','image_ti','p0','pt','pit','a0','at','ai','route_macs','mass_stochastic','mass_greedy'}
    require(set(packed) == required and packed['id'].dtype == np.int64 and np.array_equal(packed['id'], ids), 'Law identity/inventory')
    shapes = {'image0':(n,64), 'image_i':(n,10,64), 'image_ti':(n,10,64),
              'p0':(n,10), 'pt':(n,10,10), 'pit':(n,10,10), 'a0':(n,10,3),
              'at':(n,10,10,3), 'ai':(n,10,3), 'mass_stochastic':(n,320), 'mass_greedy':(n,320)}
    for name, shape in shapes.items():
        layout(packed[name], shape, np.float64, True)
    expected_costs = np.asarray([COSTS[r] for r,_,_ in HISTORIES], dtype=np.int64)
    require(packed['route_macs'].dtype == np.int64 and np.array_equal(packed['route_macs'], expected_costs), 'Leaf MAC layout')
    for name in ('p0','pt','pit','a0','at','ai'):
        flat = packed[name].reshape(-1, packed[name].shape[-1])
        checks.numeric(tag+'/'+name+'/normalized', [math.fsum(map(float,row)) for row in flat], np.ones(len(flat)), 'probability')
    require((packed['at'][...,1] == 0).all() and (packed['ai'][...,2] == 0).all(), 'Illegal actor mass')
    rewards = []
    for row in range(n):
        e0 = pixel_error(packed['image0'][row], target[row])
        ei = [pixel_error(image, target[row]) for image in packed['image_i'][row]]
        eti = [pixel_error(image, target[row]) for image in packed['image_ti'][row]]
        rewards.append([(float(j == int(labels[row])), e0 if route in (0,1) else
                         eti[j] if route == 2 else ei[i]) for route,i,j in HISTORIES])
    output = {}
    for mode in ('stochastic','greedy'):
        rebuilt, values = [], {key:[] for key in (*METRICS,'route_probability')}
        for row in range(n):
            root, pt, pit = (packed[k][row] for k in ('p0','pt','pit'))
            policies = {name:packed[name][row] for name in ('a0','at','ai')}
            if mode == 'greedy':
                policies = {name:np.eye(3, dtype=np.float64)[p.argmax(-1)] for name,p in policies.items()}
            mass = []
            for route,i,j in HISTORIES:
                p = float(root[i])
                if route == 0:
                    p *= float(policies['a0'][i,0])
                elif route in (1,2):
                    p *= float(policies['a0'][i,1])
                    p *= float(pt[i,j])
                    p *= float(policies['at'][i,j,0 if route == 1 else 2])
                else:
                    p *= float(policies['a0'][i,2])
                    p *= float(policies['ai'][i,0 if route == 3 else 1])
                    if route == 4:
                        p *= float(pit[i,j])
                mass.append(p)
            rebuilt.append(mass)
            correct, errors = zip(*rewards[row], strict=True)
            quality = math.fsum(p*c*(1.0-e) for p,c,e in zip(mass,correct,errors,strict=True))
            cost = math.fsum(p*int(c) for p,c in zip(mass,expected_costs,strict=True))
            values['quality'].append(quality); values['macs'].append(cost)
            values['utility'].append(quality-FEE*cost)
            values['text_accuracy'].append(math.fsum(p*c for p,c in zip(mass,correct,strict=True)))
            values['foreground_mse'].append(math.fsum(p*e for p,e in zip(mass,errors,strict=True)))
            values['route_probability'].append([math.fsum(mass[k] for k,h in enumerate(HISTORIES) if h[0] == r) for r in range(5)])
        rebuilt = np.asarray(rebuilt, dtype=np.float64)
        checks.numeric(tag+'/'+mode+'/mass', rebuilt, packed['mass_'+mode], 'probability')
        checks.numeric(tag+'/'+mode+'/mass_one', [math.fsum(row) for row in rebuilt], np.ones(n), 'probability')
        output[mode] = {key:np.asarray(value,dtype=np.float64) for key,value in values.items()}
    return output


def actual(samples, target, labels, ids):
    n = len(ids)
    require(set(samples) == {'id','token','image','macs','route'}, 'Actual sample fields')
    for key in ('id','token','macs','route'):
        layout(samples[key], (n,), np.int64)
    layout(samples['image'], (n,64), np.float64, True)
    require(np.array_equal(samples['id'], ids) and np.isin(samples['token'], range(10)).all()
            and np.isin(samples['route'], range(5)).all(), 'Actual sample identifiers/categories')
    expected = np.asarray([COSTS[int(r)] for r in samples['route']],dtype=np.int64)
    require(np.array_equal(samples['macs'], expected), 'Actual sample MACs')
    values = {key:[] for key in (*METRICS,'route_probability')}
    for row in range(n):
        error = pixel_error(samples['image'][row], target[row])
        accuracy = float(int(samples['token'][row]) == int(labels[row]))
        quality, cost = accuracy*(1.0-error), float(samples['macs'][row])
        for key,value in dict(quality=quality, utility=quality-FEE*cost, macs=cost,
                text_accuracy=accuracy, foreground_mse=error,
                route_probability=[float(r == int(samples['route'][row])) for r in range(5)]).items():
            values[key].append(value)
    return {key:np.asarray(value,dtype=np.float64) for key,value in values.items()}

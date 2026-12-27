"""Rank-one FWSP PFG, independent KKT and accelerated constrained-gradient checks."""
import argparse
from collections import Counter
from hashlib import sha256

import experiment as ex
from experiment import np, check, e, ev, HERE, exact
from operators import admit, readout, align, shift_score

TRAIN, TEST, COUNT = 2012168500, 2012168590, 512
TAGS = ('healthy','bias','small','aligned','scale','sign')
ARMS = ('raw','free','orth','pfg','wide','agd','S2','zero_loss','ungated','o4_soft','o4_grad')
SEAL, OUT = HERE/'fisher_seal.json', HERE/'fisher_results.json'


def subspace(p, k):
    _, _, vh = np.linalg.svd(p, full_matrices=False)
    check(vh.shape[0] == p.shape[1] and 0 <= k <= vh.shape[0], 'retention')
    return vh[:k].T, vh[k:].T


def solve_pfg(a, s, q, v, gradient=False):
    """Section 3.2, then rescale to unit response and audit with reduced coordinates."""
    signal = v.T @ s
    if np.linalg.norm(signal) < 1.e-8:
        return None, {}
    inv = np.linalg.solve(a, np.column_stack((s, q)))
    b, c = inv[:, 0], inv[:, 1:]
    hard = b - c @ np.linalg.solve(q.T @ c, q.T @ b) if q.size else b
    closed = hard / (s @ hard)
    reduced = v.T @ a @ v
    r = np.linalg.solve(reduced, signal)
    check(s @ hard > 0 and r @ signal > 0, 'positive metric')
    info = dict(kkt_vs_reduced=float(np.max(abs(closed - v @ (r / (r @ signal))))),
                steps=0, response=float(s @ (hard/np.linalg.norm(hard))))
    d = closed
    if gradient:
        # Minimize u'Au/2 with q'u=0 and s'u=1. Every iterate is feasible.
        start = signal / (signal @ signal)
        perp = np.eye(len(signal)) - np.outer(start,signal)
        spec = np.sqrt(np.linalg.eigvalsh(reduced))
        beta = (spec[-1]-spec[0])/(spec[-1]+spec[0])
        u = z = start
        for _ in range(4096):
            new = start + perp @ (z - reduced @ z / spec[-1]**2 - start)
            z, u = new + beta*(new-u), new
        d = v @ u
        info.update(vs_direct=float(np.max(abs(d-closed))), steps=4096)
    info.update(response_error=float(abs(d @ s - 1)), metric=float(d @ a @ d),
                protected_leak=float(np.linalg.norm(d @ q)))
    return d, info


def diagnostic(x, z):
    delta = z.mean(0) - x.mean(0)
    a = (np.cov(x, rowvar=False, ddof=1)+np.cov(z, rowvar=False, ddof=1))*.5
    fisher = float(delta @ delta / (2*np.trace(a)+1e-8))
    return delta, a, fisher


def propose(name, w, x, z, p):
    delta, a, fisher = diagnostic(x, z)
    reference = x.mean(0), x.std(0)
    shift = shift_score(z, reference)
    info = dict(fisher=fisher, shift=shift, op='none')
    if name == 'raw':
        return w, info
    if name == 'S2' and fisher <= .05:
        if shift > .08:
            info['op'] = 'O3'
            return align(w,z,reference), info
        return w, info
    if name in ('o4_grad','o4_soft'):
        method = 'nagsoft' if name == 'o4_grad' else 'soft'
        updated, extra = readout(w,z,ex.raw(w,x),p,None,method)
        info.update(op='O4', **extra)
        return updated, info
    k = 0 if name=='free' else 16 if name=='wide' else 8
    q, v = subspace(p,k)
    eps = max(1e-5, .05*np.trace(a)/len(a))
    metric = np.eye(len(a)) if name == 'orth' else a + eps*np.eye(len(a))
    det, diag = solve_pfg(metric,delta,q,v,name=='agd')
    if det is None:
        info['op'] = 'abstain'
        return w, info
    update = -np.outer(w['w2'] @ delta,det)
    out = {**w, 'w2':w['w2']+update}
    drift = ex.raw(out,z) - ex.raw(out,x)
    info.update(op='O2', **diag, k=k,
                span_leak=float(np.linalg.norm(update @ q)),
                norm=float(np.linalg.norm(update)),
                shift_rms=float(np.mean(drift**2)**.5),
                mean_error=float(np.linalg.norm(drift.mean(0))),
                retention_rms=float(np.mean((p @ update.T)**2)**.5))
    return out, info


def fit():
    samples = [ex.data(TRAIN+i) for i in range(4)]
    sets = [set(v.tobytes() for v in rows[0]) for rows in samples]
    check(not any(a & b for i,a in enumerate(sets) for b in sets[:i]), 'shared features')
    w = e.NET
    x,p,val,ret = [ex.hidden(w,s[0]) for s in samples]
    mask, mask_ret = samples[2][1], samples[3][1]
    a, b = ex.choices(ex.raw(w,val),mask), ex.choices(ex.raw(w,ret),mask_ret)
    perturb = ex.faults()
    off = perturb['bias'][2]
    q, _ = subspace(p,1)
    perturb['aligned'] = w, np.ones(48), np.linalg.norm(off)*q[:,0]
    perturb['small'] = w, np.ones(48), off/5
    logs, models = {}, {}
    for tag in TAGS:
        _, g, c = perturb[tag]
        z = x*g+c
        def validate(net):
            return (a == ex.choices(ex.raw(net,val*g+c),mask),
                    b == ex.choices(ex.raw(net,ret),mask_ret))
        original = validate(w)
        for name in ARMS:
            proposal, info = propose(name,w,x,z,p)
            after = validate(proposal)
            ok, gate = admit(original, after, .005, name=='zero_loss', original)
            take = info['op'] not in ('none','abstain') and (name=='ungated' or ok)
            net = proposal if take else w
            body = ex.bytes_of(net)
            reload = {k:np.array(v) for k,v in e.json.loads(body).items()}
            check(ex.bytes_of(reload)==body and (take or body==ex.bytes_of(w)), 'reload')
            info.update(gate=gate, accepted=take, proposal=e.sha(ex.bytes_of(proposal)),
                        final=e.sha(body), health=float(original[0].mean()))
            logs[tag+'/'+name] = info
            models[tag,name,'fault'] = ex.application(reload,g,c)
            models[tag,name,'no_shift'] = reload
    old = e.json.loads(ex.SEAL.read_bytes())
    for src, digest in old['sources'].items():
        check(e.sha((ex.ROOT/src).read_bytes()) == digest, 'original source')
    files = ['seal.json','results.json','fisher.py','PROTECTED.md']
    doc = dict(train=TRAIN, test=TEST, n=COUNT, rows=logs,
               data=[e.sha(x.tobytes()+m.tobytes()) for x,m in samples],
               sources={v:e.sha((HERE/v).read_bytes()) for v in files})
    return models, e.pack(doc)+b'\n'


def score(models):
    bank, lookup = ex.actors(models)
    clean = lookup['healthy','raw','fault']
    totals = {k:[exact.Bucket(),exact.Bucket()] for k in bank}
    laws = ev.load_scoring()
    graph, n = sha256(), 0
    diff, clean_diff, compare, lost = (Counter() for _ in range(4))
    for p in e.worlds.sample(TEST, COUNT, 'fwsp-pfg'):
        t = ev.Plans(p,{})
        plans = ex.plans_for(t, bank)
        graph.update(e.pack([plans[k] for k in sorted(plans)]))
        unique = list(dict.fromkeys(plans.values()))
        n += len(unique)
        for li, law in enumerate(laws):
            oracle = e.CTX.Oracle(p,law,e.MODEL['confusion'])
            values = {plan:exact.Bucket().put(*ev.payoff(t,oracle,plan)) for plan in unique}
            for key, plan in plans.items():
                totals[key][li].append(values[plan])
        for arm,key in lookup.items():
            tag, name, mode = arm
            base = lookup[tag,'raw',mode]
            diff[arm] += int(plans[key] != plans[base])
            clean_diff[arm] += int(plans[key] != plans[clean])
            lost[arm] += int(plans[key] != plans[clean] == plans[base])
            if name in ('agd','o4_grad'):
                direct = 'pfg' if name=='agd' else 'o4_soft'
                compare[arm] += int(plans[key] != plans[lookup[tag,direct,mode]])
    keys = list(bank)
    tab = exact.Table([[b.law() for b in totals[k]] for k in keys])
    curves = {k:tab.pure(i) for i,k in enumerate(keys)}
    rows = {}
    for arm,key in lookup.items():
        tag, name, mode = arm
        base = curves[lookup[tag,'raw',mode]]
        c = curves[key]
        if not diff[arm]:
            check((c.lines,c.starts)==(base.lines,base.starts),'same plans')
            base=c
        gap = exact.gap_box(c,base,tab.error)
        row = dict(J=[float(c(p)) for p in (0,1)], gain=[float(c(p)-base(p)) for p in (0,1)],
                   worst=gap['box'], p=gap['p'], raw_changed=diff[arm], clean_diff=clean_diff[arm],
                   newly_broken=lost[arm])
        if arm in compare:
            row['vs_direct'] = compare[arm]
        rows['/'.join(arm)] = row
    return dict(seal=e.sha(SEAL.read_bytes()), graph=graph.hexdigest(), scale=exact.S,
                n=COUNT, plans=len(lookup)*COUNT, unique=n, loaded=len(keys),
                max_error=str(tab.error), laws=ev.LAWS, rows=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('seal','score','verify'))
    command = parser.parse_args().command
    models, doc = fit()
    ex.save(SEAL, doc, command == 'seal')
    if command != 'seal':
        ex.save(OUT, e.pack(score(models))+b'\n', command == 'score')

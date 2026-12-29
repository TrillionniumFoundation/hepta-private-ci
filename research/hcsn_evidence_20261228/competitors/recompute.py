"""Reconstruct two archival comparisons from six pinned public data files.

No upstream modules or model programs are imported. Only aggregate statistics
are returned. Accuracy comparisons use the archived clusters, never pretend
that repeated observations are independent speakers or actors.
"""
import argparse
import base64
import csv
import io
import itertools
import json
import math
import statistics
import zlib
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FILES = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def checked(root, name):
    spec, = (s for s in FILES if Path(s['path']).name == name)
    raw = (root / name).read_bytes()
    require(len(raw) == spec['bytes'] and sha256(raw).hexdigest() == spec['sha256'],
            f'input identity: {name}')
    return raw.decode('utf-8')


def unpack(stats):
    require(stats['shape'] == [3, 3, 90, 9] and stats['dtype'] == '<f8',
            'speaker block shape or dtype')
    compressed = base64.b64decode(stats['data'], validate=True)
    buf = zlib.decompress(compressed)
    require(sha256(buf).hexdigest() == stats['sha256'], 'speaker block digest')
    raw = np.frombuffer(buf, dtype='<f8').reshape(3, 3, 90, 9)
    n, early, hit, baseline, first, old_first, changes, early_changes, gate = raw.transpose(3,0,1,2)
    require(np.isfinite(raw).all() and (raw >= 0).all(), 'speaker fields')
    require((np.floor(raw[...,:8]) == raw[...,:8]).all(), 'nonintegral count')
    require((n > 0).all() and (gate <= n + 1e-8).all() and (early <= n).all(),
            'speaker counts')
    for count, maximum in ((hit,n), (baseline,n), (first,early), (old_first,early),
                           (changes,n), (early_changes,changes), (early_changes,early),
                           (abs(hit-baseline),changes), (abs(first-old_first),early_changes)):
        require((count <= maximum).all(), 'invalid retention count')
    for v in (n, baseline):
        require((v == v[0,:,0][None,:,None]).all(), 'inconsistent baseline across arms')
    return raw[...,:8].astype(np.int64)


def speech(root):
    obj = json.loads(checked(root, 'stream_refine.json'))
    require(obj['fields'] == ['n','early','hits','frozen','early_hits','early_frozen',
                              'changed','early_changed','sum_gate'], 'speaker schema')
    require(obj['people'] == [11,4,5] and obj['seeds'] == [0,40009,90199], 'design')
    labels = obj['labels']
    primary = obj['main']
    require(len(set(labels)) == len(labels) == 90 and labels[primary] == 'ridge_concat_joint_option',
            'wrong candidate list')
    keys = [(r['speaker'], r['seed'], r['shots']) for r in obj['records']]
    require(len(keys) == 27 and set(keys) == set(itertools.product(obj['people'],
            (151,257,353), (1,3,5))), 'speaker-factor grid')
    active = np.zeros((3,3,90,3), np.int64)
    protected = []
    for rec in obj['records']:
        a = unpack(rec['stats'])
        for j,person in enumerate(obj['people']):
            if rec['speaker'] == person:
                if person != 11:
                    pos = (rec['shots']-1)//2
                    active[:,pos] += a[:,j][:,:,[0,2,3]]
            else:
                protected.append((person == 11 or rec['speaker'] == 11, a[:,j]))
    original = np.asarray([k for k,_ in protected])
    require(original.sum() == 36 and len(protected) == 54, 'retention grid')
    vals = np.stack([v for _,v in protected])
    change = vals[...,2] - vals[...,3]
    n = vals[...,0]
    require((n.sum(axis=0) == 51084).all(), 'retention query denominator')
    hits = active[...,1] - active[...,2]
    denom = active[...,0]
    require((denom>0).all(), 'active support')
    passes_gain = (20*hits >= denom).all(axis=(0,1))
    passes_retained = (change>=0).all(axis=(0,1))
    total_drops = (change<0).sum(axis=(0,1))
    observations = []
    for s,seed in enumerate(obj['seeds']):
        delta = change[:,s,primary]
        lost = delta < 0
        d = n[:,s,primary]
        observations.append(dict(
            offset=seed, shots_1_3_5_n_active_frozen=active[s,:,primary].tolist(),
            gain_pp=(100*hits[s,:,primary]/denom[s,:,primary]).tolist(),
            harmed_original=int((lost & original).sum()),
            harmed_additional=int((lost & ~original).sum()),
            worst_protected_change_pp=float(np.min(100*delta/d)),
            total_protected=int(d.sum()), net_extra_correct=int(delta.sum()),
            protected_choice_changes=int(vals[:,s,primary,6].sum()),
            at_switch_first_four=int(vals[:,s,primary,7].sum())))
    joint = passes_gain & passes_retained
    return dict(candidates=len(labels), registrations=len(keys), offsets=len(observations),
                protected_comparisons_per_order=len(protected),
                passing_gain_all=int(passes_gain.sum()),
                passing_retention_all=int(passes_retained.sum()),
                passing_both_all=int(joint.sum()),
                counts_by_gain_retention={
                    f'{g}/{r}':int(((passes_gain==g)&(passes_retained==r)).sum())
                    for g in (False,True) for r in (False,True)},
                min_harmed_among_gain_passing=int(total_drops[passes_gain].min())
                    if passes_gain.any() else None,
                primary=labels[primary], primary_observations=observations)


def exact_sign_flip(delta):
    """Exact two-sided paired mean sign-flip tail, no multiplicity correction."""
    distribution = Counter({0:1})
    for diff in delta:
        nxt = Counter()
        for value,count in distribution.items():
            nxt[value+diff] += count
            nxt[value-diff] += count
        distribution = nxt
    return sum(n for v,n in distribution.items() if abs(v)>=abs(sum(delta))) / 2**len(delta)


def compare(a,b):
    vector = [x-y for x,y in zip(a,b,strict=True)]
    return dict(total_a=sum(a), total_b=sum(b), net=sum(vector),
                better=sum(v>0 for v in vector), tied=vector.count(0),
                worse=sum(v<0 for v in vector), worst_cluster=min(vector),
                raw_sign_flip_two_sided=exact_sign_flip(vector))


def actors(table, count):
    grouped = defaultdict(dict)
    for row in table:
        key = row['model']
        i = int(row['actor'])
        v = float(row['accuracy'])*20
        require(row['split']=='all' and i not in grouped[key] and 0 <= v <= 20
                and abs(round(v)-v)<1e-10, 'actor row')
        grouped[key][i] = int(round(v))
    require(len(grouped)==count and all(set(g)==set(range(27)) for g in grouped.values()),
            'actor grid')
    return {k:[v[i] for i in range(27)] for k,v in grouped.items()}


def audiovisual(root):
    def read(file):
        return list(csv.DictReader(io.StringIO(checked(root,file))))
    raw = actors(read('actors.csv'),36)
    short = actors(read('schedule_actors.csv'),14)
    perf = read('distortion.csv')
    distortion = {r['model']:r for r in perf}
    require(len(perf)==len(distortion)==36 and set(distortion)==set(raw), 'distortion grid')
    for key,values in raw.items():
        require(sum(values)==int(distortion[key]['correct']) and
                abs(float(distortion[key]['packet_residual']))<1e-10, 'actor total')
    updates = defaultdict(list)
    for u in read('updates.csv'):
        updates[(u['mode'], int(u['limit']))].append(u)
    require(len(updates)==12, 'update groups')
    full = accepted = shrunk = reversals = training_improved = test_improved = correct_improved = 0
    for (mode,limit),rows in updates.items():
        require(0 < len(rows) <= 6, 'iterations')
        width = {3:48,5:75}[limit]
        before = distortion[f'{width}/start/{mode}']
        after = distortion[f'{width}/write/{mode}']
        loss = float(before['train'])
        for i,r in enumerate(rows,1):
            x,y,z,v,factor = [float(r[k]) for k in
                              ('before','frozen','reencoded','after','accepted')]
            require(i==int(r['iteration']) and abs(x-loss)<1e-10, 'step history')
            require(all(math.isfinite(m) for m in (x,y,z,v,factor)), 'finite check')
            require(factor in (0.,.125,.25,.5,1.), 'backtracking grid')
            require((v < x-1e-11 if factor else v==x and i==len(rows)), 'step acceptance')
            require(factor!=1 or v==z, 'full-step mismatch')
            reversals += int(y<x and z>x)
            accepted += int(factor>0)
            shrunk += int(0<factor<1)
            full += 1
            loss = v
        require(abs(loss-float(after['train']))<1e-10,'loss reconciliation')
        training_improved += int(float(after['train']) < float(before['train']))
        test_improved += int(float(after['test']) < float(before['test']))
        correct_improved += int(int(after['correct']) > int(before['correct']))
    times = defaultdict(list)
    for r in read('timing.csv'):
        prep,fit,packet,total = [float(r[k]) for k in ('prepare','fit','packet_readout','total')]
        require(abs(total-prep-fit-packet)<1.e-8 and min(prep,fit,packet)>0,'cost')
        times[(int(r['bytes']),r['method'])].append((int(r['rep']),fit,total))
    out = {}
    for width in (48,75):
        active = raw[f'{width}/write/hx']
        require(active==short[f'{width}/write'], 'short run alignment')
        t = {}
        for method in ('bp','write'):
            data = sorted(times[(width,method)])
            require([e[0] for e in data]==[1,2,3], 'timing replicates')
            t[method] = [statistics.median(x) for x in list(zip(*data))[1:]]
        out[width] = dict(
            write_vs_initial=compare(active,raw[f'{width}/start/hx']),
            write_vs_bp=compare(active,raw[f'{width}/bp/hx']),
            schedule={k:compare(active,v) for k,v in short.items()
                      if k.startswith(f'{width}/') and not k.endswith('/write')},
            median_fit_and_total_seconds=t,
            holdout_distortion={k:float(distortion[f'{width}/{k}/hx']['test'])
                                for k in ('start','write','bp')})
    return dict(groups=len(updates), full_step_trials=full, accepted=accepted,
                accepted_shorter=shrunk, worse_on_reencoding_after_frozen_gain=reversals,
                groups_better_train=training_improved,groups_better_test=test_improved,
                groups_more_correct=correct_improved, clips=540, actors=27,
                main_actor_rows=len(raw)*27, schedule_actor_rows=len(short)*27, hx=out)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('speech',type=Path)
    p.add_argument('directgate',type=Path)
    args = p.parse_args()
    print(json.dumps(dict(speech=speech(args.speech),audiovisual=audiovisual(args.directgate)),
                     indent=2,sort_keys=True,allow_nan=False))

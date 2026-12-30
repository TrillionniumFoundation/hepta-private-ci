"""Replay only the two previously audited panels. Keys are frozen before panel access."""
import json
import os
import sys
import tempfile
from math import isqrt
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_distill.compress import (D, ENGINE, HERE, ROOT, MODES, Q, compress, need, package,
                                         quant, sha, square)
from knowledge_stem import compare as C

LOCK = '17a93ec55ffdb3a55d7091f4dd1e7c0c9ada1a9e6434a5eeebd896cef47ee133'
REFERENCE = 'a2dafab3d26766c55b708fcd6a069d0fe21f43e36395c191f8aa11e1dd0f8671'
RULES = ('gain', 'cover', 'mean')


def nominate(scores):
    r = np.asarray([C.ranked(x) for x in scores])
    p = r.argmax(1)
    p[(r == r.max(1)[:, None]).sum(1)>1] = -1
    return r, p


def up_sqrt(x):
    r = isqrt(x)
    return r + int(r*r != x)


def coverage(x, w, labels, table, mean, full, refine):
    """Compute upper bounds using only representative dot products on queries.

    The cluster radii and squared norm envelopes depend exclusively on authored keys.
    """
    n, k = len(x), table.shape[1]
    raw = (x @ table.reshape(-1, 384).T).reshape(n,10,k)
    reduced = raw.max(2)
    x2 = (x*x).sum(1)
    scale = np.array([up_sqrt(int(t)) for t in x2], np.int64)
    lo = reduced - (10*scale[:,None] if mean else 0)
    hi = np.full_like(lo, -(1 << 60))
    radii = []
    clusters = []
    for d in range(10):
        rows = w[labels==d]
        centers = table[d]
        distances = square(rows, centers)
        memberships = distances.argmin(1)
        for h, v in enumerate(centers):
            take = memberships==h
            if not take.any():
                continue
            part = rows[take]
            rad = up_sqrt(int(distances[take,h].max()))
            radii.append(rad)
            cap = (part*part).sum(1).max()
            dist2 = x2 + (v*v).sum() - 2*raw[:,d,h]
            dist = np.array([isqrt(int(t)) for t in dist2], np.int64)
            gap = np.maximum(0, dist-rad)
            bound = np.minimum(raw[:,d,h]+scale*rad, (x2+cap-gap*gap)//2)
            hi[:,d] = np.maximum(hi[:,d],bound)
            if refine:
                # Omit all selected vectors, already evaluated in 'reduced'.
                other = part[~(part[:,None,:] == centers[None,:,:]).all(2).any(1)]
                if len(other):
                    clusters.append((d, other, bound))
    need(np.all(lo <= full) and np.all(full <= hi))
    if not mean:
        need(np.all(reduced <= full))
    order = reduced.argsort(axis=1, kind='stable')
    low = np.take_along_axis(lo,order,axis=1)
    high = np.take_along_axis(hi,order,axis=1)
    certified = low[:,-1] > high[:,:-1].max(1)
    rank_cert = np.all(low[:,1:] > high[:,:-1],axis=1)
    report = dict(certified=int(certified.sum()), all_order=int(rank_cert.sum()),
                  max_radius=max(radii), max_error=int(np.abs(reduced-full).max()))
    if refine:
        # Exact maximum and top tie decisions, without testing all original rows.
        exact = reduced.copy()
        queries = 0
        for d, other, bound in clusters:
            i = np.flatnonzero((~certified) & (bound >= exact.max(1)))
            if len(i):
                exact[i,d] = np.maximum(exact[i,d], (x[i] @ other.T).max(1))
                queries += len(i)*len(other)
        need(np.array_equal(nominate(exact)[1],nominate(full)[1]))
        total = n*10*k + queries
        need(total <= n*len(w))
        report.update(top_recheck_dots=total, exhaustive_dots=n*len(w))
    return reduced, certified, rank_cert, report


def assay(x, mode, full, subsets, gold):
    w, labels = full[mode]
    z = x @ w.T
    old = np.stack([z[:,labels==j].max(1) for j in range(10)],1)
    r0, p0 = nominate(old)
    ok = p0 == gold
    scores = {'all':dict(correct=int(ok.sum()), ties=int((p0<0).sum()))}
    predictions = {'all':p0}
    ranks = {'all':r0.tolist()}
    examples = {}
    for rule in RULES:
        for k in range(1,5):
            key = rule + str(k)
            reduced, safe, safe_rank, info = coverage(
                x, w, labels, subsets[mode][k][rule], rule=='mean', old, rule=='gain')
            r, p = nominate(reduced)
            predictions[key] = p
            ranks[key] = r.tolist()
            need(np.array_equal(p[safe],p0[safe]) and np.array_equal(r[safe_rank],r0[safe_rank]))
            gained, lost = (~ok)&(p==gold), ok&(p!=gold)
            scores[key] = [int(v) for v in [
                (p==gold).sum(), (p!=p0).sum(), gained.sum(), lost.sum(), (p<0).sum(),
                np.any(r!=r0,axis=1).sum(), np.abs(r-r0).sum(),
                info['certified'], info['all_order'], info['max_radius'], info['max_error'],
                info.get('top_recheck_dots',-1), info.get('exhaustive_dots',-1)]]
            if rule=='gain' and k in (1,4) and lost.any():
                m = np.sort(old,axis=1)
                margin = m[:,-1]-m[:,-2]
                i = int(np.where(lost,margin,-1).argmax())
                c = int(gold[i])
                other = int(np.where(np.arange(10)==c, -(1 << 60), reduced[i]).argmax())
                examples[key] = [i,c,other,int(old[i,c]-old[i,other]),
                                 int(reduced[i,c]-reduced[i,other]),int(margin[i])]
    return scores, ranks, predictions, examples


def measure(rows, meta, models, bank, ref):
    gold = np.array([row[0] for row in meta])
    need(len(rows)==ref['n'] and C.tag(C.encode(meta))==ref['metadata_digest'])
    data = {'pen':D.pen(np.stack([r.pen for r in rows])/50.-1),
            'optical':D.optical(np.stack([r.optical for r in rows])),
            'voice':D.voice([r.voice for r in rows])}
    results, ranks, pred, examples = {}, {}, {}, {}
    for m in MODES:
        x = D.field(data[m], 'full', 'hia48')
        need(np.array_equal(x,D.field(data[m], 'full', 'f64')))
        results[m], ranks[m], pred[m], examples[m] = assay(quant(x), m, models, bank, gold)
    consensus = {}
    digests = {}
    for key in ranks['pen']:
        vote = np.stack([pred[m][key] for m in MODES])
        yes = (vote[0]>=0)&(vote==vote[0]).all(0)
        right = yes & (vote[0]==gold)
        consensus[key] = [int(right.sum()),int(yes.sum()-right.sum()),int((~yes).sum())]
        digests[key] = C.tag(C.encode({m:ranks[m][key] for m in MODES}))
    need(digests['all']==ref['arms']['full']['rank_digest'])
    return dict(n=len(rows), modes=results, agreed=consensus, ranks_sha256=digests,
                losses=examples)


def run(data, archive):
    os.environ.setdefault('HEPTA_REPO_ROOT', str(ROOT))
    tempfile.tempdir = str(HERE)
    need(sha((HERE/'LOCK.json').read_bytes()) == LOCK)
    for n, raw in package(archive).items():
        if n!='KEYS.i32.z' or (HERE/n).exists():
            need(raw == (HERE/n).read_bytes())
    models, _, bank, _ = compress(archive)
    raw = (ENGINE/'knowledge_stem/COMPARISON.json').read_bytes()
    need(sha(raw) == REFERENCE)
    ref = json.loads(raw)
    a, ma = C.panel(data)
    b, mb, digest = C.reserve(data,ma)
    need(ref['reserve_audio_sha256'] == digest and len(a)==500 and len(b)==480)
    return dict(order=['correct','leader_changes','gains','losses','top_ties','rank_changes',
                       'twice_rank_l1','certified_top','certified_ranks','max_radius_q24',
                       'max_class_error_q48','with_refinement_top_decision_dots','full_dots'],
                loss_order=['position','correct_class','rival','full_pair_margin_q48',
                            'compressed_pair_margin_q48','full_min_top_gap_q48'],
                agreed_order=['correct','wrong','rejected'], lock=LOCK, authority='DENY_ALL',
                source_sha256=sha(Path(__file__).read_bytes()),
                prior=measure(a, ma, models, bank, ref['prior']),
                reserve=measure(b, mb, models, bank, ref['reserve']))


if __name__ == '__main__':
    data, archive = map(Path,sys.argv[1:]) if len(sys.argv)==3 else (ROOT/'data',ROOT/'knowledge_weights')
    print(json.dumps(run(data,archive),sort_keys=True,separators=(',',':')))

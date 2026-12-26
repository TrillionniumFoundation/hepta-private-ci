"""Paired row-balanced changes of account coverage, samples, teachers and node placement."""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys

if not __debug__:
    raise RuntimeError('enable assertions')
HERE = Path(__file__).resolve().parent
GRAPH = Path(os.environ.get('R15',HERE.parent)).resolve()/'graph'
sys.path.insert(0,str(GRAPH))
from learn import d,np,X,Y,y,design,ridge,solve

SEEDS = tuple(range(8))
N = len(X)
owners,groups = np.unique(d.owner,return_inverse=True)
groups = groups.ravel()
alias = np.unique(X,axis=0,return_inverse=True)[1].ravel()
raw = np.column_stack((X,np.ones(N)))
assert N==15607 and len(owners)==87 and raw.shape==(N,62)
METRICS = ('hit','active','extra','hit_minus_extra')


def pool(rows,f):
    ordered = np.random.default_rng(1515+f).permutation(rows)
    for key in (alias,d.prefix):
        ix = np.unique(key[ordered],return_index=True)[1]
        ordered = ordered[np.sort(ix)]
    assert len(ordered)==len(np.unique(alias[ordered]))==len(np.unique(d.prefix[ordered]))
    sources = np.unique(d.source[ordered])
    assert len(sources)==3
    by = defaultdict(list)
    for i in ordered:
        by[d.owner[i],d.source[i]].append(i)
    tables = [[by[o,s] for s in sources] for o in np.unique(d.owner[ordered])]
    return len(ordered), [z for z in tables if min(map(len,z))>=8]


def draw(options,n,seed):
    rng = np.random.default_rng(seed)
    ids = rng.permutation(len(options))[:n]
    result = np.array([[rng.permutation(part)[:8] for part in options[k]] for k in ids])
    assert result.shape==(n,3,8)
    assert len(np.unique(d.owner[result]))==n
    return result


def panels(data,n_users,budget):
    # Every sample appears exactly once across this setting's training panels.
    k = budget//(3*n_users)
    assert 3*n_users*k==budget and 8%k==len(data)%n_users==0
    a = data.reshape(-1,n_users,3,8//k,k).transpose(0,3,1,2,4).reshape(-1,budget)
    assert np.array_equal(np.sort(a.ravel()),np.sort(data.ravel()))
    for ids in a:
        assert len(np.unique(d.owner[ids]))==n_users
        assert np.all(np.unique(d.source[ids],return_counts=True)[1]==budget//3)
    return a


def split_nodes(ids,w):
    # Quantize exact counts only. Serialize a symmetric lower triangle and the full RHS.
    u = np.unique(d.owner[ids])
    assert len(u)==32 and len(ids)==192
    tri = np.tril_indices(62)
    result = {}
    for n in (1,4,32):
        partial = np.zeros(3627,dtype=np.int64)
        splits = np.array_split(u,n)
        for subset in splits:
            part = ids[np.isin(d.owner[ids],subset)]
            assert len(part)==192//n
            z = raw[part]
            packet = np.r_[(z.T@z)[tri],(z.T@Y[part]).ravel()].astype('<u2').tobytes()
            partial += np.frombuffer(packet,dtype='<u2')
        gram = np.zeros((62,62))
        gram[tri]=partial[:1953]
        gram[(tri[1],tri[0])]=partial[:1953]
        rhs = partial[1953:].reshape(62,27)
        assert np.array_equal(gram,raw[ids].T@raw[ids])
        assert np.array_equal(rhs,raw[ids].T@Y[ids])
        assert np.array_equal(solve(gram+4*np.eye(62),rhs.astype(float)),w)
        result[str(n)] = n*len(packet)
    return result


def confidence(scores,counts,per_teacher):
    # Predictions are averaged across training panels, never voted or pooled.
    summary = {}
    avg = {}
    for name,v in scores.items():
        assert np.all(counts[name]==counts[name][0,0])
        z = v/counts[name][0,0]
        mean = z.mean(0)
        summary[name] = dict(panels_per_draw=int(counts[name][0,0]),
                             totals=dict(zip(METRICS,mean.sum(0).round(4).tolist())),
                             by_draw=z.sum(1).round(4).tolist())
        avg[name] = z
    n = len(owners)
    boot = np.random.default_rng(893).multinomial(n,np.full(n,1/n),size=10000)
    size = np.bincount(groups)
    denom = boot@size
    empty = np.bincount(groups,weights=(y==0).astype(int))
    denominator_empty = boot@empty
    assert denominator_empty.min()>0
    contrasts = {}
    def contrast(a,b):
        change = avg[a]-avg[b]
        delta = change.mean(0)
        q = (boot@delta)/denom[:,None]
        ci = 100*np.stack([delta.sum(0)/N,*np.quantile(q,[.025,.975],axis=0)],axis=1)
        diff = (per_teacher[a]/counts[a][0,0]-per_teacher[b]/counts[b][0,0])/len(SEEDS)
        assert np.isclose(diff.sum(),delta[:,0].sum())
        positive = delta[:,0]>0
        negative = delta[:,0]<0
        false_change = (boot@delta[:,2])/denominator_empty
        contrasts[a+' minus '+b] = dict(
            owners_better_equal_worse=[int(positive.sum()),int((~positive&~negative).sum()),int(negative.sum())],
            teacher_hit_pp=(100*diff/np.bincount(d.source)).round(4).tolist(),
            false_send_pp_on_empty=(100*np.r_[delta[:,2].sum()/empty.sum(),
                                               np.quantile(false_change,[.025,.975])]).round(4).tolist(),
            percentage_points=dict(zip(METRICS,ci.round(4).tolist())),
            equal_owner_hit_pp=round(float(100*(delta[:,0]/size).mean()),4),
            draw_range_hit_pp=(100*np.array([min(change[:,:,0].sum(1)),
                                              max(change[:,:,0].sum(1))])/N).round(4).tolist())
    for row in (96,192):
        for u,v in ((32,8),(16,8),(32,16)):
            contrast(f'u{u}r{row}',f'u{v}r{row}')
    for u in (8,16,32):
        contrast(f'u{u}r192',f'u{u}r96')
    for name in ('repeat96','one64x3','one192'):
        contrast('u32r192',name)
    for a,b in [('u32r384','u32r192'),('u32r768','u32r384'),
                ('repeat96','u32r96'),('one64x3','one64'),('one192','one64x3'),
                ('flat12r72','flat3r72'),('flat12r144','flat6r144')]:
        contrast(a,b)
    return summary,contrasts


def run():
    results = defaultdict(lambda:np.zeros((len(SEEDS),len(owners),4),dtype=np.int32))
    counts = defaultdict(lambda:np.zeros((len(SEEDS),20),dtype=np.int32))
    per_teacher = defaultdict(lambda:np.zeros(4,dtype=np.int64))
    pred_hash = hashlib.sha256()
    manifest = hashlib.sha256()
    anchors = np.zeros(N,dtype='u1')
    appearances = np.zeros(N,dtype='i4')
    folded = []
    n_multi = n_copied = 0
    for f,blocks,te in d.splits(True):
        outer = np.concatenate(blocks)
        appearances[te]+=1
        for col in (d.source,d.owner,d.prefix,alias):
            assert not np.intersect1d(col[outer],col[te]).size
        # Original graph/learn.py source heads and link isolation, kept identical.
        link = outer[d.fold[outer]==(f%5+1)%5]
        fit = outer[(d.fold[outer]!=(f%5+1)%5)&~np.isin(d.prefix[outer],d.prefix[link])
                    &~np.isin(alias[outer],alias[link])]
        for col in (d.owner,d.prefix,alias):
            assert not np.intersect1d(col[fit],col[link]).size
        eval_rows = np.r_[link,te]
        votes = np.stack([d.scores(d.rebuild(fit[d.source[fit]==s]),eval_rows).argmax(1)
                          for s in np.unique(d.source[fit])],axis=1)
        z = np.zeros((N,82))
        z[eval_rows] = design(votes)
        anchors[te] = (z[te]@ridge(z[link],Y[link])).argmax(1)
        unique,options = pool(outer,f)
        unique_link,secondary = pool(link,f)
        folded.append([f,len(outer),unique,len(options),len(fit),len(link),unique_link,len(secondary)])
        def observe(name,ids,features=raw):
            tr = features[ids]
            w = ridge(tr,Y[ids])
            p = (features[te]@w).argmax(1).astype('u1')
            right = (p==y[te]).astype('i4')
            extra = ((p!=0)&(y[te]==0)).astype('i4')
            diff = np.column_stack([right,right*(y[te]!=0),extra,right-extra])
            np.add.at(results[name][seed],groups[te],diff)
            counts[name][seed,f]+=1
            per_teacher[name][f//5]+=right.sum()
            manifest.update(name.encode()+ids.astype('<u4').tobytes())
            pred_hash.update(p.tobytes())
            return w

        for seed in SEEDS:
            cube = draw(options,32,70000+100*f+seed)
            for u in (8,16,32):
                for b in (96,192,384,768):
                    if b>u*24:
                        continue
                    for ids in panels(cube,u,b):
                        w = observe(f'u{u}r{b}',ids)
                        if (u,b)==(32,192):
                            payload = split_nodes(ids,w)
                            n_multi += 1
                        if (u,b)==(32,96):
                            observe('repeat96',np.tile(ids,2))

            # Each of the three teachers is evaluated separately, never chosen by test quality.
            single192 = []
            for t in range(3):
                p = cube[:,t,:].reshape(32,4,2).transpose(1,0,2)
                for j in range(4):
                    ids = p[j].ravel()
                    base = observe('one64',ids)
                    copies = np.tile(ids,3)
                    observe('one64x3',copies)
                    # A normalized copy-count control restores lambda and information exactly.
                    gram = raw[copies].T@raw[copies]/3
                    rhs = raw[copies].T@Y[copies]/3
                    assert np.array_equal(solve(gram+4*np.eye(62),rhs),base)
                    n_copied += 1
                    unique_ids = np.delete(p,j,axis=0).ravel()
                    assert len(np.unique(alias[unique_ids]))==192
                    single192.append(unique_ids)
                    observe('one192',unique_ids)
            assert np.array_equal(np.sort(np.concatenate(single192)),np.repeat(np.sort(cube.ravel()),3))
            small = draw(secondary,12,80000+100*f+seed)
            for u,b in ((3,72),(6,72),(12,72),(6,144),(12,144)):
                for ids in panels(small,u,b):
                    observe(f'flat{u}r{b}',ids,z)
    assert np.all(appearances==1)
    expected = json.loads((GRAPH/'results.json').read_text())['summary']['flat']['digest']
    assert hashlib.sha256(anchors.tobytes()).hexdigest()==expected
    summary,paired = confidence(results,counts,per_teacher)
    return dict(summary=summary,paired=paired,folds=folded,n=N,empty=int((y==0).sum()),
                rows_digest=manifest.hexdigest(),prediction_digest=pred_hash.hexdigest(),
                original_flat=expected,models=int(sum(v.sum() for v in counts.values())),
                nodes=dict(bytes=payload,checks=n_multi),normalized_copies=n_copied)


if __name__=='__main__':
    result = json.dumps(run(),indent=2,sort_keys=True)+'\n'
    if '--verify' in sys.argv:
        assert (HERE/'results.json').read_text()==result
        print('OK: paired panels, node sums, source replication and original flat predictions')
    else:
        print(result,end='')

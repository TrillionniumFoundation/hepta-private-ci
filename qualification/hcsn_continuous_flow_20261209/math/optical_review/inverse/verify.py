"""Compare R18 calculations with recorded, separately trained R17 and R18 jobs."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys
for name in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS']:
    os.environ[name]='1'

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]/'optical_study'
TOL = 1.e-8
arms = ('global','local','globalWeighted','localWeighted')


def sha(data):
    return sha256(data).hexdigest()


def compare(p, q, y):
    return dict(changed=int(sum(p != q)), gained=int(sum((p != y) & (q == y))),
                lost=int(sum((p == y) & (q != y))),
                both_wrong_change=int(sum((p != q) & (p != y) & (q != y))))


def series(samples):
    return [float(x) for x in np.quantile(samples,[0.,.25,.5,.75,1.])]


def verify(gpu=None):
    report = dict(tolerance=TOL)
    def load(key, path):
        data = path.read_bytes()
        report[key+'_sha'] = sha(data)
        return json.loads(data)
    cpu = load('cpu',HERE/'CPU.json')
    r17 = load('r17',STUDY/'JOINT_GPU.json')
    assert r17['passed'] and r17['input_sha'] == cpu['input_sha'] and r17['schema']=='hepta.optical.r17'
    assert r17['device']=='cuda'
    if gpu:
        gpu = load('r18',gpu)
        assert gpu['passed'] and gpu['input_sha']==cpu['input_sha'] and gpu['schema']=='hepta.optical.r18'
        assert gpu['device']=='cuda' and gpu['arms']==list(arms)
        report['hardware'] = gpu['hardware']
        report['torch'] = gpu['torch']
        assert len(gpu['folds'])==15
    data = HERE/'HELD.npz'
    report['held_sha'] = sha(data.read_bytes())
    assert report['held_sha']==cpu['held_sha']
    with np.load(data) as z:
        y = np.tile(z['labels'],3)
        pred = z['predictions']
    assert pred.shape==(5391,13) and len(y)==len(pred)
    assert cpu['order']==['direct']+[a+str(i) for a in arms for i in (1,5,20)]
    rows = cpu['folds']
    assert len(rows)==len(r17['folds'])==15
    old_errors = []
    gpu_errors = []
    mismatches = []
    gpu_choices = 0
    offset = 0
    for j, row in enumerate(rows):
        n = row['n']
        old = r17['folds'][j]
        assert n==[360,360,359,359,359][j%5] and row['start']==offset%1797
        assert row['seed']==[271,577,911][j//5]
        check = old['models']['direct']
        assert check[0]==row['models']['direct']['correct'] and check[-1]==row['models']['direct']['sha']
        old_errors.append(abs(check[2]-row['models']['direct']['loss']))
        if gpu:
            new = gpu['folds'][j]
            assert set(new['models'])==set(cpu['order'])
            assert new['init_ns']>0 and new['init_ns']==new['models']['direct'][1]
        for rec in [old]+([new] if gpu else []):
            for key in ('seed','start','n','center_sha'):
                assert rec[key]==row[key],(j,key)
        for k,key in enumerate(cpu['order']):
            p = pred[offset:offset+n,k]
            ref = row['models'][key]
            assert sha(p.tobytes())==ref['sha']
            assert int(sum(p==y[offset:offset+n]))==ref['correct']
            assert int(sum(p!=pred[offset:offset+n,0]))==ref['drift']
            if gpu:
                correct, ns, loss, digest = new['models'][key]
                assert ns>=new['init_ns']
                error = abs(ref['loss']-loss)
                gpu_errors.append(error)
                if error>=TOL or correct!=ref['correct'] or digest!=ref['sha']:
                    mismatches.append(dict(trial=j,model=key,error=error,correct=correct,
                                           cpu=ref['correct'],pred_equal=digest==ref['sha']))
        for arm in arms:
            t = row['tracks'][arm]
            assert len(t['choices'])==len(t['losses'])==20
            losses = [row['models']['direct']['loss']]+t['losses']
            assert np.all(np.diff(losses)<=0.)
            assert np.array_equal(np.diff(losses)==0.,np.array(t['choices'])==0)
            for v in [1,5,20]:
                assert row['models'][arm+str(v)]['loss']==losses[v]
            if gpu:
                a,b = t['choices'],new['choices'][arm]
                assert len(b)==20
                gpu_choices += sum(x==y for x,y in zip(a,b))
                if a!=b:
                    mismatches.append(dict(trial=j,arm=arm,cpu=a,gpu=b))
        offset += n
    assert offset==5391 and max(old_errors)<TOL
    report['direct_vs_r17'] = dict(folds=15,decisions=offset,max_loss_difference=max(old_errors))
    if gpu:
        report['r18_check'] = dict(checkpoints=len(gpu_errors),decisions=int(pred.size),matching_steps=gpu_choices,
                                  max_loss_difference=max(gpu_errors),differences=mismatches,passed=not mismatches)
    report['numerical_checks'] = {k:max(r['checks'][k] for r in rows) for k in ('log_ratio','kkt','derivative')}
    report['numerical_checks']['min_sd'] = min(r['checks']['min_sd'] for r in rows)
    report['summary'] = {}
    if gpu:
        direct = np.array([r['init_ns'] for r in gpu['folds']])
    for k,key in enumerate(cpu['order']):
        correct = pred[:,k]==y
        counts = np.array([r['models'][key]['correct']-r['models']['direct']['correct'] for r in rows])
        result = dict(loss=float(np.mean([r['models'][key]['loss'] for r in rows])),
                      correct=int(correct.sum()),accuracy=float(correct.mean()),
                      seed_correct=correct.reshape(3,-1).sum(1).tolist(),
                      block_delta=counts.reshape(3,5).sum(0).tolist(),
                      win_tie_loss=[int(sum(counts>0)),int(sum(counts==0)),int(sum(counts<0))],
                      drift=compare(pred[:,0],pred[:,k],y))
        if gpu:
            ns = np.array([r['models'][key][1] for r in gpu['folds']])
            result.update(median_ms=float(np.median(ns)*1.e-6),iqr_ms=series(ns*1.e-6)[1:4:2],
                          paired_direct_ratio=float(np.median(ns/direct)))
        report['summary'][key]=result
    report['updates'] = {}
    for arm in arms:
        q = [r['tracks'][arm] for r in rows]
        def field(k):
            return np.array([r[k] for r in q])
        accept = field('choices')!=0
        angles = field('clipped_cosine')
        no_restart = np.all(np.diff(accept.astype(int),axis=1)<=0)
        report['updates'][arm] = dict(index_counts=np.bincount(field('choices').ravel(),minlength=6).tolist(),
            accepted_by_trial=accept.sum(1).tolist(),stays_stopped=bool(no_restart),
            full_step_worse=sum(t['full_step_bad'] for t in q),minimum_gap=float(field('nearest_tie').min()),
            raw_cosine=series(field('cosine')),full_clipped_cosine=series(angles),
            full_clipped__non_descent=int(sum((angles<=0).ravel())),
            clipped_target_fraction=float(field('clipped_counts').sum()/(20*50*3*1797*4)))
    report['r17_summary'] = {}
    for k in r17['folds'][0]['models']:
        a = [r['models'][k] for r in r17['folds']]
        report['r17_summary'][k] = dict(correct=sum(r[0] for r in a),loss=float(np.mean([r[2] for r in a])),
                                        median_ms=float(np.median([r[1] for r in a])*1e-6))
    return report


if __name__=='__main__':
    path = STUDY/'INVERSE_GPU.json'
    report = verify(path if path.exists() and '--cpu-only' not in sys.argv else None)
    outfile = 'RESULT.json' if 'r18_check' in report else 'CPU_SUMMARY.json'
    (HERE/outfile).write_text(json.dumps(report,allow_nan=False,indent=2)+'\n')
    print(report['direct_vs_r17'], report.get('r18_check'))
    for name,v in report['summary'].items():
        print(name,v['correct'],v['seed_correct'],round(v['loss'],6),v['drift'],v.get('median_ms'))


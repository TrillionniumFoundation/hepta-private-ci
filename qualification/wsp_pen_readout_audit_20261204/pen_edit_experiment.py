from pathlib import Path
import hashlib
import json
import time

import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from scipy.stats import binomtest
from sklearn.model_selection import train_test_split

from pen_probe import MODEL, PIN, ROOT, data, forward


def geometry(x):
    x = x.astype(np.float64)
    mu = x.mean(0)
    sd = x.std(0)
    assert (sd > 0).all()
    return (x - mu) / sd, mu, sd


def into_raw(w, b, mu, sd):
    raw = w / sd[:, None]
    bias = b - mu @ raw
    return raw.T, bias


def ridge(x, y, alpha):
    start = time.perf_counter()
    z, mu, sd = geometry(x)
    target = np.eye(10)[y]
    b = target.mean(0)
    gram = z.T @ z / len(z)
    gram.flat[::49] += alpha
    rhs = z.T @ (target - b) / len(z)
    w = np.linalg.solve(gram, rhs)
    raw = into_raw(w, b, mu, sd)
    return raw, {'seconds': time.perf_counter() - start, 'iterations': 0,
                 'normal_equation_residual': float(np.max(np.abs(gram @ w - rhs)))}


def gradient(x, y, alpha, objective, start_raw):
    start = time.perf_counter()
    z, mu, sd = geometry(x)
    targets = np.eye(10)[y]
    w0, b0 = start_raw
    initial_w = w0.T * sd[:, None]
    initial_b = b0 + mu @ w0.T
    initial = np.r_[initial_w.ravel(), initial_b]
    calls = 0

    def loss_grad(theta):
        nonlocal calls
        calls += 1
        w = theta[:480].reshape(48, 10)
        b = theta[480:]
        score = z @ w + b
        if objective == 'mse':
            residual = score - targets
            loss = np.square(residual).sum() / (2 * len(z))
            ds = residual / len(z)
        else:
            logs = score - logsumexp(score, axis=1)[:, None]
            loss = -logs[np.arange(len(z)), y].mean()
            ds = (np.exp(logs) - targets) / len(z)
        loss += alpha * np.square(w).sum() / 2
        dw = z.T @ ds + alpha * w
        db = ds.sum(0)
        return loss, np.r_[dw.ravel(), db]

    result = minimize(loss_grad, initial, method='L-BFGS-B', jac=True,
                      options={'maxiter': 1000 if objective == 'mse' else 300,
                               'gtol': 1e-9, 'ftol': 1e-13, 'maxls': 30})
    raw = into_raw(result.x[:480].reshape(48, 10), result.x[480:], mu, sd)
    return raw, {'seconds': time.perf_counter()-start, 'iterations': int(result.nit),
                 'objective_calls': calls, 'converged': bool(result.success),
                 'status': str(result.message), 'loss': float(result.fun),
                 'gradient_inf': float(np.abs(result.jac).max())}


def metrics(logits, y):
    correct = logits.argmax(1) == y
    return {'accuracy': float(correct.mean()), 'correct': int(correct.sum()),
            'mse': float(np.square(logits - np.eye(10)[y]).mean()),
            'cross_entropy': float(np.mean(logsumexp(logits, axis=1) - logits[np.arange(len(y)),y]))}


def paired(base, new, y):
    b = base.argmax(1) == y
    c = new.argmax(1) == y
    delta = c.astype(int) - b.astype(int)
    rng = np.random.default_rng(721)
    resample = np.empty(2000)
    for i in range(2000):
        resample[i] = delta[rng.integers(0, len(y), len(y))].mean()
    fixed = int(np.sum(~b & c))
    broken = int(np.sum(b & ~c))
    return {'accuracy_delta': float(delta.mean()),
            'paired_bootstrap_95': np.quantile(resample, [.025,.975]).tolist(),
            'corrected_baseline_errors': fixed, 'broken_baseline_correct': broken,
            'old_correct_retention': float(c[b].mean()),
            'mcnemar_exact_p': float(binomtest(fixed, fixed+broken).pvalue) if fixed+broken else 1.0,
            'class_accuracy': {str(k):float(c[y==k].mean()) for k in range(10)}}


def main():
    cache = np.load(ROOT/'features.npz')
    x, y, tx, ty = [cache[k] for k in ('train_x','train_y','test_x','test_y')]
    raw_train, raw_test = data()
    values = np.frombuffer(MODEL,'<f4',offset=8).copy()
    base_raw = (values[2174:2654].reshape(10,48).astype(float), values[2654:].astype(float))
    all_candidates = []
    fit_records = []
    # Test data is not used by candidate generation or selection.
    for seed in (17,29,43):
        fit, valid = train_test_split(np.arange(len(x)),test_size=.2,random_state=seed,stratify=y)
        tuning = []
        for alpha in 10.0**np.arange(-12,0):
            raw, cost = ridge(x[fit],y[fit],alpha)
            scores = x[valid].astype(float) @ raw[0].T + raw[1]
            tuning.append({'alpha':float(alpha),**metrics(scores,y[valid]),**cost})
        best = max(tuning,key=lambda v:(v['accuracy'],-v['mse'],v['alpha']))
        alpha = best['alpha']
        raw, cost = ridge(x,y,alpha)
        all_candidates.append((f'ridge_{seed}', raw))
        fit_records.append({'name':f'ridge_{seed}','alpha':alpha,'tuning':tuning,'fit':cost})
        rawg, costg = gradient(x,y,alpha,'mse',base_raw)
        all_candidates.append((f'mse_lbfgs_{seed}',rawg))
        fit_records.append({'name':f'mse_lbfgs_{seed}','alpha':alpha,'shared_ridge_tuning':True,'fit':costg})
        cetune = []
        for ca in (1e-4,1e-2,1.):
            cr, cc = gradient(x[fit],y[fit],ca,'ce',base_raw)
            score = x[valid].astype(float) @ cr[0].T + cr[1]
            cetune.append({'alpha':ca,**metrics(score,y[valid]),**cc})
        cbest = max(cetune,key=lambda v:(v['accuracy'],-v['cross_entropy'],v['alpha']))
        cr, cc = gradient(x,y,cbest['alpha'],'ce',base_raw)
        all_candidates.append((f'ce_lbfgs_{seed}',cr))
        fit_records.append({'name':f'ce_lbfgs_{seed}','alpha':cbest['alpha'],'tuning':cetune,'fit':cc})
        flat_base=np.r_[base_raw[0].ravel(),base_raw[1]]
        flat_candidate=np.r_[raw[0].ravel(),raw[1]]
        noise=np.random.default_rng(10000+seed).normal(size=490)
        noise*=np.linalg.norm(flat_candidate-flat_base)/np.linalg.norm(noise)
        rand=flat_base+noise
        all_candidates.append((f'random_matched_{seed}',(rand[:480].reshape(10,48),rand[480:])))
        print('trained', seed, 'ridge_alpha',alpha,'ce_alpha',cbest['alpha'],flush=True)
    # Seal generated candidate identities and all validation choices before final test.
    outdir=ROOT/'candidates';outdir.mkdir(exist_ok=True)
    candidates=[]
    for name,(w,b) in all_candidates:
        candidate=values.copy();candidate[2174:2654]=w.astype(np.float32).ravel();candidate[2654:]=b.astype(np.float32)
        payload=MODEL[:8]+candidate.tobytes()
        assert payload[:8+4*2174] == MODEL[:8+4*2174]
        digest=hashlib.sha256(payload).hexdigest()
        (outdir/f'{name}.bin').write_bytes(payload)
        candidates.append({'name':name,'sha256':digest,'changed_f32_words':int(np.sum(candidate.view(np.uint32)!=values.view(np.uint32))),'head_l2':float(np.linalg.norm(candidate[2174:].astype(float)))})
    seal={'plan_sha256':hashlib.sha256((ROOT/'EXPERIMENT_PLAN.md').read_bytes()).hexdigest(),'fit_records':fit_records,'candidates':candidates}
    (ROOT/'candidate_seal.json').write_text(json.dumps(seal,indent=2)+'\n')
    baseline=cache['test_logits'].astype(float)
    result={'source_commit':'494689d10dde0883f9140b9ed6c42f1c97833fac','model_sha256':PIN,'test_rows':len(ty),'baseline':metrics(baseline,ty),'results':[]}
    for item in candidates:
        v=np.frombuffer((outdir/f"{item['name']}.bin").read_bytes(),'<f4',offset=8).copy()
        start=time.perf_counter();f,sc,sp=forward(raw_test[:,:16],v);elapsed=time.perf_counter()-start
        assert np.array_equal(f,tx)
        train_score=x.astype(float)@v[2174:2654].reshape(10,48).T+v[2654:]
        result['results'].append({**item,'test':metrics(sc.astype(float),ty),'train':metrics(train_score,y),'paired':paired(baseline,sc,ty),'full_forward_seconds':elapsed})
    fp64=tx.astype(float)@base_raw[0].T+base_raw[1]
    result['arithmetic_only_float64']={'test':metrics(fp64,ty),'paired':paired(baseline,fp64,ty)}
    (ROOT/'experiment_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'baseline':result['baseline'],'rows':[(x['name'],x['test']['accuracy'],x['paired']['corrected_baseline_errors'],x['paired']['broken_baseline_correct']) for x in result['results']],'arithmetic_control':result['arithmetic_only_float64']['test']},indent=2),flush=True)


if __name__=='__main__':main()

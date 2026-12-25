"""Replay upstream programs and frozen diagnostic arms; never edit upstream files."""
import ast
import copy
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import types
import warnings

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, accuracy_score, brier_score_loss
from sklearn.neural_network import MLPClassifier

ROOT=Path(__file__).resolve().parent
UP=ROOT/'upstream'
OUT=ROOT/'run'
OUT.mkdir(exist_ok=True)

def hash_file(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def verify_source():
    man=json.loads((ROOT/'SOURCE_MANIFEST.json').read_text())
    for f in man['files']:
        b=(UP/f['path']).read_bytes()
        assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==f['git_blob_sha1'],f['path']
        assert hashlib.sha256(b).hexdigest()==f['sha256'],f['path']
    return len(man['files'])

def scores(y,p):
    return {'auc':float(roc_auc_score(y,p)),'accuracy':float(accuracy_score(y,p>0.5)),
            'brier':float(brier_score_loss(y,p))}

def main():
    t0=time.perf_counter()
    checked=verify_source()
    # Import exact leaf modules without importing the unused editor/backend front end.
    pkg=types.ModuleType('wspml');pkg.__path__=[str(UP/'wspml')]
    sys.modules['wspml']=pkg
    from wspml.net import MLP,softmax
    from wspml.prep import Preprocessor
    sys.path.insert(0,str(UP/'bench'))
    import datasets as dsets
    refs={}
    for ln in (UP/'bench/results/results.jsonl').read_text().splitlines():
        r=json.loads(ln)
        if r.get('suite')=='fresh':refs[(r['dataset'],r['split'],r['method'])]=r
    protocol=json.loads((ROOT/'PROTOCOL.json').read_text())
    all_rows=[]
    for task in protocol['tasks']:
      base=dsets.load(task)
      for ds in [base,dsets.blind(base)]:
       for seed in protocol['seeds']:
        key=f'fresh-{ds.name}-s{seed}'
        run=OUT/key;run.mkdir(exist_ok=True)
        Xtr,Xte,ytr,yte=dsets.split(ds,seed,32)
        classes=np.unique(ytr)
        yi=np.searchsorted(classes,ytr);yt=np.searchsorted(classes,yte)
        prep=Preprocessor().fit(Xtr);ztr=prep.transform(Xtr);zte=prep.transform(Xte)
        spec={'task':'classification','target_name':'target','features':prep.features,
              'n_in':len(prep.features),'n_out':2,'classes':[str(c) for c in classes],
              'classes_raw':classes.tolist(),'limits':{'max_hidden':64,'max_layers':2}}
        (run/'spec.json').write_text(json.dumps(spec,indent=2)+'\n')
        program=UP/'bench/results/circuits'/key/'build.py'
        # Released scripts inspected before execution: only numpy and lib imports.
        tree=ast.parse(program.read_text())
        imports=[]
        for n in ast.walk(tree):
            if isinstance(n,ast.Import): imports.extend(a.name for a in n.names)
            if isinstance(n,ast.ImportFrom):imports.append(n.module)
        assert set(imports)<=set(['numpy','lib']),imports
        shutil.copyfile(program,run/'build.py')
        shutil.copyfile(UP/'wspml/templates/lib.py',run/'lib.py')
        ts=time.perf_counter()
        pr=subprocess.run([sys.executable,'build.py'],cwd=run,text=True,capture_output=True,timeout=20)
        (run/'build.stdout.log').write_text(pr.stdout);(run/'build.stderr.log').write_text(pr.stderr)
        assert pr.returncode==0,(key,pr.stderr)
        net=MLP.load(run/'weights.npz');net.validate(ztr.shape[1],2,max_layers=2)
        p=softmax(net.forward(zte))[:,1]
        p_reloaded=softmax(MLP.load(run/'weights.npz').forward(zte))[:,1]
        assert np.array_equal(p,p_reloaded)
        author=refs[(ds.name,seed,'wsp')]
        sc=scores(yt,p)
        record={'dataset':ds.name,'split':seed,'n_train':len(ztr),'n_test':len(zte),'architecture':net.sizes,
                'n_params':net.n_params,'wsp':sc,'wsp_build_seconds':time.perf_counter()-ts,
                'official_auc':author['roc_auc'],'official_accuracy':author['accuracy'],
                'official_auc_error':sc['auc']-author['roc_auc'],'official_accuracy_error':sc['accuracy']-author['accuracy'],
                'upstream_agent_cost_usd':author.get('cost_usd'),'upstream_agent_seconds':author.get('seconds'),
                'weights_sha256':hash_file(run/'weights.npz'),'reloaded_prediction_bitwise_match':True}
        predictions={'y':yt,'wsp':p}
        for name,model in [
            ('logreg',LogisticRegression(max_iter=5000)),
            ('mlp_sklearn',MLPClassifier(hidden_layer_sizes=(64,),max_iter=3000,random_state=seed))
        ]:
            ts=time.perf_counter()
            with warnings.catch_warnings(record=True) as ws:
                warnings.simplefilter('always');model.fit(ztr,yi)
            pp=model.predict_proba(zte)[:,1]
            record[name]={**scores(yt,pp),'seconds':time.perf_counter()-ts,'warnings':[str(w.message) for w in ws]}
            predictions[name]=pp
        prior=np.full(len(yt),np.mean(yi));record['prior']=scores(yt,prior);predictions['prior']=prior
        # Analytic output refit is a diagnostic separate from original WSP replay.
        htr=net.hidden(ztr);hte=net.hidden(zte)
        htr=htr[-1] if htr else ztr;hte=hte[-1] if hte else zte
        A=np.column_stack([htr,np.ones(len(htr))]);E=np.column_stack([hte,np.ones(len(hte))])
        reg=np.eye(A.shape[1])*0.1;reg[-1,-1]=0
        gram=A.T@A+reg;rhs=A.T@(2*yi-1)
        theta=np.linalg.solve(gram,rhs)
        residual=float(np.linalg.norm(gram@theta-rhs))
        edited=copy.deepcopy(net);edited.W[-1]=np.stack([-theta[:-1]/2,theta[:-1]/2]);edited.b[-1]=np.array([-theta[-1]/2,theta[-1]/2])
        edited.save(run/'ridge_readout.npz')
        pp=softmax(MLP.load(run/'ridge_readout.npz').forward(zte))[:,1]
        np.testing.assert_allclose(MLP.load(run/'ridge_readout.npz').forward(zte)[:,1]-MLP.load(run/'ridge_readout.npz').forward(zte)[:,0],E@theta,rtol=1e-12,atol=1e-12)
        record['frozen_hidden_ridge']={**scores(yt,pp),'normal_equation_residual':residual};predictions['frozen_hidden_ridge']=pp
        perm_scores=[]
        for rs in range(1000,1032):
            rng=np.random.default_rng(rs);nn=copy.deepcopy(net)
            nn.W=[rng.permutation(w.reshape(-1)).reshape(w.shape) for w in net.W]
            nn.b=[rng.permutation(b) for b in net.b]
            pp=softmax(nn.forward(zte))[:,1];perm_scores.append({'seed':rs,**scores(yt,pp)})
        record['permutation_mean']={m:float(np.mean([r[m] for r in perm_scores])) for m in ['auc','accuracy','brier']}
        (run/'permutation_scores.json').write_text(json.dumps(perm_scores,indent=2)+'\n')
        np.savez_compressed(run/'predictions.npz',**predictions)
        (run/'record.json').write_text(json.dumps(record,indent=2)+'\n');all_rows.append(record)
        print(json.dumps({'key':key,'wsp_auc':sc['auc'],'official_auc_error':record['official_auc_error'],'logreg_auc':record['logreg']['auc'],'mlp_auc':record['mlp_sklearn']['auc'],'ridge_auc':record['frozen_hidden_ridge']['auc']}),flush=True)
    summary={}
    for ds in sorted({r['dataset'] for r in all_rows}):
        rows=[r for r in all_rows if r['dataset']==ds]
        summary[ds]={arm:{m:float(np.mean([r[arm][m] for r in rows])) for m in ['auc','accuracy','brier']} for arm in ['wsp','logreg','mlp_sklearn','prior','frozen_hidden_ridge','permutation_mean']}
    receipt={'upstream_commit':protocol['upstream_commit'],'source_files_before':checked,'source_files_after':verify_source(),
             'protocol_sha256':hash_file(ROOT/'PROTOCOL.json'),'runner_sha256':hash_file(__file__),
             'n_runs':len(all_rows),'max_auc_match_error':max(abs(r['official_auc_error']) for r in all_rows),
             'max_accuracy_match_error':max(abs(r['official_accuracy_error']) for r in all_rows),
             'elapsed_seconds':time.perf_counter()-t0,'numpy':np.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__,'python':sys.version,
             'limits':['Frozen author program replay, not a new LLM search','Original random-row split, not time-forward trading validation','Two selected tasks are a method boundary diagnostic, not the entire paper','Ridge and permutation are new frozen diagnostics, not author protocol']}
    (OUT/'records.json').write_text(json.dumps(all_rows,indent=2)+'\n');(OUT/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n');(OUT/'EXECUTION_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'summary':summary,'receipt':receipt},indent=2))

if __name__=='__main__': main()

"""Execute unchanged historical R18 solvers on pinned old private caches.

Configuration and frozen file contents enter as JSON in argv[1]. All outputs
are isolated research copies. No training/OMS/service module is imported.
"""
from __future__ import annotations
import base64, contextlib, hashlib, io, json, os, resource, sys, time, traceback, types, zlib
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2',
                  CUDA_VISIBLE_DEVICES='', HIP_VISIBLE_DEVICES='', ROCR_VISIBLE_DEVICES='')
os.umask(0o077)
SHA=lambda b: hashlib.sha256(b).hexdigest()
TIMINGS={'seconds','svd_seconds','seconds_after_shared_svd','reconstructed_seconds',
         'reconstruction_seconds','shared_gram_seconds','optimizer_seconds','peak_rss_bytes'}

def compare(a,b,path='',out=None):
    """Compare deterministic values separately from timing and memory fields."""
    if out is None:out={'numeric_count':0,'numeric_max_abs':0.,'numeric_max_rel':0.,'non_numeric_mismatches':[]}
    if isinstance(a,dict) and isinstance(b,dict):
        if set(a)!=set(b):out['non_numeric_mismatches'].append(path+':keys')
        for k in a.keys() & b.keys():
            if k not in TIMINGS:compare(a[k],b[k],path+'.'+k,out)
    elif isinstance(a,list) and isinstance(b,list):
        if len(a)!=len(b):out['non_numeric_mismatches'].append(path+':length')
        for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+'['+str(i)+']',out)
    elif isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)) and not isinstance(b,bool):
        out['numeric_count']+=1;err=abs(a-b)
        out['numeric_max_abs']=max(out['numeric_max_abs'],float(err))
        out['numeric_max_rel']=max(out['numeric_max_rel'],float(err/max(abs(a),abs(b),1e-300)))
    elif a!=b:out['non_numeric_mismatches'].append(path)
    return out

def run_frozen(name,text,request,output):
    module=types.ModuleType('r18_reproduction_'+name)
    exec(compile(text,name+'.py','exec'),module.__dict__)
    previous=sys.stdin
    log=io.StringIO();began=time.monotonic()
    try:
        sys.stdin=io.StringIO(json.dumps(request))
        with contextlib.redirect_stdout(log):module.main()
    finally:sys.stdin=previous
    (output/(name+'.stdout')).write_text(log.getvalue())
    return time.monotonic()-began

def main(request):
    start=time.monotonic();lock_raw=request['lock'].encode();lock=json.loads(lock_raw)
    assert SHA(lock_raw)==request['lock_sha256']
    available=int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])*1024
    assert available>=2*1024**3,'HOST_MEMORY_GATE'
    os.nice(10)
    import numpy as np
    import scipy
    root=Path(request['output']);root.mkdir(parents=True,exist_ok=False,mode=0o700)
    (root/'LOCK.json').write_bytes(lock_raw)
    frozen=root/'frozen';frozen.mkdir(mode=0o700)
    for name,text in request['sources'].items():
        raw=text.encode();assert SHA(raw)==lock['frozen_files'][name]['sha256'],name
        (frozen/name).write_bytes(raw)
    cfg=request['cfg'];source_before=Path(cfg['adapter']).read_bytes()
    assert SHA(source_before)==lock['source_sha256']
    base_before=Path(cfg['base']).stat()
    original_main_raw=(Path(cfg['output'])/'result.json').read_bytes()
    assert SHA(original_main_raw)==lock['original_main_result_sha256']
    original_main=json.loads(original_main_raw)
    original_derived_raw=Path(request['original_derived']).read_bytes()
    assert SHA(original_derived_raw)==lock['original_derived_result_sha256']
    original_derived=json.loads(original_derived_raw)
    original_ce=json.loads(request['original_ce']);assert SHA(request['original_ce'].encode())==lock['original_ce_result_sha256']
    summary={'schema':'hepta.wsp.r18-faithful-reproduction.v1','complete':False,
       'lock_sha256':SHA(lock_raw),'source_sha256':lock['source_sha256'],'base_sha256':lock['base_sha256'],
       'settlement_sha256':lock['settlement_sha256'],'environment':{'python':sys.version,'numpy':np.__version__,
          'scipy':scipy.__version__,'threads':2,'device':'CPU','nice':os.nice(0),'start_available_memory_bytes':available},
       'scope':lock['scope'],'original_protocols_unchanged':True,'frozen_source_hashes':lock['frozen_files'],
       'new_hyperparameter_or_seed_or_sample_selection':False,'october_data_used':False,'stages':{}}
    def save():
        (root/'reproduction_result.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    save()
    try:
        main_cfg=dict(cfg,output=str(root/'main'))
        seconds=run_frozen('run',request['sources']['run.py'],main_cfg,root)
        new_main=json.loads((root/'main'/'result.json').read_text())
        main_cmp=compare(new_main,original_main)
        old_candidates={q['id']:q for q in original_main['candidates']}
        hashes={q['id']:q['candidate_sha256']==old_candidates[q['id']]['candidate_sha256'] for q in new_main['candidates']}
        summary['stages']['main']={'wall_seconds_including_source_import':seconds,'deterministic_comparison':main_cmp,
             'all_12_direct_candidate_sha_match':all(hashes.values()),'candidate_sha_matches':hashes,
             'selected_unchanged':new_main['C_selected']==lock['expected_original_choice'],
             'result_sha256':SHA((root/'main'/'result.json').read_bytes())}
        save();print(json.dumps({'phase':'main','seconds':seconds,'candidate_shas_match':all(hashes.values())}),flush=True)
        assert all(hashes.values()) and new_main['C_selected']==lock['expected_original_choice'],'DIRECT_IDENTITY_CHANGED'
        # The unchanged diagnostic verifies the exact historical main result;
        # its newly produced values are compared with the historical diagnostic.
        seconds=run_frozen('derived_diagnostics',request['sources']['derived_diagnostics.py'],
               {'cfg':cfg,'frozen_source':request['sources']['run.py'],'output':str(root/'derived')},root)
        derived=json.loads((root/'derived'/'derived_result.json').read_text())
        derived_cmp=compare(derived,original_derived)
        summary['stages']['derived']={'wall_seconds_including_source_import':seconds,'deterministic_comparison':derived_cmp,
             'result_sha256':SHA((root/'derived'/'derived_result.json').read_bytes())}
        save();print(json.dumps({'phase':'derived','seconds':seconds,'complete':derived['complete']}),flush=True)
        ce_cfg=dict(cfg,reader=str(frozen/'run.py'),output=str(root/'ce'))
        seconds=run_frozen('ce_training',request['sources']['ce_training.py'],ce_cfg,root)
        ce=json.loads((root/'ce'/'result.json').read_text())
        ce_cmp=compare(ce,original_ce)
        old_ce={q['id']:q for q in original_ce['candidates']}
        ce_hashes={q['id']:q['candidate_sha256']==old_ce.get(q['id'],{}).get('candidate_sha256') for q in ce['candidates']}
        summary['stages']['ce']={'wall_seconds_including_source_import':seconds,'deterministic_comparison':ce_cmp,
             'all_candidate_sha_match':all(ce_hashes.values()),'candidate_sha_matches':ce_hashes,
             'selected_unchanged':ce['C_selected']==lock['expected_ce_choice'],
             'result_sha256':SHA((root/'ce'/'result.json').read_bytes())}
        assert all(ce_hashes.values()) and ce['C_selected']==lock['expected_ce_choice'],'CE_IDENTITY_CHANGED'
        private_raw=Path(cfg['workspace'],'private.npz').read_bytes();assert SHA(private_raw)==lock['settlement_sha256']
        with np.load(io.BytesIO(private_raw),allow_pickle=False) as p:
            y=p['y'][:,0];part=p['part'];day=p['day'];ix=p['ix']
            summary['cache']={'rows':len(ix),'labels_array_shape':list(p['y'].shape),
              'partitions':{k:{'input_rows':int((part==k).sum()),'valid_labels':int(((part==k)&(y>=0)).sum()),
                    'dates':sorted(set(day[part==k].tolist()))} for k in 'BCF'},
              'block_count':len(new_main['block_sha256']),'block_sha_match':new_main['block_sha256']==original_main['block_sha256'],
              'C_F_shared_dates':sorted(set(day[part=='C']) & set(day[part=='F'])),
              'label_use':'Original primary class column y[:,0]; no label reconstruction or new outcome data.'}
        chosen=lock['expected_original_choice'];ce_chosen=lock['expected_ce_choice']
        summary['quality']={'original':derived['models']['original'],'fixed_B_Jeffreys_prior':derived['models']['jeffreys_prior'],
             'direct_'+chosen:derived['models']['direct_'+chosen],
             'APG4096_'+chosen:derived['models']['pgd4096_'+chosen],
             'PCG_'+chosen:derived['models']['converged_cg_'+chosen],
             'CE_selected':{'C':next(q['C'] for q in ce['candidates'] if q['id']==ce_chosen),'F':ce['test'][ce_chosen]}}
        summary['gradient_convergence']=derived['converged_normal_equations']
        summary['direct_gradient_pairs']={key:{'direct':next(q for q in new_main['candidates'] if q['id']==key),
               'APG4096':new_main['gradient'][key],'PCG':derived['converged_normal_equations'][key]} for key in new_main['gradient']}
        summary['CE_convergence']=[{k:q[k] for k in ('id','radius','steps','converged','continuous_CE','convex_gap','effective_norm','optimizer_seconds')} for q in ce['candidates']]
        summary['costs']={'main_total_seconds':new_main['seconds'],'main_shared_svd_seconds':new_main['svd_seconds'],
             'direct_candidate_seconds_sum':sum(q['seconds_after_shared_svd'] for q in new_main['candidates']),
             'APG4096_seconds_sum':sum(q['seconds'] for q in new_main['gradient'].values()),
             'derived_total_seconds':derived['seconds'],'derived_shared_svd_seconds':derived['svd']['reconstruction_seconds'],
             'PCG_shared_gram_seconds':derived['cg_protocol']['shared_gram_seconds'],
             'PCG_solve_seconds_sum':sum(q['seconds'] for q in derived['converged_normal_equations'].values()),
             'CE_total_seconds':ce['seconds'],'CE_shared_svd_seconds':ce['svd_seconds'],
             'CE_optimizer_seconds_sum':sum(q['optimizer_seconds'] for q in ce['candidates']),
             'scope_note':'Original timing boundaries retained. Direct grid has12 candidates; APG/PCG have3 fixed arms. Shared preprocessing is reported separately; direct timings include physical write/read/rollback and forward evaluation.'}
        assert Path(cfg['adapter']).read_bytes()==source_before
        after=Path(cfg['base']).stat();assert (base_before.st_ino,base_before.st_size,base_before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
        summary.update(complete=True,source_adapter_unchanged=True,base_metadata_unchanged=True,
             elapsed_seconds=time.monotonic()-start,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
             observations=['All methods use the same frozen representation and effective final-row budget.',
               'PCG shares frozen dual multipliers and verifies the same normal equation; it is not an independently tuned training comparison.',
               'CE uses a different loss within the same editable row and radii.',
               'Old B/C/F are reused historical data. The source complete artifact also has an external frozen calibrator; these results describe raw scorer outputs only.',
               'No trading benefit, full-network training superiority, independent future performance or GPT-specific contribution follows from this replay.'])
        save();print(json.dumps({'phase':'complete','seconds':summary['elapsed_seconds'],
             'main_sha_match':summary['stages']['main']['all_12_direct_candidate_sha_match'],
             'ce_sha_match':summary['stages']['ce']['all_candidate_sha_match'],
             'peak_rss_bytes':summary['peak_rss_bytes']}),flush=True)
    except Exception as error:
        summary.update(failure=type(error).__name__+': '+str(error),traceback=traceback.format_exc(),elapsed_seconds=time.monotonic()-start)
        save();raise

if __name__=='__main__':
    value=sys.argv[1]
    main(json.loads(zlib.decompress(base64.b64decode(value[8:])) if value.startswith('@packed:') else value))

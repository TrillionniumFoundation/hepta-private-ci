"""Memory-bounded backend for the frozen evaluator. Separates stats and one native model per process."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter
ROOT=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,out):p.write_text(json.dumps(out,allow_nan=False)+'\n')

def score_table(args,seal,loc):
    from stats import partition, panel, per_block, summaries, addresses
    import numpy as np
    inputs={s:partition(args.data,s) for s in ('validation','test')}
    panels={s:panel(b) for s,b in inputs.items()}
    ref=dict(np.load(loc/'selected-ref.npz'));counts=np.load(loc/'stats.npz')['counts'];a=summaries(counts)
    out={}
    for kind in ('compiled','pooled','bigram','trigram'):
        fn=lambda w:per_block(w,ref=ref,archive=a,counts=counts,tau=seal['bare_selected_tau'],kind=kind)
        v=fn(panels['validation']);t=fn(panels['test'])
        out[kind]={'validation':float(v.mean()),'test':float(t.mean()),'full_validation':float(fn(inputs['validation']).mean()),
                   'full_test':float(fn(inputs['test']).mean()),'test_blocks':t.tolist()}
    p,c,y=addresses(panels['test'])
    save(loc/'table-stage.json',{'rows':out,'coverage':float(np.isin(p*256+c,ref['pair_ids']).mean()),
           'validation_windows':len(inputs['validation']),'test_windows':len(inputs['test'])})

def score_native(args,seal,loc):
    import torch
    from codec import ordinary,native_metric
    from study import Model
    from stats import partition,panel
    torch.set_num_threads(1);start=perf_counter()
    f=loc/(args.arm+'.pt.gz');assert sha(f)==seal['compressed'][args.arm]['sha']
    h=hashlib.sha256()
    with gzip.open(f,'rb') as p:
        for block in iter(lambda:p.read(1<<20),b''):h.update(block)
    assert h.hexdigest()==seal['models'][args.arm]['sha256']
    with torch.device('meta'):
        m=Model(args.arm,ordinary(read(ROOT.parent/'tables.json')))
    with gzip.open(f,'rb') as p:
        state=torch.load(p,weights_only=True,map_location='cpu')
    m.load_state_dict(state,assign=True);del state
    reload_s=perf_counter()-start
    v=panel(partition(args.data,'validation'));t=panel(partition(args.data,'test'))
    tic=perf_counter();rv=native_metric(m,v);rt=native_metric(m,t);duration=perf_counter()-tic
    assert abs(rv['bpb']-seal['models'][args.arm]['validation_native_bpb'])<1e-7
    save(loc/(args.arm+'.native-stage.json'),dict(validation=rv['bpb'],test=rt['bpb'],test_blocks=rt['per_block_bpb'],
                                                   reload_s=reload_s,score_s=duration))

def driver(args):
    # No test file is read before the existing nine-model Git seal has been verified.
    seal=read(ROOT/'training-seal.json');assert seal['evaluation_code']==sha(ROOT/'evaluate.py')
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',MALLOC_ARENA_MAX='2')
    for n,r in seal['selections'].items():
        loc=ROOT/'working'/n
        for k,value in r['registered_source_sha'].items():assert sha(ROOT/k)==value
        assert sha(loc/'selected-ref.npz')==r['sparse_ref_sha256'] and sha(loc/'stats.npz')==r['statistics_sha256']
        for arm in ('table','full','off','ordinary'):
            args_sub=[sys.executable,str(Path(__file__).resolve()),'child','--data',str(args.data.resolve()),'--n',n,'--arm',arm]
            subprocess.run(args_sub,env=env,check=True)
        print('completed native and statistical scoring',n,flush=True)
    import numpy as np
    from stats import T
    boot=np.random.default_rng(71053).integers(512,size=(5000,512));rows={}
    for n,r in seal['selections'].items():
        loc=ROOT/'working'/n;st=read(loc/'table-stage.json');tbl=st['rows'];native={};reload={};tim={};cc={}
        for k in ('full','off','ordinary'):
            vals=read(loc/(k+'.native-stage.json'));reload[k]=vals.pop('reload_s');tim[k]=vals.pop('score_s')
            gap=float(np.max(np.abs(np.array(vals['test_blocks'])-tbl['compiled']['test_blocks'])))
            assert gap<.004;vals['max_test_block_table_error']=gap;native[k]=vals
        for k in ('bigram','trigram','pooled','off','ordinary'):
            d=np.asarray(native['full']['test_blocks'])-(tbl[k]['test_blocks'] if k in tbl else native[k]['test_blocks'])
            cc[k]={'full_minus_control':float(d.mean()),'fixed_block_iid_95':np.quantile(d[boot].mean(1),[.025,.975]).tolist()}
        rows[n]=dict(table=tbl,native=native,pairs=cc,test_lookup_coverage=st['coverage'],native_cold_reload_s=reload,validation_plus_test_forward_s=tim)
    assert abs(rows['172032']['native']['full']['test']-3.270030865445733)<1e-7
    save(ROOT/'results.json',dict(rows=rows,selections_sha256=sha(ROOT/'training-seal.json'),test_partition_sha=sha(args.data/'test.bytes'),
             official_validation_windows=st['validation_windows'],official_test_windows=st['test_windows'],
             official_validation_scored_targets=st['validation_windows']*T,official_test_scored_targets=st['test_windows']*T,
             panel_targets=512*T,aggregation='mean per 21-target block, base 2',memory_backing='one fresh process for each predeclared score',
             original_first_full_test_replay_error=abs(rows['172032']['native']['full']['test']-3.270030865445733)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('role',choices=('driver','child'));p.add_argument('--n');p.add_argument('--arm')
    p.add_argument('--data',type=Path,required=True);a=p.parse_args()
    os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
    if a.role=='driver':driver(a)
    else:
        r=read(ROOT/'training-seal.json')['selections'][a.n];loc=ROOT/'working'/a.n
        (score_table if a.arm=='table' else score_native)(a,r,loc)

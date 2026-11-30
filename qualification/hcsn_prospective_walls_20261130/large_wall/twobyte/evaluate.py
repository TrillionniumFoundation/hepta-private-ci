"""Score only after all exposures select, write and seal; compare native and n-gram models."""
import argparse
import gzip
import io
import json
import hashlib
import os
from pathlib import Path
from time import perf_counter
import numpy as np
import torch
from codec import ROOT, ordinary
from stats import BUDGETS,partition,panel,per_block,read,sha,summaries,addresses
from codec import native_metric as forward_metric
from study import Model
from train import save


def preflight():
    archive={}
    for budget in BUDGETS:
        d=ROOT/'working'/str(budget);q=read(d/'seal.json')
        assert q['targets']==budget and q['backward_calls']==0 and q['parameters']==9897792
        for name,val in q['registered_source_sha'].items():assert sha(ROOT/name)==val
        assert min(q['validation_candidates'],key=lambda v:v['validation_bpb'])==q['selected']
        assert int(min(q['bare_validation_candidates'],key=q['bare_validation_candidates'].get))==q['bare_selected_tau']
        assert sha(d/'stats.npz')==q['statistics_sha256'] and sha(d/'selected-ref.npz')==q['sparse_ref_sha256']
        for k,v in q['compressed'].items():assert sha(d/f'{k}.pt.gz')==v['sha']
        archive[str(budget)]=q
    record={'selections':archive,'all_sealed_before_test_read':True,'registered_protocol':sha(ROOT/'PROTOCOL.md'),
            'evaluation_code':sha(Path(__file__))}
    dest=ROOT/'training-seal.json'
    if dest.is_file():
        assert read(dest)==record
    else:save(dest,record)
    return archive


@torch.inference_mode()
def evaluate(data):
    pre=preflight();tables=ordinary(read(ROOT.parent/'tables.json'))
    valid=partition(data,'validation');test=partition(data,'test');vp=panel(valid);tp=panel(test)
    rng=np.random.default_rng(71053);boot=rng.integers(512,size=(5000,512))
    rows={}
    for budget,seal in pre.items():
        out={};d=ROOT/'working'/budget;refs=dict(np.load(d/'selected-ref.npz'))
        counts=np.load(d/'stats.npz')['counts'];arc=summaries(counts)
        def losses(blocks):
            return {kind:per_block(blocks,ref=refs,archive=arc,counts=counts,tau=seal['bare_selected_tau'],kind=kind)
                    for kind in ('compiled','pooled','bigram','trigram')}
        a=losses(vp);b=losses(tp);complete_val=losses(valid);complete_test=losses(test)
        for k in a:
            out[k]={'validation':float(a[k].mean()),'test':float(b[k].mean()),'full_validation':float(complete_val[k].mean()),
                    'full_test':float(complete_test[k].mean()),'test_blocks':b[k].tolist()}
        native={};loaded={};dscore={}
        for name in ('full','off','ordinary'):
            tic=perf_counter()
            with gzip.open(d/f'{name}.pt.gz','rb') as fp:payload=fp.read()
            assert hashlib.sha256(payload).hexdigest()==seal['models'][name]['sha256']
            m=Model(name,tables);m.load_state_dict(torch.load(io.BytesIO(payload),weights_only=True,map_location='cpu'))
            loaded[name]=perf_counter()-tic
            tic=perf_counter();nv=forward_metric(m,vp);nt=forward_metric(m,tp);dscore[name]=perf_counter()-tic
            assert abs(nv['bpb']-seal['models'][name]['validation_native_bpb'])<1e-7
            diff=float(np.max(np.abs(np.array(nt['per_block_bpb'])-b['compiled'])))
            assert diff<.004,(name,diff)
            native[name]=dict(validation=nv['bpb'],test=nt['bpb'],max_test_block_table_error=diff,test_blocks=nt['per_block_bpb'])
            del m,payload
        contrasts={}
        for k in ('bigram','trigram','pooled','off','ordinary'):
            difference=np.array(native['full']['test_blocks'])-(b[k] if k in b else np.asarray(native[k]['test_blocks']))
            contrasts[k]={'full_minus_control':float(difference.mean()),'fixed_block_iid_95':np.quantile(difference[boot].mean(1),[.025,.975]).tolist()}
        # Fraction of actual token positions with a selected joint history, including window starts as unmatched.
        pp,cc,yy=addresses(tp);mask=np.isin(pp*256+cc,refs['pair_ids'])
        rows[budget]=dict(table=out,native=native,pairs=contrasts,test_lookup_coverage=float(mask.mean()),
                          native_cold_reload_s=loaded,validation_plus_test_forward_s=dscore)
        print(budget,'test f,bg,tg',native['full']['test'],out['bigram']['test'],out['trigram']['test'],flush=True)
        del counts,arc,complete_val,complete_test
    save(ROOT/'results.json',dict(rows=rows,selections_sha256=sha(ROOT/'training-seal.json'),test_partition_sha=sha(data/'test.bytes'),
             official_validation_windows=len(valid),official_test_windows=len(test),official_validation_scored_targets=len(valid)*21,
             official_test_scored_targets=len(test)*21,panel_targets=512*21,aggregation='mean per 21-target official non-overlapping block, base2'))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--seal-only',action='store_true');a=p.parse_args()
    os.sched_setaffinity(0,{max(os.sched_getaffinity(0))});torch.set_num_threads(1);preflight() if a.seal_only else evaluate(a.data)

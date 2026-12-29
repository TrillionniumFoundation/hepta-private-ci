"""Check the original Rust summary, source identities and every externally captured forecast transition."""
from pathlib import Path
import argparse
import json
import re
import tempfile

from hostbundle import OUT,RUST_CASE,BASE,COLD,generate,need,sha,index_id,blob_id,read
from job import apply_delta
from normalize import SIZES,evidence,Q


def source(early=None):
    tree,patch,extra=generate()
    need(tree==json.loads((OUT/'TREE.json').read_bytes()) and extra==(OUT/'EXTRA.patch').read_text(),'source')
    if early:
        old=json.loads((COLD/'TREE.json').read_bytes())
        copies={}
        for k,v in tree['files'].items():
            if v['main']:
                copies[k]=read(early/k,BASE[k]).encode()
        for deltas in [[patch],[(COLD/'COMMON.patch').read_bytes(),extra.encode()]]:
            with tempfile.TemporaryDirectory() as tmp:
                work=Path(tmp)
                for k,data in copies.items():
                    f=work/k
                    f.parent.mkdir(parents=True,exist_ok=True)
                    f.write_bytes(data)
                for item in deltas:
                    apply_delta(work,item)
                files={str(p.relative_to(work)) for p in work.rglob('*.rs')}
                need(files==set(tree['files']),'materialized files')
                for k,record in tree['files'].items():
                    data=(work/k).read_bytes()
                    need(blob_id(data)==record['tree'] and sha(data)==record['sha256'],k)
    return tree


def verify(row,tree,stream,raw_pins):
    cold=json.loads((COLD.parent/'COLD.json').read_bytes())
    for field in ['base_index','main','robust','lock','command','status','source_manifest','rust',
                  'production','activation','workspace_tests','temporary_tree_removed']:
        need(row[field]==cold[field],field)
    need(row['tree_count']==tree['tree_files']==180 and row['tree_index']==tree['index_sha256']
         and row['patch']==tree['patch_sha256'],'qualified bytes')
    need(row['passed']==1 and row['failed']==row['ignored']==row['measured']==0 and row['filtered']==332
         and row['skip_names']==[] and row['counts']=={'cell_journal':1},'status')
    need(row['all_names_sha256']==index_id([[RUST_CASE,'ok']]) and row['new_and_related']==[RUST_CASE],'test case')
    d=row['diagnostics']
    need(d['listed']==333 and d['temporary_home'] and not d['persistence_qualification']
         and d['build_medium'] not in ('tmpfs','devtmpfs','ramfs') and d['actual_forwards_in_consumer']==0,'scope')
    need(d['exact_name']==RUST_CASE and d['test_args']==cold['diagnostics']['test_args']+['--exact',RUST_CASE],
         'test command')
    run=d['exact']
    need(run['started']==1 and run['returncode']==0 and run['tmpfs'] and run['temporary_cases_removed']
         and not run['stop'] and run['nested_count']==0,'Rust exit')
    stored=d['observed']
    need(stored['input_bytes_sha256']==sha(stream),'carried input')
    rows=json.loads(stream)
    need(len(rows)==len(stored['records'])==len(raw_pins),'model count')
    verified={}
    for rec,src in zip(stored['records'],rows,strict=True):
        need(rec['size']==src['size'] and rec['size'] in raw_pins,'size')
        prior='0'*64
        boundary=src['generations'][0]['start_state']
        elapsed=[]
        active=[]
        for k,(actual,observed) in enumerate(zip(rec['generations'],src['generations'],strict=True),1):
            need(actual['generation']==observed['generation']==k,'generation stamp')
            for key in ['runtime','encoder','manifest']:
                need(actual[key]==observed[key+'_sha256'],key)
            need(actual['weights']==observed['weights_sha256']
                 and actual['heads']==observed['seven_heads_sha256'],'full weight identity')
            need(actual['parent']==prior and actual['start']==boundary==observed['start_state'],'frame link')
            need(actual['fresh']==actual['replayed']==actual['readback']==14
                 and actual['new_kernel_state'] and actual['real_forwards_in_consumer']==0
                 and actual['cross_open_rejected']==(k==2),'consumer counts')
            need(len(actual['checkpoints'])==len(set(actual['checkpoints']))==7,'partition state')
            for value in [actual['journal_witness'],actual['model_outputs'],*actual['checkpoints']]:
                need(re.fullmatch('[0-9a-f]{64}',value) and value!='0'*64,'nonempty event')
            for step in observed['steps']:
                need(step['before']==boundary,'ordered frames')
                boundary=step['after']
                elapsed.append(step['latency_micros'])
            scores=observed['steps'][-1]['scores_q24']
            forecast=[2*i-Q for i in scores[8:12]]+scores[4:8]
            need(actual['final_forecast']==forecast and actual['end']==boundary,'end')
            prior=actual['journal_witness']
            active.append(actual)
        need(len(active)==2 and active[0]['final_forecast']==src['generations'][1]['steps'][0]['prediction_q24'],
             'lagged PRED')
        need(not set(active[0]['checkpoints']).intersection(active[1]['checkpoints']),'new identities')
        verified[rec['size']]=dict(raw=raw_pins[rec['size']],physical_records=len(elapsed),
                                   model_forward_and_readout_micros=sum(elapsed),partitions=7,
                                   fresh=28,replay=28,shared_readback=28,wrong_binding_rejections=56,
                                   operation_drift_rejections=56,wrong_tree_rejections=2)
    return dict(models=verified,full_index=tree['index_sha256'],normalized=sha(stream),network_calls_by_test=0,
                tmpfs=True,production=False,claimed_improvement=False)


def assess(repo,early=None):
    tree=source(early)
    stream,pins=evidence(repo,SIZES)
    raw=(OUT/'stdout.log').read_text()
    receipt=json.loads((OUT/'HOST.json').read_bytes())
    need(raw.count('RESULT ')==1 and receipt==json.loads(raw.split('RESULT ')[1]),'Rust summary')
    jobs=json.loads((OUT/'JOBS.json').read_bytes())
    need(jobs['3']['input']==sha(stream) and jobs['3']['sources']==pins,'full inputs')
    summary=verify(receipt,tree,stream,pins)
    pilot_text=(OUT/'PILOT.log').read_text()
    need(pilot_text.count('RESULT ')==1,'pilot output')
    pilot=json.loads(pilot_text.split('RESULT ')[1])
    pilot_data,pilot_pins=evidence(repo,SIZES[:2])
    need(jobs['2']['input']==sha(pilot_data) and jobs['2']['sources']==pilot_pins,'pilot inputs')
    verify(pilot,tree,pilot_data,pilot_pins)
    need(pilot['diagnostics']['all_listed']==receipt['diagnostics']['all_listed'],'same lib tests')
    a=pilot['diagnostics']['observed']['records']
    b=receipt['diagnostics']['observed']['records'][:2]
    need(a==b,'repeatability')
    summary.update(prefix_repeat_models=list(pilot_pins),same_records_reloaded=True)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('--early-codex-rs',type=Path)
    a=parser.parse_args()
    print(json.dumps(assess(a.repo,a.early_codex_rs),indent=2))

"""Bind each abrupt owner exit to the actual model batch, HIA reply, journal and saved receipt."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cold_job import CASES,job,need,sha,OUT,install,package,PREVIOUS
import check_owner as owner
from check_owner import parent,read

INDEX={'SMALL':'6ce0cd42604c959a0818a348c6e5e95a672a811954b97596a7d326b8eed41659',
       'HALF':'258da202d18d4095a616ca172e68eab1980e82a07f742be2b6b4e443b39f1031',
       'ONE':'258da202d18d4095a616ca172e68eab1980e82a07f742be2b6b4e443b39f1031'}


def digest(value):
    need(re.fullmatch('[0-9a-f]{64}',value) and value!=parent.ZERO,'digest')
    return value


def receipt_for(request,plan,row,start):
    """Re-encode the V1 typed receipt around its admitted Rust request digest."""
    def blob(data):
        return sha256(data).digest()

    def vector(x):
        return struct.pack('>Q'+str(len(x))+'q',len(x),*x)

    model=('hcsn-renewal-'+plan['size']).encode()
    weights,heads=map(bytes.fromhex,plan['ids'][1])
    worker=bytes.fromhex(plan['worker'])
    manifest=blob(b'online-numerical-test'+weights+heads+bytes.fromhex(start)+worker)
    runtime=blob(b'hepta.inference.neuron-runtime-tuple.v1'+struct.pack('>I',len(model))+model+
                 manifest+weights+blob(b'panel.32.no-tokenizer')+blob(b'panel.input.v1.Q24')+
                 blob(b'q24.rne.head.trunc')+worker+blob(b'archive.linux.cpu.numpy'))
    costs=struct.pack('>QQQQB',row['observed_memory_bytes'],row['process_peak_bytes'],0,
                      row['latency_micros'],0)
    output=blob(b'hepta.inference.neuron-feature-output.v1'+runtime+bytes.fromhex(plan['encoder'])+
                heads+vector(row['scores_q24'][:8])+vector(row['prediction_q24'])+costs)
    return sha(b'hepta.inference.neuron-feature-receipt.v1'+bytes.fromhex(request)+runtime+output+b'\0')


class Exits:
    keys=('cold',)

    @staticmethod
    def validate(obs,plan,reference,n,result):
        offset=n+2
        ref=reference[offset]
        need(ref['generation']==2 and ref['index']==3,'generation position')
        row=dict(index=3,input_q24=plan['inputs'][offset],
                 **{k:ref[k] for k in ['prediction_q24','scores_q24','before','after']},
                 **{k:obs[k][offset] for k in ['latency_micros','observed_memory_bytes','process_peak_bytes']})
        keys=set()
        for i,(item,vm) in enumerate(zip(obs['cold'],obs['vm'][2:],strict=True),1):
            saved=item['saved']
            evidence=item['evidence']
            expected=['missing','partial','altered','input']+(['different_scope'] if i==2 else [])
            expected_tag='exit' if i==1 and obs['size']=='0.1B' else 'projection'
            need(item['step']==vm['step']==3 and item['part']==vm['part']==i and item['code']==73,
                 'owner exit identity')
            need(item['failures']==expected and item['reads']==len(expected) and item['rechecked']==i+1,
                 'negative readbacks')
            need(saved['row']==row and set(saved)=={'row','request','receipt'},'model batch')
            want=receipt_for(saved['request'],plan,row,reference[n]['before'])
            need(want==saved['receipt'],'independent CPU receipt')
            need(sha(job.canonical(saved))==evidence['record'],'durable receipt contents')
            need(evidence['tag']==expected_tag and digest(evidence['anchor'])==vm['before']
                 and digest(item['before'])!=vm['before'],'pending continuity')
            if i==2:
                need(item['before']==obs['vm'][2]['after'],'previous commit')
            keys.update(digest(saved[k]) for k in ['request','receipt'])
        need(len(keys)==4,'distinct scoped requests and receipts')
        result.update(owner_exits=2,recovered_from_files=2,negative_readbacks=9,
                      scalar_calls_after_restart=40,source_record=sha(job.canonical(row)))
        return ((3,1),(3,2))


def analyze(repo,label,meta):
    prior=read(owner.OUT/f'{label}_TREE.json')
    tree=read(OUT/f'{label}_TREE.json')
    need(tree['parent_owner']==prior['index_sha256']==PREVIOUS[label] and set(prior['files'])==set(tree['files'])
         and {k for k,v in prior['files'].items() if v!=tree['files'][k]}=={job.LIVE},'owner harness only')
    with patch.object(owner,'OUT',OUT),patch.object(owner,'INDEX',INDEX):
        result,data=owner.analyze(repo,label,meta,supplement=Exits)
    return result,data


def verify(repo,old=None,later=None,assets=None,library=None):
    manifest=read(OUT/'JOBS.json')
    need(set(manifest)==set(CASES),'job set')
    results={}
    payload=b''
    for label,size in CASES.items():
        if any(x is not None for x in (old,later,assets,library)):
            need(old and later and (bool(assets)==bool(library)),'roots')
            if assets:
                tree,fact,_=package(repo,old,later,assets,library,size)
                need(fact==manifest[label],'script')
            else:
                tree=install(repo,old,later,size)[2]
            need(tree==read(OUT/f'{label}_TREE.json'),'source')
        results[label],data=analyze(repo,label,manifest[label])
        payload+=data
    need(payload==(parent.OUT/'ABI.jsonl').read_bytes(),'same physical ABI')
    total={k:sum(r[k] for r in results.values()) for k in
        ('forwards','commits','readbacks','replays','vm_decisions','vm_lanes','vm_exits',
         'altered_frames','owner_recoveries','reopened_batches','owner_exits','recovered_from_files',
         'negative_readbacks','scalar_calls_after_restart')}
    for k in ('decision_calls','parent_calls','retry_calls','calls'):
        total[k]=sum(r['native'][k] for r in results.values())
    return dict(runs=results,total=total,abi_sha256=sha(payload),owner_exit=True,
                vm_in_same_process=False,worker_restart=False,file_backed_read_port=True,
                power_loss=False,production=False,trained=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library),indent=2))

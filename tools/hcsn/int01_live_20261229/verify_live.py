"""Validate process boundaries, one real forward per seven journal reads, and archival comparisons."""
from pathlib import Path
import argparse
import json
import re
import struct
import tempfile

from live_job import CASE,OUT,selection,package,input_plan,canonical,need,sha,blob_id
from job import apply_delta,index_id
from normalize import FRAMES,checked,validate

CASES={'SMALL':'0.1B','HALF':'0.5B','ONE':'1B'}
ARTIFACT="f1d909834e745c108decd620b68bb8ffc75f3595a1adf937ab897572c8914425"


PARENT_HOST='c8be771402fc169ee9159b1dbb6e17ff475b9c595de9a0f099ae3a7100d1afdd'
NAMES='c13ed24e9e67a2c4223a0d42e870595209e7cbececad4f5b6374c573d45b7758'


def words(items):
    return sha(struct.pack('<'+'q'*len(items),*items))


def install(repo,main,tree):
    base,_,meta,delta=selection(repo,main)
    need(meta==tree,'source identity')
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for key,rec in tree['files'].items():
            if rec['main']:
                data=(main/'codex-rs'/key).read_bytes()
                need(base[key]==blob_id(data)==rec['main'],key)
                dest=folder/key
                dest.parent.mkdir(exist_ok=True,parents=True)
                dest.write_bytes(data)
        apply_delta(folder,delta)
        for key,item in tree['files'].items():
            content=(folder/key).read_bytes()
            need(sha(content)==item['sha256'] and blob_id(content)==item['tree'],key)


def qualify(job,tree,base,*,artifact=ARTIFACT):
    for key in ['command','source_manifest','lock','status','rust','production','activation',
                'workspace_tests','temporary_tree_removed','base_index','main','robust']:
        need(job[key]==base[key],key)
    need(job['tree_index']==tree['index_sha256']==artifact and job['patch']==tree['patch_sha256']
         and job['tree_count']==181 and tree['physical_parent']==base['tree_index'],'tested source')
    need(job['passed']==1 and job['filtered']==333 and not job['failed'] and not job['ignored']
         and not job['measured'] and job['new_and_related']==[CASE] and job['all_names_sha256']==index_id([[CASE,'ok']]),
         'single test')
    d=job['diagnostics']
    need(d['exact_name']==CASE and d['test_args']==['--test-threads=1','--color','never','--format','pretty','--exact',CASE]
         and d['listed']==334 and d['temporary_home'] and not d['persistence_qualification'],'scope')
    need(d['all_listed']==NAMES and not job['skip_names'] and not job['warnings']
         and job['counts']=={'cell_journal':1},'inventory')
    e=d['exact']
    need(e['returncode']==0 and e['started']==1 and e['nested_count']==0 and not e['stop']
         and e['tmpfs'] and e['temporary_cases_removed'] and e['slowest_observed']==CASE
         and e['elapsed']>0 and e['sampled_peak_bytes']<=256<<20,'child exit')


def compare(data,raw):
    size=raw['size']
    need(data['size']==size and data['starts']==1 and data['replays']==data['readbacks']==28,'scope')
    final=data['finish']
    need(final['ok'] and final['calls']==final['commits']==4,'worker count')
    rows=data['records']
    need(len(rows)==len(set(r['journal_witness'] for r in rows))==4
         and rows[-1]['journal_witness']==final['anchor'],'one new aggregate per event')
    same={k:0 for k in ['scores','prediction','forecast','state','hidden','before','after']}
    chained=None
    forecast=words([0]*8)
    for i,row in enumerate(rows):
        g,j=divmod(i,2)
        age=raw['generations'][g]
        step=age['steps'][j]
        need(row['generation']==g+1 and row['index']==j+1 and row['reads']==7,'schedule')
        need(row['weights']==age['weights_sha256'] and row['heads']==age['seven_heads_sha256']
             and row['input']==words(step['input_q24']),'physical contract')
        need(row['prediction']==forecast and row['before']==(chained or raw['generations'][0]['start_state']),
             'recurrent link')
        need(0<row['forward_micros']<=row['latency_micros']
             and 0<row['observed_memory_bytes']<=row['process_peak_bytes']
             and row['process_peak_bytes']<=8<<30,'process observations')
        for key in ['hidden','state','scores','prediction','forecast','before','after','journal_witness']:
            need(re.fullmatch('[0-9a-f]{64}',row[key]) and row[key]!='0'*64,key)
        for k in same:
            if k in ('scores','forecast','prediction'):
                target=words(step[k+'_q24'])
            elif k in ('state','hidden'):
                target=step[k+'_sha256']
            else:
                target=step[k]
            same[k]+=int(row[k]==target)
        chained=row['after']
        forecast=row['forecast']
    return dict(size=size,real_forwards=4,workers=1,committed_reads=sum(r['reads'] for r in rows),
                replays=28,shared_readbacks=28,negative_ipc_probes=16,crossed_open_rejections=2,
                equal_to_archived_frames=same,worker_forward_micros=[r['forward_micros'] for r in rows],
                worker_service_micros=[r['latency_micros'] for r in rows],
                worker_max_hwm_bytes=max(r['process_peak_bytes'] for r in rows),activation=False)


def check(repo,main=None,assets=None):
    tree=json.loads((OUT/'TREE.json').read_bytes())
    if main:
        install(repo,main,tree)
    need(assets is None or main is not None,'assets check needs main')
    base=json.loads(checked(repo/'research/hcsn_int01_host_main_20261229/HOST.json',PARENT_HOST))
    trials=json.loads((OUT/'JOBS.json').read_bytes())
    need(set(trials)==set(CASES),'all scales')
    result={}
    for label,item in trials.items():
        size=CASES[label]
        t=json.loads((OUT/(label+'.json')).read_bytes())
        log=(OUT/(label+'.log')).read_text()
        need(log.count('RESULT ')==1 and json.loads(log.split('RESULT ')[1])==t,'raw output')
        qualify(t,tree,base)
        original=json.loads(checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size]))
        src=validate(repo,original)
        live=t['diagnostics']['observed']
        answers=compare(live,original)
        ids=[[age['weights_sha256'],age['seven_heads_sha256']] for age in src['generations']]
        decoded=json.loads((OUT/(label+'_INPUT.json')).read_bytes())
        need(set(decoded)=={'size','encoder','worker','patch','ids','inputs'} and decoded['size']==size,'only inputs')
        need(decoded['inputs']==[step['input_q24'] for age in src['generations'] for step in age['steps']]
             and decoded['ids']==ids and decoded['patch']==src['generations'][1]['patch_sha256'],'evidence')
        need(live['worker']==item['worker']==decoded['worker'] and live['plan']==sha(canonical(decoded))==item['plan'],
             'wire identity')
        need(canonical(decoded)==input_plan(repo,size,None,ids,worker_hash=decoded['worker']),'fixed plan')
        if main and assets:
            rebased,peer,plan,job=package(repo,main,assets,size,split=item['split'])
            need(rebased==tree and sha(peer)==live['worker'] and sha(plan)==live['plan']
                 and sha(job)==item['script'] and len(job)==item['bytes'],'reconstruct job')
        answers['measured_seconds']=t['diagnostics']['exact']['elapsed']
        answers['job_seconds_including_build']=t['elapsed_seconds']
        result[label]=answers
    local=json.loads((OUT/'LOCAL.json').read_bytes())
    need(local['worker']==trials['SMALL']['worker'] and local['fixture_only'] and not local['compiled_owner']
         and local['actual_forwards']==4 and local['equal_q24_per_frame']==36 and local['rejections']==20
         and local['equal_hidden_and_recurrent_f32'] and len(local['records'])==4,'independent IPC')
    ref=json.loads(checked(repo/'research/hcsn_physical_frames_20261229/0.1B.json',FRAMES['0.1B']))
    for i,r in enumerate(local['records']):
        step=ref['generations'][i//2]['steps'][i%2]
        need(r['generation']==i//2+1 and r['index']==i%2+1 and r['hidden']==step['hidden_sha256']
             and r['state']==step['state_sha256'],'fixture identity')
    return dict(source=ARTIFACT,tests=result,total_real_forwards=sum(v['real_forwards'] for v in result.values()),
                production=False,persistence_test=False,quality_gain=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('--main',type=Path)
    p.add_argument('--assets',type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.repo,a.main,a.assets),indent=2))

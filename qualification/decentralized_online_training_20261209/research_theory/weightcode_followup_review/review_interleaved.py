#!/usr/bin/env python3
"""Independent arithmetic/identity review of already completed ABBAABBA.

Reads immutable original JSON and reference source/delta bytes only. Does not
import the timing producer or any model implementation; no program is replayed.
"""
import argparse
from decimal import Decimal as D, getcontext
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
TIMING=ROOT/'weightcode_interleaved_timing'
ORDER=tuple('ABBAABBA')
PROGRAMS={'A':'b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320',
          'B':'c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8'}
RESULT_SHA='500d670c76122de5bb3dd918664c75a3d802dc8fdbdcb8f407556b3c930f6997'
DELTA_SHA='8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005'
CHILD_SHA='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
getcontext().prec=80


def sha(raw):return hashlib.sha256(raw).hexdigest()


def load(path):return json.loads(Path(path).read_bytes(),parse_float=D)


def counts(raw):
    pairs=[line.split() for line in raw.splitlines()]
    assert all(len(p)==2 for p in pairs)
    assert len({p[0] for p in pairs})==len(pairs)
    return {k:int(v) for k,v in pairs}


def close(a,b,tolerance='1e-12'):assert abs(D(a)-D(b))<=D(tolerance),(a,b)


def serial(value):
    if isinstance(value,D):return str(value)
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [serial(x) for x in value]
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();out=a.out.absolute();out.mkdir(parents=True,exist_ok=False)
    watched={}
    def read(path):
        path=Path(path);raw=path.read_bytes();watched[str(path)]=raw
        return json.loads(raw,parse_float=D)
    result=read(TIMING/'originals/RESULT.json')
    assert sha(watched[str(TIMING/'originals/RESULT.json')])==RESULT_SHA
    rb=read(TIMING/'RESULT_READBACK.json');assert rb['sha256']==RESULT_SHA and rb['bytes']==244386
    small=read(TIMING/'SMALL_ORIGINALS_READBACK.json')
    assert len(small['files'])==16 and small['all_exact_sha256_verified'] is True
    expected={f'run_{i:02d}_{label}/{name}' for i,label in enumerate(ORDER,1)
              for name in ('UPDATE_RECORD.json','OBSERVATION.json')}
    assert {r['relative_path'] for r in small['files']}==expected
    for rec in small['files']:
        path=TIMING/'originals'/rec['relative_path'];raw=path.read_bytes()
        assert len(raw)==rec['size'] and sha(raw)==rec['sha256'] and rec['eof'] is True
    preparation=read(TIMING/'PREPARATION_MANIFEST.json')
    for name in ('run_interleaved.py','PROTOCOL.zh-CN.md','PROPOSED_COMMAND.json'):
        raw=(TIMING/name).read_bytes();watched[str(TIMING/name)]=raw
        assert len(raw)==preparation['source_files'][name]['bytes']
        assert sha(raw)==preparation['source_files'][name]['sha256']
    assert result['launcher_sha256']==preparation['source_files']['run_interleaved.py']['sha256']
    pins=read(ROOT/'weightcode_optimization/REPLAY_INPUT_PINS.json')
    assert sha(watched[str(ROOT/'weightcode_optimization/REPLAY_INPUT_PINS.json')])==result['pins_sha256']
    assert result['source_identity']['commit']==pins['source_commit']
    assert result['source_identity']['tree']==pins['source_tree']
    assert set(result['source_identity']['files'])==set(pins['source_files'])
    locally_rehashed_source_files=0
    for name,rec in pins['source_files'].items():
        actual=result['source_identity']['files'][name]
        assert actual['git_blob_sha1']==rec['git_blob_sha1']
        if 'sha256' in rec:assert actual['sha256']==rec['sha256'] and actual['bytes']==rec['bytes']
        path=ROOT/'weightcode-source'/name
        if path.is_file():
            raw=path.read_bytes()
            assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==rec['git_blob_sha1']
            assert actual['bytes']==len(raw) and actual['sha256']==sha(raw)
            locally_rehashed_source_files+=1
    assert set(result['hf_identity'])==set(pins['hf_files'])|{'SHA256SUMS'}
    for name,rec in pins['hf_files'].items():assert result['hf_identity'][name]==rec
    assert result['hf_identity']['SHA256SUMS']['sha256']==pins['hf_sha256sums_sha256']
    programs={'A':ROOT/'weightcode_optimization/candidate_v1/UPSTREAM_PROGRAM.py',
              'B':ROOT/'weightcode_optimization/candidate_v1/centroid_floor_no_diagnostics.py'}
    for label,path in programs.items():
        raw=path.read_bytes();watched[str(path)]=raw;assert sha(raw)==PROGRAMS[label]
    original_path=ROOT/'circuit_audit/weightcode_preparation/official/originals/OFFICIAL_PROGRAM_RUN_RECORD.json'
    original=read(original_path);assert sha(watched[str(original_path)])==result['original_record_sha256']
    original_inputs={k:v for k,v in original['inputs_sha256'].items() if k!=original['program_file']}
    original_delta=ROOT/'circuit_audit/weightcode_preparation/official/originals/runs/20261209T104907.371236Z/replay/run/out/deltas.npz'
    delta_raw=original_delta.read_bytes();watched[str(original_delta)]=delta_raw
    assert sha(delta_raw)==DELTA_SHA==result['original_delta_sha256']
    assert result['order']==list(ORDER) and len(result['runs'])==8
    assert result['complete'] is True and result['failure'] is None and not result['post_guard_failures']
    assert result['run_update_calls']==8 and result['program_wall_s']==300 and result['required_outer_timeout_s']==3600
    assert all(result[k]==0 for k in ('test_readout_calls','llm_calls','new_semantic_samples'))
    assert result['automatic_retry'] is False and result['unattempted_positions']==[]
    assert result['sandbox']==original['sandbox']
    observations=[];previous=None
    for position,label in enumerate(ORDER,1):
        folder=TIMING/'originals'/f'run_{position:02d}_{label}'
        u=read(folder/'UPDATE_RECORD.json');o=read(folder/'OBSERVATION.json')
        assert o==result['runs'][position-1]
        assert o['position']==position and o['program']==label
        assert u['program_sha256']==o['program_sha256']==PROGRAMS[label]
        assert u['inputs_sha256']==o['prechecked_inputs']
        assert u['inputs_sha256'][u['program_file']]==PROGRAMS[label]
        assert {k:v for k,v in u['inputs_sha256'].items() if k!=u['program_file']}==original_inputs
        assert u['sandbox']==original['sandbox'] and u['wall_s']==300 and u['clock']==original['clock']
        assert u['run']['status']=='ok' and u['run']['exit_code']==0 and u['run']['result']['status']=='ok'
        assert u['run']['result']['update_s']==o['driver_update_s']
        assert u['run']['duration_s']==o['program_process_wall_s']==u['shown']['duration_s']
        assert u['deltas_sha256']==o['delta_npz_sha256']==DELTA_SHA
        assert u['tensors']==original['tensors']==u['run']['result']['keys']
        assert o['passed'] is True and o['attempts']==1 and o['replacements']==0
        assert o['complete_child_bytes_equal'] is True and o['delta_tensor_bytes_equal_original'] is True
        assert o['child_canonical_sha256']==o['child_summary']['child_sha256']==CHILD_SHA
        assert o['child_summary']==result['runs'][0]['child_summary']
        tensor=o['child_summary']['per_tensor']
        assert sum(x['changed'] for x in tensor.values())==o['child_summary']['n_changed']==257
        assert sum(x['size'] for x in tensor.values())==o['child_summary']['n_params']==803975
        assert {k:v['changed'] for k,v in tensor.items() if v['changed']}=={'tok_emb.weight':128,'head.weight':128,'head.bias':1}
        before,after=counts(o['timing']['cpu_stat_before']),counts(o['timing']['cpu_stat_after'])
        assert all(after[k]>=before[k] for k in ('usage_usec','user_usec','system_usec'))
        if previous is not None:assert before['usage_usec']>=previous['usage_usec']
        previous=after
        delta={k:after[k]-before[k] for k in ('usage_usec','user_usec','system_usec')}
        seconds={k.replace('_usec','_seconds'):D(v)/1_000_000 for k,v in delta.items()}
        assert seconds==o['timing']['cgroup_cpu_seconds']
        assert o['timing']['rusage_is_not_assumed_to_cover_all_descendants'] is True
        assert 0<o['driver_update_s']<=o['program_process_wall_s']<=o['timing']['run_update_wall_seconds']<300
        observations.append({'position':position,'program':label,'driver_update_seconds':o['driver_update_s'],
            'program_process_wall_seconds':o['program_process_wall_s'],
            'run_update_wall_seconds':o['timing']['run_update_wall_seconds'],
            'cpu_before_microseconds':{k:before[k] for k in delta},'cpu_after_microseconds':{k:after[k] for k in delta},
            'cpu_delta_microseconds':delta,'run_update_cgroup_cpu_seconds':seconds['usage_seconds'],
            'reported_child_identity_metadata_matches':True,'new_execution_raw_delta_independently_read':False,
            'load_before':o['load_before'],'load_after':o['load_after']})
    keys=('driver_update_seconds','run_update_wall_seconds','run_update_cgroup_cpu_seconds')
    pairs=[]
    for offset in (0,2,4,6):
        group=observations[offset:offset+2];aa=next(r for r in group if r['program']=='A');bb=next(r for r in group if r['program']=='B')
        row={'positions':[offset+1,offset+2],'A_position':aa['position'],'B_position':bb['position']}
        reported=result['paired_analysis']['pairs'][offset//2]
        assert all(row[k]==reported[k] for k in row)
        for key in keys:
            av,bv=D(aa[key]),D(bb[key]);row[key]={'A':av,'B':bv,'A_over_B':av/bv,'A_minus_B':av-bv}
            for field,value in row[key].items():close(reported[key][field],value)
        pairs.append(row)
    geometric={}
    for key in keys:
        product=D(1)
        for row in pairs:product*=row[key]['A_over_B']
        gm=product.sqrt().sqrt();close(result['paired_analysis']['geometric_mean_A_over_B'][key],gm,'1e-14')
        geometric[key]={'A_over_B':gm,'B_relative_reduction_percent':100*(1-1/gm)}
    assert all(row[key]['A_over_B']>1 for row in pairs for key in keys)
    top_before,top_after=counts(result['cgroup_before']['cpu.stat']),counts(result['cgroup_after']['cpu.stat'])
    for k in ('cpu.max','memory.max','path'):assert result['cgroup_before'][k]==result['cgroup_after'][k]
    assert result['cgroup_after']['cpu.max']=='400000 100000' and result['cgroup_after']['memory.max']=='8589934592'
    total_cpu=top_after['usage_usec']-top_before['usage_usec']
    measured_cpu=sum(row['cpu_delta_microseconds']['usage_usec'] for row in observations)
    assert total_cpu>=measured_cpu and result['outer_launcher_wall_s']<3600
    receipt=read(TIMING/'ACTUAL_TERMINAL_RECEIPT.json')
    terminal=json.loads(next(x['text'] for x in receipt['content'] if x['type']=='text'))
    assert terminal['state']=='succeeded' and terminal['exit_code']==0 and terminal['terminal_publication_confirmed'] is True
    assert terminal['job_id'] in result['cgroup_after']['path'] and not terminal['timed_out']
    candidate_path=ROOT/'circuit_audit/weightcode_preparation/candidate/evidence_originals/candidate_v1_once_001/CANDIDATE_RESULT.json'
    old_candidate=read(candidate_path)
    # Preserve the previously verified single-run comparison from actual raw records.
    old_original=D(original['run']['result']['update_s'])
    old_b=D('151.1566130979918')
    assert sha(watched[str(candidate_path)])=='ab6b0fdb4e4bd6bef7316021ba3f1940037de877e02a3262ad8c407a54b335c6'
    assert str(old_b) in watched[str(candidate_path)].decode()
    for path,raw in watched.items():assert Path(path).read_bytes()==raw
    review={'schema':'weightcode-completed-interleaved-independent-review-v1',
        'reviewer_sha256':sha(Path(__file__).read_bytes()),'original_result_sha256':RESULT_SHA,
        'original_json_files_fully_verified':17,'source_raw_files_locally_rehashed':locally_rehashed_source_files,
        'full_source_manifest_entries_matched_to_original_pins':len(pins['source_files']),
        'reported_hf_input_manifest_entries_verified':len(result['hf_identity']),
        'original_single_delta_raw_sha256':sha(delta_raw),'eight_new_raw_delta_files_locally_read':0,
        'eight_run_update_and_observation_metadata_consistent':True,'all_local_watched_bytes_unchanged':True,
        'observations':observations,'fixed_adjacent_pairs':pairs,'geometric_means_decimal80':geometric,
        'whole_series_cgroup_usage_microseconds':total_cpu,'sum_timed_intervals_usage_microseconds':measured_cpu,
        'outside_timed_intervals_usage_microseconds':total_cpu-measured_cpu,
        'prior_single_run_preserved':{'A_update_seconds':old_original,'B_update_seconds':old_b,
            'B_minus_A_seconds':old_b-old_original,'B_over_A':old_b/old_original},
        'scope':{'independent_task_samples':0,'predeclared_adjacent_pairs':4,'same_known_workload_repeats':True,
            'bp_comparison':False,'general_speedup_or_population_significance_claim':False,
            'full_new_raw_delta_or_child_reconstruction_independently_verified_here':False,
            'producer_performed_full_child_comparison_reported':True},
        'new_program_replays':0,'new_model_calls':0,'new_test_readouts':0,
        'input_file_sha256':{str(Path(path).relative_to(ROOT)):sha(raw) for path,raw in watched.items()}}
    with (out/'INTERLEAVED_INDEPENDENT_REVIEW.json').open('x') as f:
        json.dump(serial(review),f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
    print(json.dumps(serial({k:review[k] for k in ('original_result_sha256','geometric_means_decimal80','prior_single_run_preserved','scope')}),indent=2))


if __name__=='__main__':main()

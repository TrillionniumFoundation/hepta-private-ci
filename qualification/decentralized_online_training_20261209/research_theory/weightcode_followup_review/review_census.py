#!/usr/bin/env python3
"""Read-only independent review of the completed fixed 20,910-command census.

Reconstructs the declared public grammar/labels and, when supplied, reads only
already saved argmax chunks. No model or producer metric function is imported.
Failure grouping is post-result diagnosis, not a newly frozen efficacy test.
"""
import argparse
from collections import Counter,defaultdict
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
CENSUS=ROOT/'weightcode_census'
REPORT_SHA='955b63ed81c17db435a4e6cdd2287c39850769cdf989166558ae293c74d5b859'
PARENT='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
CHILD='6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0'
NAMES=('I_WALK','I_LOOK','I_RUN','I_JUMP','I_TURN_LEFT','I_TURN_RIGHT','END')
VERBS=('walk','look','run','jump')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def counts(raw):return {key:int(v) for key,v in (line.split() for line in raw.splitlines())}


def grammar():
    """Independent explicit productions with their action semantics."""
    units={verb:(i,) for i,verb in enumerate(VERBS)}
    for verb in (*VERBS,'turn'):
        act=() if verb=='turn' else (VERBS.index(verb),)
        for side,turn in (('left',4),('right',5)):
            units[verb+' '+side]=(turn,)+act
            units[verb+' opposite '+side]=(turn,turn)+act
            units[verb+' around '+side]=((turn,)+act)*4
    phrases={unit+suffix:actions*n for unit,actions in units.items()
             for suffix,n in (('',1),(' twice',2),(' thrice',3))}
    commands=dict(phrases)
    for left,a in phrases.items():
        for right,b in phrases.items():
            commands[left+' and '+right]=a+b
            commands[left+' after '+right]=b+a
    assert len(units)==34 and len(phrases)==102 and len(commands)==102+2*102**2==20910
    return sorted(commands),commands


def group(command):
    return 'jump_primitive' if command=='jump' else ('new_jump_compositions' if 'jump' in command.split() else 'old_without_jump')


def serial(value):
    if isinstance(value,D):return str(value)
    if isinstance(value,dict):return {str(k):serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serial(v) for v in value]
    return value


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--evidence-root',type=Path,help='Original saved COMMANDS.txt, PROGRESS.jsonl and chunks directory')
    args=p.parse_args();out=args.out.absolute();out.mkdir(parents=True,exist_ok=False)
    watched={}
    def raw(path):
        path=Path(path);value=path.read_bytes();watched[str(path)]=value;return value
    def read(path):return json.loads(raw(path),parse_float=D)
    r=read(CENSUS/'originals/CENSUS_RESULT.json');assert sha(watched[str(CENSUS/'originals/CENSUS_RESULT.json')])==REPORT_SHA
    manifest=read(CENSUS/'SMALL_ORIGINALS_READBACK.json')
    assert len(manifest['files'])==3 and manifest['all_exact_sha256_verified'] is True
    for rec in manifest['files']:
        data=raw(CENSUS/'originals'/Path(rec['path']).name)
        assert len(data)==rec['size'] and sha(data)==rec['sha256'] and rec['eof'] is True
    plan=read(CENSUS/'originals/CENSUS_SUPERVISOR_PLAN.json')
    receipt=read(CENSUS/'originals/CENSUS_SUPERVISOR_RECEIPT.json')
    assert receipt['exit']==0 and receipt['exception'] is None and receipt['subprocess_timed_out'] is False
    assert receipt['supervisor_raw_unchanged'] is True and receipt['command_raw_unchanged'] is True
    assert r['execution_complete'] is True and r['failure'] is None and not r.get('post_guard_failures')
    assert all(r[k]==0 for k in ('training_calls','native_hepta_calls','new_hepta80_calls'))
    assert r['candidate_selection'] is False and r['automatic_retry'] is False
    assert r['parent_params_sha256']==PARENT and r['child_params_sha256']==CHILD
    assert r['self_sha256']==plan['census_sha256']==sha(raw(CENSUS/'census.py'))
    assert plan['child_file_sha256']==r['child_file_sha256']
    assert plan['preceding_series_result_sha256']=='500d670c76122de5bb3dd918664c75a3d802dc8fdbdcb8f407556b3c930f6997'
    assert sha(raw(CENSUS/'run_census_supervisor.py'))==plan['supervisor_sha256']
    assert plan['attempts']==1 and plan['automatic_retry'] is False
    assert receipt['real_subprocess_wall_ns']<=plan['subprocess_hard_timeout_seconds']*10**9
    assert receipt['real_supervisor_wall_ns']<=plan['h_job_timeout_seconds']*10**9
    cpu={}
    for label,before,after,reported in (
        ('census',r['cgroup_before'],r['cgroup_after'],r['cgroup_cpu_seconds']),
        ('supervisor',plan['resources_before'],receipt['resources_after'],receipt['cgroup_cpu_delta'])):
        for state in (before,after):assert state['cpu.max']=='400000 100000' and state['memory.max']=='8589934592'
        aa,bb=counts(before['cpu.stat']),counts(after['cpu.stat'])
        deltas={k:bb[k]-aa[k] for k in ('usage_usec','user_usec','system_usec')}
        assert all(n>=0 for n in deltas.values())
        assert {k.replace('_usec','_seconds'):D(n)/10**6 for k,n in deltas.items()}==reported
        cpu[label]=deltas
    commands,meanings=grammar();command_bytes=('\n'.join(commands)+'\n').encode()
    assert sha(command_bytes)==r['command_order_sha256']
    gold_raw=bytearray([255])*(20910*59)
    for i,command in enumerate(commands):
        start=2+len(command.split());actions=meanings[command]
        assert len(actions)<=48 and start+48<=59
        gold_raw[i*59+start:i*59+start+48]=bytes(actions+(6,)*(48-len(actions)))
    assert sha(gold_raw)==r['raw_array_identities']['gold']['c_order_sha256']
    populations=Counter(group(c) for c in commands)
    assert populations=={'old_without_jump':13203,'new_jump_compositions':7706,'jump_primitive':1}
    masks={'all':list(range(20910)),**{name:[i for i,c in enumerate(commands) if group(c)==name] for name in populations}}
    constructions={word:[i for i,c in enumerate(commands) if group(c)=='new_jump_compositions' and word in c.split()]
                   for word in ('and','after','around','opposite','twice','thrice')}
    for name,m in r['metrics'].items():
        assert m['n']==len(masks[name]) and m['output_tokens']==48*m['n']
        assert m['child_exact']-m['base_exact']==m['fixed']-m['broken']
        assert 0<=m['changed_response_rows']<=m['n'] and 0<=m['changed_output_tokens']<=m['output_tokens']
    for name,m in r['new_construction_breakdowns'].items():
        assert m['n']==len(constructions[name]) and m['output_tokens']==48*m['n']
        assert m['child_exact']-m['base_exact']==m['fixed']-m['broken']
    for key in r['metrics']['all']:
        assert r['metrics']['all'][key]==sum(r['metrics'][g][key] for g in populations)
    assert r['model_forward_calls_attempted']==2*((20910+511)//512)==82
    result={'schema':'weightcode-completed-census-independent-review-v1',
        'reviewer_sha256':sha(Path(__file__).read_bytes()),'original_result_sha256':REPORT_SHA,
        'three_original_report_receipts_exact_sha256_verified':True,
        'independent_grammar_counts':{'units':34,'phrases':102,'all_commands':20910,'partition':dict(populations),
            'new_construction_counts':{k:len(v) for k,v in constructions.items()}},
        'independent_command_order_sha256':sha(command_bytes),'independent_gold_c_order_sha256':sha(gold_raw),
        'reported_metrics_algebra_consistent':True,'raw_predictions_independently_read':False,
        'reported_child_errors':{k:v['n']-v['child_exact'] for k,v in r['metrics'].items()},
        'cpu_delta_microseconds_independently_recomputed':cpu,
        'saved_metrics':r['metrics'],'saved_new_construction_breakdowns':r['new_construction_breakdowns'],
        'failure_structure_analysis_posthoc':True,'new_model_calls':0,'new_optimizer_calls':0,
        'new_user_or_independent_task_samples':0,'fixed_public_finite_grammar_only':True,
        'unseen_input_distribution_or_longer_grammar_claim':False}
    if args.evidence_root is not None:
        import numpy as np
        root=args.evidence_root.absolute()
        assert raw(root/'COMMANDS.txt')==command_bytes
        progress=[json.loads(x) for x in raw(root/'PROGRESS.jsonl').splitlines()]
        assert len(progress)==41
        expected_names={f'{i:05d}.npz' for i in range(0,20910,512)}
        assert {p.name for p in (root/'chunks').iterdir()}==expected_names
        parts={'base':[],'child':[],'gold':[]}
        for index,first in enumerate(range(0,20910,512)):
            path=root/'chunks'/f'{first:05d}.npz';data=raw(path);stop=min(first+512,20910)
            assert progress[index]=={'rows_completed':stop,'chunk_sha256':sha(data)}
            import io
            with np.load(io.BytesIO(data),allow_pickle=False) as z:
                assert set(z.files)=={'start','base','child','gold'}
                assert z['start'].dtype.str=='<i8' and z['start'].shape==(1,) and int(z['start'][0])==first
                for key in parts:
                    v=z[key];assert v.dtype.str=='|i1' and v.shape==(stop-first,59) and v.flags.c_contiguous
                    if key!='gold':assert bool(((v>=0)&(v<=6)).all())
                    parts[key].append(v.copy(order='C'))
        arrays={k:np.concatenate(v,axis=0) for k,v in parts.items()}
        for key,v in arrays.items():
            identity={'dtype':v.dtype.str,'shape':list(v.shape),'values':int(v.size),
                      'c_order_bytes':v.nbytes,'c_order_sha256':sha(v.tobytes(order='C'))}
            assert identity==r['raw_array_identities'][key]
        assert arrays['gold'].tobytes(order='C')==gold_raw
        before,after,gold=(arrays[k] for k in ('base','child','gold'))
        def independent_metrics(indices):
            ar=br=fixed=broken=changed_rows=changed_tokens=0
            for i in indices:
                start=2+len(commands[i].split())
                g=gold[i,start:start+48].tolist();a=before[i,start:start+48].tolist();b=after[i,start:start+48].tolist()
                aa=a==g;bb=b==g;different=sum(x!=y for x,y in zip(a,b))
                ar+=aa;br+=bb;fixed+=(not aa and bb);broken+=(aa and not bb)
                changed_rows+=bool(different);changed_tokens+=different
            return {'n':len(indices),'base_exact':ar,'child_exact':br,'fixed':fixed,'broken':broken,
                    'changed_response_rows':changed_rows,'changed_output_tokens':changed_tokens,'output_tokens':48*len(indices)}
        recomputed={k:independent_metrics(v) for k,v in masks.items()}
        breakdown={k:independent_metrics(v) for k,v in constructions.items()}
        assert recomputed==r['metrics'] and breakdown==r['new_construction_breakdowns']
        lookup={c:i for i,c in enumerate(commands)};failures=[]
        def output(array,i):
            start=2+len(commands[i].split());return array[i,start:start+48].tolist()
        for i,command in enumerate(commands):
            g=output(gold,i);a=output(before,i);b=output(after,i)
            if b==g:continue
            words=command.split();errors=[{'output_slot':j,'gold':NAMES[x],'base':NAMES[a[j]],'child':NAMES[y]}
                for j,(x,y) in enumerate(zip(g,b)) if x!=y]
            first_end=next((j for j,x in enumerate(b) if x==6),48)
            row={'command_id':i,'command':command,'domain':group(command),'word_count':len(words),
                'contains':{w:w in words for w in constructions},
                'bare_primitive_pair':len(words)==3 and words[1] in ('and','after') and words[0] in VERBS and words[2] in VERBS,
                'expected_actions':[NAMES[x] for x in meanings[command]],
                'child_before_first_END':[NAMES[x] for x in b[:first_end]],
                'child_non_END_after_first_END':sum(x!=6 for x in b[first_end:]),
                'base_equals_child_output':a==b,'base_exact':a==g,'mismatches':errors,
                'base_classes_all_48':a,'child_classes_all_48':b,'collision_free_old_analogues':[]}
            if row['domain']=='new_jump_compositions':
                for v in VERBS[:3]:
                    if v in words:continue
                    analogue=' '.join(v if w=='jump' else w for w in words);j=lookup[analogue]
                    q=output(before,j);old_gold=output(gold,j);old_class=VERBS.index(v)
                    relabel=[3 if c==old_class else c for c in q]
                    assert [3 if c==old_class else c for c in old_gold]==g
                    row['collision_free_old_analogues'].append({'command_id':j,'command':analogue,
                        'parent_exact':q==old_gold,'relabelled_parent_output_equals_child':relabel==b,
                        'relabel_mapping':NAMES[old_class]+' -> I_JUMP'})
            failures.append(row)
        assert len(failures)==21 and Counter(x['domain'] for x in failures)=={'old_without_jump':10,'new_jump_compositions':11}
        by_domain={domain:[x for x in failures if x['domain']==domain] for domain in populations}
        patterns={domain:{'errors':len(rows),'bare_primitive_pairs':sum(x['bare_primitive_pair'] for x in rows),
            'word_count_histogram':dict(Counter(x['word_count'] for x in rows)),
            'construction_incidence':{k:sum(x['contains'][k] for x in rows) for k in constructions},
            'wrong_output_token_count':sum(len(x['mismatches']) for x in rows)} for domain,rows in by_domain.items()}
        old_denotations=defaultdict(list)
        for row in by_domain['old_without_jump']:old_denotations[' '.join(row['expected_actions'])].append(row['command'])
        new=by_domain['new_jump_compositions']
        result.update(raw_predictions_independently_read=True,original_npz_chunks_read=41,
            original_command_and_progress_files_read=True,recomputed_metrics=recomputed,
            recomputed_new_construction_breakdowns=breakdown,all_failure_cases=failures,
            failure_patterns=patterns,old_failures_grouped_by_exact_action_sequence=dict(old_denotations),
            new_failure_analogue_diagnostics={
                'with_any_incorrect_collision_free_parent_analogue':sum(any(not a['parent_exact'] for a in x['collision_free_old_analogues']) for x in new),
                'with_exact_relabelled_incorrect_parent_analogue_output':sum(any(not a['parent_exact'] and a['relabelled_parent_output_equals_child'] for a in x['collision_free_old_analogues']) for x in new),
                'not_a_causal_hidden_state_or_margin_proof':True},
            raw_logits_not_saved_or_recomputed=True)
    for path,value in watched.items():assert Path(path).read_bytes()==value
    result['all_read_original_bytes_unchanged']=True
    result['input_file_sha256']={str(Path(path).relative_to(ROOT)):sha(value) for path,value in watched.items()}
    with (out/'CENSUS_INDEPENDENT_REVIEW.json').open('x') as f:json.dump(serial(result),f,indent=2,ensure_ascii=False);f.write('\n')
    print(json.dumps(serial({k:result[k] for k in ('independent_grammar_counts','raw_predictions_independently_read','reported_child_errors','cpu_delta_microseconds_independently_recomputed')}),indent=2))
    if args.evidence_root:print(json.dumps(serial(result['failure_patterns']),indent=2))


if __name__=='__main__':main()

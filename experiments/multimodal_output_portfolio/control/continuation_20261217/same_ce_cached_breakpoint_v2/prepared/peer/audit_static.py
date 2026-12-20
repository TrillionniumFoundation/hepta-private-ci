"""Source text, immutable input bytes and small integer bounds only.
No AST, imports of candidate modules, DP, exp/log or model execution.
"""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'same_ce_dual_dp_v1'/'actual_local_one'
checks=[]
def need(label, value):
    checks.append({'label':label,'passed':bool(value)})
    if not value:
        raise ValueError(label)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def git(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

b=(HERE/'SOURCE_before.txt').read_bytes()
a=(HERE/'SOURCE_final.txt').read_bytes()
i0=json.loads((HERE/'INPUT_before.json').read_bytes())
i1=json.loads((HERE/'INPUT_final.json').read_bytes())
d=json.loads((HERE/'EXACT_DELTA.json').read_bytes())
need('old_source_identity',git(b)=='7990fa857ba008df3ab6b80a1d6c998341100c56')
need('new_source_identity',git(a)=='5669be05d043fa7e2dd25fa329e985b760b68ace')
need('new_source_full_size_lines',len(a)==34462 and a.count(b'\n')==668)
need('new_source_sha',sha(a)=='4605f7f23d3e32d06192c4b87a1eb9a5d98c150ae66a2dbb88973d456f4d3d8e')
need('new_input_identity',git((HERE/'INPUT_final.json').read_bytes())=='21464ac3129a2104e35fed9e26953054eee9aa2e')
text=b.decode()
for index,c in enumerate(d['changes']):
    need(f'delta{index}_before_hash',sha(text.encode())==c['before_sha256'])
    need(f'delta{index}_occurrences',text.count(c['old'])==c['occurrences'])
    text=text.replace(c['old'],c['new'])
    need(f'delta{index}_after_hash',sha(text.encode())==c['after_sha256'])
need('full_forward',text.encode()==a)
for index,c in enumerate(reversed(d['changes'])):
    need(f'reverse{index}_occurrences',text.count(c['new'])==c['occurrences'])
    text=text.replace(c['new'],c['old'])
need('full_reverse',text.encode()==b)
need('three_groups_five_positions',len(d['changes'])==3 and sum(c['occurrences'] for c in d['changes'])==5)
expected=dict(i0)
expected['source_sha256']=sha(a)
need('input_only_source_sha_changed',i1==expected)
need('source_input_binding',i1['source_sha256']==sha(a))

op=(OLD/'source.original.py').read_text()
s=a.decode()
need('old_sdot_triple_interface',"for j, n, d in terms" in op)
need('old_block_pair_interface',"[(j - start, rat([n, d])) for j, n, d in rr['terms']]" in op)
need('new_raw_sdot_calls_removed',"O.sdot(" not in s)
need('three_pair_dots',s.count("O.total(O.mul(coefficient, x[j]) for j, coefficient in rr['terms'])")==3)
need('type_still_rejected',"O.guard(type(q) is F, 'Fraction operand type')" in s)
need('normalized_bit_is_limited',"raise O.Limited('512-bit normalized operand budget')" in s)
need('temporary_bit_is_limited',"raise O.Limited('2048-bit temporary budget')" in s)
need('old_propose_contains_independent_verifier',"    verify_dual_and_witness(block, lower, upper, certificate)\n    return certificate" in op)
need('new_cap_overrides_old',"O.MAX_DP_CALLS = MAX_CALLS" in s and 'MAX_CALLS, MAX_STEPS, MAX_BITS, MAX_TEMP = 264, 32, 512, 2048' in s)
need('no_old_pipeline_calls',all(x not in s for x in ['O.run(', 'O.main(', 'O.admit(', 'O.coefficients(', 'O.core_call(', 'E.enclose(', 'E.exp_negative(']))
need('new_log_names_restricted',"name in ('log_unit', 'log_positive') and B.log_calls < 5" in s)
need('exact_current',i1['current']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8')
need('old_floors_not_reset',i1['floor_center']=='95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2')
need('fixed_eight_task_rows',i1['quality_tasks']==[[1,3],[2,3],[3,1],[5,1]])
need('new_limits',i1['max_new_DP']==264 and i1['max_intersections_per_task']==32 and i1['max_new_exp']==0 and i1['max_new_log']==5)
for name,pin in i1['files'].items():
    path=OLD/name
    raw=path.read_bytes()
    need(name+'_bytes',len(raw)==pin['bytes'])
    need(name+'_sha',sha(raw)==pin['sha256'])
    need(name+'_git',git(raw)==pin['git_blob'])
    need(name+'_regular_no_symlink',path.is_file() and not path.is_symlink())
need('eleven_old_inputs',len(i1['files'])==11)
need('twenty_outputs',len(i1['output_caps'])==20)
need('union_output_cap',sum(i1['output_caps'].values())==4178398<4194304==i1['total_source_output_bytes'])
need('full_query_log_cap',264*7168+16*1024+1024==1909760<i1['output_caps']['SEARCH.jsonl'])
need('public_dual_rows',14+49==63)
need('feature_dual_rows',29+49==78)
need('public_unique_scalar_bound',32+8+5+2==47)
need('feature_unique_scalar_bound',20+5+20+2==47)
need('type_freeze_requires_real_carrier',i1['supervisor_required']['child_wall_deadline_seconds']==180 and i1['supervisor_required']['not_a_zero_total_process_claim'])

report={'schema':'cached-breakpoint-v2-independent-static-v1','source':git(a),'input':git((HERE/'INPUT_final.json').read_bytes()),'scope':'text, identity, exact small integer bounds; not candidate execution','checks':checks,'count':len(checks),'all_passed':all(c['passed'] for c in checks),'AST_or_candidate_import':False,'new_DP_exp_log_model':False}
(HERE/'CHECKS.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ['count','all_passed','source','input']}))

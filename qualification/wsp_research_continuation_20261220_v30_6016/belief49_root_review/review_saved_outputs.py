"""Independent saved-output review; no Actor, sigmoid, DP, or training calls."""
from pathlib import Path
import hashlib, json, math, struct, time
B=Path('/workspace/scratch/601614ff46a5/research_resume21')
I=B/'paired2288_preparation_v1/local_inputs16'
R=B/'paired2288_execution_local_v1'
S=R/'wsp601614-belief49-paired2288-20261220-v1/scientific'
O=B/'paired2288_root_review_v1/ROOT_SAVED_OUTPUT_REVIEW.json'
wall,cpu=time.monotonic(),time.process_time()
load=lambda p:json.loads(p.read_text())
sha=lambda b:hashlib.sha256(b).hexdigest()
j,s,p=load(S/'RESULT.json'),load(R/'SUPERVISOR_RESULT.json'),load(I/'PROTOCOL_FROZEN.json')
assert sha((S/'RESULT.json').read_bytes())=='e8f808cfe34af37bc36e46e8b8d866babca27aa0cb25f80efbcdeaab7396b062'
assert s['child_stopped'] and s['child_exit_code']==0 and not s['timed_out']
for record in s['files']:
    b=(R/record['path']).read_bytes()
    assert len(b)==record['bytes'] and sha(b)==record['sha256']
for record in p['files'].values():
    b=(I/record['name']).read_bytes()
    assert len(b)==record['bytes'] and sha(b)==record['sha256']
labels,masks=(I/'LABELS.uint8').read_bytes(),(I/'MASKS.uint8').read_bytes()
ids=load(I/'ROW_IDENTITIES.json')['rows']
n=p['states']; assert n==2288==len(labels)==len(ids) and len(masks)==6*n
assert set(masks)<={0,1}
arms={}
for arm in ['BASELINE','CANDIDATE']:
    b=(S/(arm+'_Q6.f64le')).read_bytes(); assert len(b)==48*n
    actions,matches,comparisons=[],[],[]; count=0
    for i,q in enumerate(struct.iter_unpack('<6d',b)):
        assert all(math.isfinite(v) for v in q)
        legal=[a for a in range(6) if masks[6*i+a]]
        t=labels[i]; assert legal and t in legal
        a=max(legal,key=lambda a:q[a]) # First maximum in increasing index order.
        actions.append(a); matches.append(int(a==t)); count+=len(legal)-1
        comparisons.extend(int(q[t]>q[c] if c<t else q[t]>=q[c]) for c in legal if c!=t)
    assert bytes(actions)==(S/(arm+'_ACTIONS.uint8')).read_bytes()
    assert bytes(matches)==(S/(arm+'_MATCHES.uint8')).read_bytes()
    assert bytes(comparisons)==(S/(arm+'_TARGET_COMPARISONS.uint8')).read_bytes()
    assert count==7582==p['comparisons_per_model']
    arms[arm]=(b,actions,matches)
a,b=arms['BASELINE'],arms['CANDIDATE']
assert all(a[0][48*i:48*i+32]==b[0][48*i:48*i+32] for i in range(n))
assert (S/'CURRENT_H48.f64le').read_bytes()==(I/'OLD_CURRENT_H48.f64le').read_bytes()
assert (S/'PROFILE_BEFORE.json').read_bytes()==(S/'PROFILE_AFTER.json').read_bytes()
def summarize(indices):
    ix=list(indices)
    return dict(rows=len(ix),baseline_matches=sum(a[2][i] for i in ix),candidate_matches=sum(b[2][i] for i in ix),corrections=sum(not a[2][i] and bool(b[2][i]) for i in ix),regressions=sum(bool(a[2][i]) and not b[2][i] for i in ix),both_incorrect=sum(not a[2][i] and not b[2][i] for i in ix),action_changes=sum(a[1][i]!=b[1][i] for i in ix))
summary=summarize(range(n)); assert summary==j['summary']
domains={d:summarize(i for i,row in enumerate(ids) if row['domain']==d) for d in ['design161','fresh128']}
domains['original_same50']=summarize(p['same50_positions'])
assert domains==j['fixed_domain_summaries']
for field,predicate in [('correction_positions',lambda i:not a[2][i] and b[2][i]),('regression_positions',lambda i:a[2][i] and not b[2][i]),('action_change_positions',lambda i:a[1][i]!=b[1][i])]:
    assert [i for i in range(n) if predicate(i)]==j[field]
assert not j['deployment_eligible'] and not j['NDU_or_value_law_qualification']
review=dict(schema='hepta.root-paired2288-saved-output-review.v1',passed=True,original_result_sha256=sha((S/'RESULT.json').read_bytes()),supervisor_manifest_files_verified=len(s['files']),original_protocol_data_files_verified=len(p['files']),saved_Q_rows_argmax_and_target_checks=4576,comparisons_per_arm=7582,all_9152_paired_non_B_words_byte_identical=True,all_109824_H_words_byte_identical_to_historical=True,original_profile_before_after_byte_identical=True,summary=summary,fixed_domain_summaries=domains,same50_nested_in_2288=True,fresh128_is_historical_exposed_data=True,quality_admission=False,new_Actor_body_head_sigmoid_DP_optimizer_calls=0,original_numeric_operations_reexecuted=False,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall)
O.write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(review,ensure_ascii=False))

"""Read-only aggregate/private evidence validation; no fitting or inference."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def files(root,entries):
    for name,entry in entries.items():
        raw=(root/name).read_bytes();assert len(raw)==entry['bytes'] and sha(raw)==entry['sha256'],name
def words(m):
    n=m['network'];return [v for r in n['w1']for v in r]+n['b1']+[v for r in n['w2']for v in r]+n['b2']

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--package',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--private-task',type=Path);ap.add_argument('--primary-task',type=Path)
    args=ap.parse_args();root=args.package.resolve()
    manifest=json.loads((root/'MANIFEST.json').read_bytes());files(root,manifest['files'])
    train=json.loads((root/'TRAINING_AGGREGATE.json').read_bytes())
    native=json.loads((root/'NATIVE_AGGREGATE.json').read_bytes())
    exact=json.loads((root/'EXACT_COMPARISON.json').read_bytes())
    assert train['iterations']==52000 and train['safe_L']==16 and train['lp_candidate_used_in_training'] is False
    assert F(train['internal_squared_hinge_loss_exact'])==0 and train['final_delta_constraints_pass']
    assert train['exact_budgets_pass'] and exact['gradient_exact_zero_internal_witness']
    assert native['status']=='comparison_completed' and native['native_quality_qualified'] and native['B49_retention_qualified']
    assert len(native['checks'])==37 and all(c['passed']for c in native['checks'])
    assert native['owner']['accepted'] and native['owner']['restored_original_bytes']
    equality=json.loads((root/'QUALITY_EQUALITY.json').read_bytes())
    assert equality['all_three_canonical_quality_objects_equal']
    for label in ['original','accepted_belief']:
        assert native['reader_results'][label]['target_mismatches']==0
        assert native['reader_results'][label]['cohort_quality']['states_enumerated']==792
    checked_rows=checked_constraints=private_count=0
    if args.private_task:
        p=args.private_task.resolve()
        files(p,json.loads((p/'SEAL.json').read_bytes())['files'])
        pins=json.loads((root/'PRIVATE_EVIDENCE_PINS.json').read_bytes())
        files(p,pins['files']);private_count=len(pins['files'])
        from numpy import load
        d=load(p/'TRAINING_INPUT.npz',allow_pickle=False)
        h=struct.unpack('<147d',(p/'observed-cloud-cpu-v1/gradient-head.f64le').read_bytes())
        delta=[F(v)-F(float(o))for v,o in zip(h,d['original_head'])]
        assert len(delta)==147 and d['A'].shape==(651,147) and len(d['b'])==len(d['final_rhs'])==651
        assert sum(map(abs,delta),F(0))==F(exact['gradient']['l1_exact'])<=128
        assert max(map(abs,delta))==F(exact['gradient']['linf_exact'])<=16
        loss=F(0)
        for row,b,final in zip(d['A'],d['b'],d['final_rhs']):
            value=sum((F(float(a))*x for a,x in zip(row,delta)),F(0))
            assert value<=F(str(final));loss+=max(F(0),value-F(float(b)))**2;checked_constraints+=1
        assert loss==0
        evidence=p/'native_evidence'
        files(evidence,json.loads((evidence/'EVIDENCE_MANIFEST.json').read_bytes()))
        assert (evidence/'RESULT.json').read_bytes()==(root/'NATIVE_AGGREGATE.json').read_bytes()
        targets=json.loads((p/'FIXED_TARGETS.json').read_bytes())['worlds']
        for label in ['original','accepted_belief']:
            request=json.loads((evidence/f'reader-{label}.request.json').read_bytes())
            response=json.loads((evidence/f'reader-{label}.response.json').read_bytes())
            assert sha(request['candidate_json'].encode())==exact['candidate_sha256']
            assert [len(w['rows'])for w in response['worlds']]==[442,350]
            for world,target in zip(response['worlds'],targets):
                assert len(world['rows'])==len(target['rows'])
                for row,t in zip(world['rows'],target['rows']):
                    assert [row['native_state_index'],row['state_sha256'],row['candidate_action']]==t
                    if label=='accepted_belief':
                        a=bytes.fromhex(row['candidate_scores_f64_le_hex']);b=bytes.fromhex(row['baseline_scores_f64_le_hex'])
                        assert a[:8]==b[:8] and a[32:]==b[32:]
                    checked_rows+=1
            assert canonical(response['cohort_quality'])==canonical(native['reader_results'][label]['cohort_quality'])
            if label=='accepted_belief':
                old=json.loads(request['original_json']);new=json.loads(request['candidate_json'])
                before,after=words(old),words(new);assert len(before)==len(after)==4324
                changed=[i for i,(a,b)in enumerate(zip(before,after))if struct.pack('<d',a)!=struct.pack('<d',b)]
                assert changed==exact['changed_q_word_indices']
                assert set(changed)<=set(range(4128,4272))|{4320,4321,4322}
                flat=[x for a in range(3)for x in new['network']['w2'][a]+[new['network']['b2'][a]]]
                assert struct.pack('<147d',*flat)==struct.pack('<147d',*h)
                new['network']=old['network'];assert new==old
        owner=json.loads((evidence/'OWNER_RECEIPT.json').read_bytes())
        assert owner['accepted'] and owner['restored_original_bytes']
        assert owner['restoration']['sha256']==owner['source_sha256']
    if args.primary_task:
        lp_raw=(args.primary_task/'native_evidence/RESULT.json').read_bytes()
        assert sha(lp_raw)==equality['primary_native_result_sha256']
        lp=json.loads(lp_raw)
        for label in ['original','accepted_belief']:
            assert canonical(lp['reader_results'][label]['cohort_quality'])==canonical(native['reader_results'][label]['cohort_quality'])
        assert canonical(lp['owner']['quality'])==canonical(native['owner']['quality'])
    print(json.dumps({'status':'verified','package_files':len(manifest['files']),
        'private_files':private_count,'exact_action_constraints':checked_constraints,
        'native_rows':checked_rows,'new_fits':0,'new_model_executions':0},indent=2))

if __name__=='__main__':main()

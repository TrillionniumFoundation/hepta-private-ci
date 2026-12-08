"""Check preserved evidence only; no optimizer, neural forward or remote calls."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

def sha(b):return hashlib.sha256(b).hexdigest()
def check_files(root,entries):
    for name,meta in entries.items():
        b=(root/name).read_bytes()
        assert len(b)==meta['bytes'] and sha(b)==meta['sha256'],name
def words(m):
    n=m['network']
    return [v for r in n['w1']for v in r]+n['b1']+[v for r in n['w2']for v in r]+n['b2']

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--package',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--private-task',type=Path)
    ap.add_argument('--lp-private-evidence',type=Path)
    args=ap.parse_args();root=args.package.resolve()
    manifest=json.loads((root/'MANIFEST.json').read_bytes())
    check_files(root,manifest['files'])
    train=json.loads((root/'TRAINING_AGGREGATE.json').read_bytes())
    native=json.loads((root/'NATIVE_AGGREGATE.json').read_bytes())
    exact=json.loads((root/'EXACT_COMPARISON.json').read_bytes())
    assert train['iterations']==11000 and train['lp_candidate_used_in_training'] is False
    assert train['internal_squared_hinge_loss_exact']=='0/1'
    assert train['final_delta_constraints_pass'] and train['exact_budgets_pass']
    assert native['status']=='comparison_completed' and all(c['passed']for c in native['checks'])
    assert len(native['checks'])==28 and native['reader']['target_action_mismatches']==0
    assert native['reader']['changed_actions']==90 and native['owner']['accepted']
    assert native['owner']['quality']['states_enumerated']==792
    assert native['owner']['quality']['complete_requested_cohort_evaluated']
    assert native['owner']['quality']==native['reader']['cohort_quality']
    assert native['owner']['restored_original_bytes']
    assert exact['gradient_exact_zero_internal_witness']
    assert len(exact['changed_word_indices'])==49
    states=constraints=private_files=0
    if args.private_task:
        private=args.private_task.resolve()
        check_files(private,json.loads((private/'SEAL.json').read_bytes())['files'])
        check_files(private,json.loads((private/'EXECUTION_AMENDMENT_SEAL.json').read_bytes())['files'])
        pins=json.loads((root/'PRIVATE_EVIDENCE_PINS.json').read_bytes())
        check_files(private,pins['files'])
        private_files=len(pins['files'])
        from numpy import load
        data=load(private/'TRAINING_INPUT.npz',allow_pickle=False)
        head=struct.unpack('<49d',(private/'observed-cloud-cpu-v1/gradient-head.f64le').read_bytes())
        original=[F(float(x))for x in data['original_head']]
        delta=[F(n)-o for n,o in zip(head,original)]
        assert len(delta)==49
        assert sum(map(abs,delta),F(0))==F(exact['gradient']['l1_exact'])<=128
        assert max(map(abs,delta))==F(exact['gradient']['linf_exact'])<=16
        A=data['A'];b=data['b'];rhs=data['final_rhs']
        assert A.shape==(1018,49) and len(b)==len(rhs)==1018
        loss=F(0)
        for row,bound,accept in zip(A,b,rhs):
            value=sum((F(float(a))*d for a,d in zip(row,delta)),F(0))
            assert value<=F(str(accept))
            loss+=max(F(0),value-F(float(bound)))**2
            constraints+=1
        assert loss==0
        p=private/'native_evidence'
        check_files(p,json.loads((p/'EVIDENCE_MANIFEST.json').read_bytes()))
        assert (p/'RESULT.json').read_bytes()==(root/'NATIVE_AGGREGATE.json').read_bytes()
        request=json.loads((p/'reader.request.json').read_bytes())
        reader=json.loads((p/'reader.response.json').read_bytes())
        old=json.loads(request['original_json']);candidate=json.loads(request['candidate_json'])
        assert sha(request['candidate_json'].encode())==exact['candidate_sha256']
        before,after=words(old),words(candidate)
        assert len(before)==len(after)==4324
        changed=[i for i,(a,b)in enumerate(zip(before,after))if struct.pack('<d',a)!=struct.pack('<d',b)]
        assert changed==exact['changed_word_indices']==list(range(4272,4320))+[4323]
        assert struct.pack('<49d',*candidate['network']['w2'][3],candidate['network']['b2'][3])==struct.pack('<49d',*head)
        candidate['network']=old['network'];assert candidate==old
        assert [len(w['rows'])for w in reader['worlds']]==[442,350]
        assert reader['cohort_quality']==native['reader']['cohort_quality']
        for world in reader['worlds']:
            for row in world['rows']:
                assert row['candidate_scores_f64_le_hex'][:64]==row['baseline_scores_f64_le_hex'][:64]
                states+=1
        owner=json.loads((p/'owner.json').read_bytes())
        assert owner['accepted'] and owner['restored_original_bytes']
        assert owner['restoration']['sha256']==owner['source_sha256']
        if args.lp_private_evidence:
            lp=json.loads((args.lp_private_evidence/'reader-candidate.response.json').read_bytes())
            assert lp['cohort_quality']==reader['cohort_quality']
            for a,b in zip(lp['worlds'],reader['worlds']):
                assert len(a['rows'])==len(b['rows'])
                for x,y in zip(a['rows'],b['rows']):
                    for key in ['state_key_hex','state_sha256','legal','candidate_action',
                                'baseline_scores_f64_le_hex','branches','verifier_endpoint_f64_le_hex']:
                        assert x[key]==y[key],key
    print(json.dumps({'status':'verified','package_files':len(manifest['files']),
        'private_files':private_files,'exact_action_constraints':constraints,
        'native_rows':states,'new_fits':0,'new_model_executions':0},indent=2))

if __name__=='__main__':main()

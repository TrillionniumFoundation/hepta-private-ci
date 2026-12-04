"""Independent exact endpoint check and one native candidate; no optimizer."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import struct
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
SAFETY=ROOT.parent/'fit53_b49_safety_20261204'
SOURCE=ROOT.parents[1]/'runtime_wsp/native08-source-recovery/actual-run-20261204-v1/inputs'

def sha(b):return hashlib.sha256(b).hexdigest()
def qr(f):return f'{f.numerator}/{f.denominator}'
def words(m):
    n=m['network']
    return [v for r in n['w1'] for v in r]+n['b1']+[v for r in n['w2'] for v in r]+n['b2']

def main():
    start=time.perf_counter()
    assert not (ROOT/'CANDIDATE_MODEL.json').exists()
    data=np.load(ROOT/'TRAINING_INPUT.npz',allow_pickle=False)
    A=[[F(float(x)) for x in row]for row in data['A']]
    b=[F(float(x))for x in data['b']]
    final=[F(str(x))for x in data['final_rhs']]
    old_head=[F(float(x))for x in data['original_head']]
    assert len(A)==len(b)==len(final)==1018 and all(len(r)==49 for r in A)
    out=ROOT/'observed-cloud-cpu-v1'
    receipt=json.loads((out/'EXECUTION_RECEIPT.json').read_bytes())
    for name,meta in receipt['files'].items():
        raw=(out/name).read_bytes();assert len(raw)==meta['bytes'] and sha(raw)==meta['sha256']
    result_raw=(out/'result.json').read_bytes();result=json.loads(result_raw)
    head_raw=(out/'gradient-head.f64le').read_bytes()
    assert len(head_raw)==392 and sha(head_raw)==result['serialized_head_sha256']
    assert head_raw.hex()==result['serialized_head_f64_le_hex']
    head=list(struct.unpack('<49d',head_raw))
    displacement=[F(x)-o for x,o in zip(head,old_head)]
    def exact(delta):
        loss=F(0);maximum=F(0);violation_count=0;final_count=0
        for row,rhs,accept in zip(A,b,final):
            v=sum((a*d for a,d in zip(row,delta)),F(0))
            r=max(F(0),v-rhs)
            loss+=r*r;maximum=max(maximum,r);violation_count+=r>0
            final_count+=v>accept
        return {'objective_exact':qr(loss/(2*len(A))),'objective':float(loss/(2*len(A))),
                'internal_max_violation_exact':qr(maximum),'internal_violations':violation_count,
                'final_delta_violations':final_count,'l1_exact':qr(sum(map(abs,delta),F(0))),
                'linf_exact':qr(max(map(abs,delta)))}
    checked=exact(displacement)
    assert checked['objective_exact']==result['internal_squared_hinge_loss_exact']
    assert checked['final_delta_violations']==result['final_delta_violation_count']
    assert F(checked['l1_exact'])<=128 and F(checked['linf_exact'])<=16
    lp_raw=(SAFETY/'PROPOSED_HEAD.f64le').read_bytes()
    lp_delta=[F(x)-o for x,o in zip(struct.unpack('<49d',lp_raw),old_head)]
    lp_checked=exact(lp_delta)
    assert lp_checked['final_delta_violations']==0
    original_raw=(SOURCE/'BASELINE_MODEL.json').read_bytes()
    original=json.loads(original_raw);candidate=json.loads(original_raw)
    n=candidate['network'];n['w2'][3]=head[:48];n['b2'][3]=head[48]
    old_words=words(original);new_words=words(candidate)
    assert len(old_words)==len(new_words)==4324
    editable=list(range(4272,4320))+[4323]
    assert [F(old_words[i]) for i in editable]==old_head
    changed=[i for i,(a,c)in enumerate(zip(old_words,new_words))if struct.pack('<d',a)!=struct.pack('<d',c)]
    assert set(changed)<=set(editable)
    for k in original:
        if k!='network':assert original[k]==candidate[k]
    raw=(json.dumps(candidate,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    reloaded=json.loads(raw)
    assert struct.pack('<4324d',*words(reloaded))==struct.pack('<4324d',*new_words)
    (ROOT/'CANDIDATE_MODEL.json').write_bytes(raw)
    reference={'schema':'hepta.fit53-b49-fixed-lp-gradient-exact-reference.v1',
        'gradient_head_sha256':sha(head_raw),'gradient_result_sha256':sha(result_raw),
        'accepted_lp_head_sha256':sha(lp_raw),'gradient':checked,'lp':lp_checked,
        'lp_used_in_optimizer':False,'gradient_exact_zero_internal_witness':checked['objective_exact']=='0/1',
        'changed_word_indices':changed,'protected_words':4275,
        'candidate_sha256':sha(raw),'candidate_bytes':len(raw),
        'preparation_and_independent_exact_check_seconds':time.perf_counter()-start}
    (ROOT/'EXACT_COMPARISON.json').write_text(json.dumps(reference,indent=2,sort_keys=True)+'\n')
    prior=json.loads((SAFETY/'NATIVE_PLAN.json').read_bytes())
    plan={k:prior[k] for k in ['packet_manifest_sha256','reader_binary_sha256',
                              'runtime_binary_sha256','owner_implementation_sha256']}
    plan.update(schema='hepta.fit53-b49-gradient-native-evaluation-seal.v1',
        runner_source_sha256=sha((ROOT/'native_compare.py').read_bytes()),
        original_sha256=sha(original_raw),source_sha256=sha((SOURCE/'base.safetensors').read_bytes()),
        candidate_sha256=sha(raw),gradient_plan_sha256=result['plan_sha256'],
        gradient_head_sha256=sha(head_raw),gradient_result_sha256=sha(result_raw),
        final_delta_constraints_pass=result['final_delta_constraints_pass'],
        native_model_evaluations_before_seal=0,sealed_unix_ns=time.time_ns(),
        fixed_research_edit_cost=0,fixed_minimum_mean_gain=0,
        single_candidate_selected_before_native_quality=True,
        earlier_no_op_and_negative_controls_remain_unchanged=True)
    (ROOT/'NATIVE_PLAN.json').write_text(json.dumps(plan,indent=2,sort_keys=True)+'\n')
    print(json.dumps(reference,indent=2,sort_keys=True))
    print('native_plan_sha256',sha((ROOT/'NATIVE_PLAN.json').read_bytes()))

if __name__=='__main__':main()

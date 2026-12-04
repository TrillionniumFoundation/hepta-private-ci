"""Independent exact Q147 endpoint check and fixed native input construction."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import struct
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
PRIMARY=ROOT.parents[1]/'wsp_q147_compiler_20261204'
SAFETY=ROOT.parent/'fit53_b49_safety_20261204'
def sha(b):return hashlib.sha256(b).hexdigest()
def words(m):
    n=m['network']
    return [v for r in n['w1']for v in r]+n['b1']+[v for r in n['w2']for v in r]+n['b2']
def head(m):return [v for a in range(3)for v in m['network']['w2'][a]+[m['network']['b2'][a]]]
def decode(h):
    b=bytes.fromhex(h);return struct.unpack('<'+str(len(b)//8)+'d',b)
def write(name,value):(ROOT/name).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')

def main():
    started=time.perf_counter()
    assert not (ROOT/'CANDIDATE_MODEL.json').exists()
    seal=json.loads((ROOT/'SEAL.json').read_bytes())
    for name,meta in seal['files'].items():
        raw=(ROOT/name).read_bytes();assert len(raw)==meta['bytes'] and sha(raw)==meta['sha256']
    binding=json.loads((ROOT/'INPUT_BINDING.json').read_bytes())
    raw_plan=(PRIMARY/'PLAN.json').read_bytes();assert sha(raw_plan)==binding['primary_plan_sha256']
    plan=json.loads(raw_plan)
    def source(name):
        pin=plan['inputs'][name];raw=Path(pin['path']).read_bytes()
        assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256'];return raw
    belief_raw=source('belief_candidate');belief=json.loads(belief_raw)
    original_raw=source('original_model');original=json.loads(original_raw)
    graph_raw=source('native_reader');graph=json.loads(graph_raw)
    raw_constraints=(PRIMARY/'output/CONSTRAINTS.json.gz').read_bytes()
    assert sha(raw_constraints)==binding['source_constraint_archive_sha256']
    system=json.loads(gzip.decompress(raw_constraints))
    npz=np.load(ROOT/'TRAINING_INPUT.npz',allow_pickle=False)
    A=[[F(float(v))for v in row]for row in npz['A']]
    b=[F(float(x))for x in npz['b']];final=[F(str(x))for x in npz['final_rhs']]
    original_head=[F(float(x))for x in npz['original_head']]
    assert len(A)==len(b)==len(final)==651 and all(len(r)==147 for r in A)
    assert [F(v)for v in head(belief)]==original_head==[F(v)for v in head(original)]
    run=ROOT/'observed-cloud-cpu-v1'
    execution=json.loads((run/'EXECUTION_RECEIPT.json').read_bytes())
    for name,meta in execution['files'].items():
        raw=(run/name).read_bytes();assert len(raw)==meta['bytes'] and sha(raw)==meta['sha256']
    result_raw=(run/'result.json').read_bytes();result=json.loads(result_raw)
    head_raw=(run/'gradient-head.f64le').read_bytes()
    assert len(head_raw)==147*8 and sha(head_raw)==result['serialized_head_sha256']
    assert head_raw.hex()==result['serialized_head_f64_le_hex']
    proposed=struct.unpack('<147d',head_raw)
    def exact(v):
        d=[F(n)-o for n,o in zip(v,original_head)];assert len(d)==147
        loss=F(0);max_residual=F(0);internal=0;violations=0
        for row,rhs,accept in zip(A,b,final):
            value=sum((a*x for a,x in zip(row,d)),F(0))
            r=max(F(0),value-rhs);loss+=r*r;max_residual=max(max_residual,r)
            internal+=r>0;violations+=value>accept
        return {'objective_exact':str(loss/(2*len(A))),'objective':float(loss/(2*len(A))),
            'internal_violations':internal,'maximum_internal_residual_exact':str(max_residual),
            'final_delta_violations':violations,'l1_exact':str(sum(map(abs,d),F(0))),
            'linf_exact':str(max(map(abs,d)))}
    checked=exact(proposed)
    assert F(checked['objective_exact'])==F(result['internal_squared_hinge_loss_exact'])
    assert checked['final_delta_violations']==result['final_delta_violation_count']
    assert F(checked['l1_exact'])<=128 and F(checked['linf_exact'])<=16
    # Reference only after fitting, outside the training process.
    lp_raw=(PRIMARY/'output/CANDIDATE_APPROVED.json').read_bytes()
    assert sha(lp_raw)=='1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7'
    lp=exact(head(json.loads(lp_raw)))
    candidate=json.loads(belief_raw)
    for a in range(3):
        candidate['network']['w2'][a]=list(proposed[a*49:a*49+48])
        candidate['network']['b2'][a]=proposed[a*49+48]
    before=words(belief);after=words(candidate);old=words(original)
    assert len(before)==len(after)==len(old)==4324
    editable=set(range(4128,4272))|{4320,4321,4322}
    changed=[i for i,(a,b)in enumerate(zip(before,after))if struct.pack('<d',a)!=struct.pack('<d',b)]
    combined=[i for i,(a,b)in enumerate(zip(old,after))if struct.pack('<d',a)!=struct.pack('<d',b)]
    assert set(changed)<=editable
    combined_l2sq=sum(((F(a)-F(b))**2 for a,b in zip(after,old)),F(0))
    assert combined_l2sq<=128**2
    raw=(json.dumps(candidate,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert struct.pack('<4324d',*words(json.loads(raw)))==struct.pack('<4324d',*after)
    (ROOT/'CANDIDATE_MODEL.json').write_bytes(raw)
    # Targets derive only from pre-fit bound constraint descriptions; leaves
    # with no legal continuation must keep their fixed terminal score winner.
    target_map={}
    for entry in system['descriptions']:
        key=(entry['world'],entry['state']);value=entry['target']
        if key in target_map:assert target_map[key]==value
        target_map[key]=value
    targets={'schema':'hepta.q147-fixed-native-targets.v1',
        'source_constraint_archive_sha256':sha(raw_constraints),'worlds':[]}
    for wid,world in zip(['0000','0032'],graph['worlds']):
        rows=[]
        for i,row in enumerate(world['rows']):
            assert i==row['native_state_index']
            key=(wid,i)
            if key in target_map:target=target_map[key]
            else:
                assert not any(row['legal'][a]for a in (1,2,3))
                scores=decode(row['candidate_scores_f64_le_hex'])
                choices=[a for a in (0,4,5)if row['legal'][a]]
                target=max(choices,key=lambda a:(scores[a],-a))
            rows.append([i,row['state_sha256'],target])
        targets['worlds'].append({'world':wid,'public_sha256':world['public_sha256'],'rows':rows})
    assert [len(w['rows'])for w in targets['worlds']]==[442,350]
    write('FIXED_TARGETS.json',targets)
    comparison={'schema':'hepta.fit53-q147-exact-gradient-lp-comparison.v1',
        'gradient':checked,'fixed_lp_reference':lp,'lp_used_in_optimizer':False,
        'gradient_exact_zero_internal_witness':F(checked['objective_exact'])==0,
        'head_sha256':sha(head_raw),'gradient_result_sha256':sha(result_raw),
        'candidate_sha256':sha(raw),'candidate_bytes':len(raw),
        'changed_q_word_indices':changed,'combined_changed_word_indices':combined,
        'protected_network_words_relative_to_B49':4177,
        'combined_delta_l2_squared_exact':str(combined_l2sq),
        'combined_owner_radius_pass':True,'fixed_lp_candidate_sha256':sha(lp_raw),
        'independent_check_and_construction_seconds':time.perf_counter()-started}
    write('EXACT_COMPARISON.json',comparison)
    prior=json.loads((SAFETY/'NATIVE_PLAN.json').read_bytes())
    native={k:prior[k]for k in ['packet_manifest_sha256','reader_binary_sha256','runtime_binary_sha256','owner_implementation_sha256']}
    native.update(schema='hepta.fit53-q147-gradient-native-evaluation-seal.v1',
        runner_source_sha256=sha((ROOT/'native_compare.py').read_bytes()),
        original_sha256=sha(original_raw),belief_sha256=sha(belief_raw),
        candidate_sha256=sha(raw),retained_graph_sha256=sha(graph_raw),
        source_sha256='e860929c532186787327fd4ce9a259db823d07726ff7f678e8f316f8a14fa5b5',
        targets_sha256=sha((ROOT/'FIXED_TARGETS.json').read_bytes()),
        gradient_plan_sha256=result['plan_sha256'],gradient_result_sha256=sha(result_raw),
        final_delta_constraints_pass=result['final_delta_constraints_pass'],
        native_evaluations_before_seal=0,sealed_unix_ns=time.time_ns(),
        fixed_research_edit_cost=0,fixed_minimum_mean_gain=0,single_final_candidate=True)
    write('NATIVE_PLAN.json',native)
    print(json.dumps({k:v for k,v in comparison.items()if not k.endswith('indices')},indent=2,sort_keys=True))
    print('Q words',len(changed),'combined',len(combined),'native_plan_sha256',sha((ROOT/'NATIVE_PLAN.json').read_bytes()))

if __name__=='__main__':main()

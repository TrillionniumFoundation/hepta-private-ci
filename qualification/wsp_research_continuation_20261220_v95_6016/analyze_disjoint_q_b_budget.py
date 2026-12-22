"""After-only parent identity and budget arithmetic; no candidate or model."""
from fractions import Fraction
from pathlib import Path
import gzip
import hashlib
import json
import struct

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
H=ROOT/'root_wsp_v72/native_cohort3072_v76/hia_owned_bridge_v86_recovered/f64_target012_source_plan_v10/fresh_quality_v11/hia_numeric_preflight_v12/transaction_preflight_v13/native_lifecycle_packet_v1/staged'
B=HERE/'b49_storage32'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pinned(path,digest,extent):
    raw=path.read_bytes()
    assert len(raw)==extent and sha(raw)==digest
    return raw
parent_raw=pinned(H/'inputs/guard_rn32_v92/E6.original.json.gz',
    'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d',172222)
parent=json.loads(gzip.decompress(parent_raw))['network']
assert len(parent['w2'])==4 and all(len(r)==48 for r in parent['w2']) and len(parent['b2'])==4
body=struct.pack('<196d',*[v for row in parent['w2'] for v in row],*parent['b2'])
b_parent=pinned(ROOT/'root_wsp_v94_continuation/b49_boundary_repair/inputs/PARENT_BODY196.f64le',
    'f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033',1568)
assert body==b_parent
q_parent=struct.pack('<147d',*[v for i in range(3) for v in parent['w2'][i]+[parent['b2'][i]]])
assert sha(q_parent)=='1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d'
q_candidate=pinned(H/'inputs/guard_rn32_v92/CANDIDATE_Q147.f64le',
    'ef45ca96080de3d8016fb6a7c044d7929b1ee013d2173759d13ed2b92056631e',1176)
b_candidate=pinned(B/'actual_v1/ROBUST_BODY196.f64le',
    '97e6c135453906497d866a6f4df9b7b0dd0ec19c2768edd7a12e8e1379bffdd9',1568)
qp=[Fraction(v) for v in struct.unpack('<147d',q_parent)]
qc=[Fraction(v) for v in struct.unpack('<147d',q_candidate)]
bp=[Fraction(v) for v in struct.unpack('<196d',body)]
bc=[Fraction(v) for v in struct.unpack('<196d',b_candidate)]
q_support=set(range(144))|{192,193,194}
b_support=set(range(144,192))|{195}
assert not q_support&b_support and q_support|b_support==set(range(196))
assert all(bc[i]==bp[i] for i in q_support)
q2=sum((x-y)**2 for x,y in zip(qc,qp))
b2=sum((bc[i]-bp[i])**2 for i in b_support)
g=json.loads((H/'evidence/HOST_ENDPOINT_STORAGE_GATES.json').read_bytes())['guard_rn32_v92']
a=json.loads((B/'actual_v1/RESULT.json').read_bytes())['robust']
assert q2==Fraction(int(g['sum_squared_integer']),1<<2148)
assert b2==Fraction(a['norm2_original_parent'])
rq,rb=Fraction(g['radius_squared_exact']),Fraction(a['original_radius2'])
total=q2+b2
assert total<rq and total<rb
report={
    'schema':'root-disjoint-Q147-B49-original-parent-budget-v95',
    'complete_original_parent_head196_equal':True,
    'original_parent_head196_sha256':sha(body),
    'original_E6_sha256':sha(parent_raw),
    'Q147_parent_sha256':sha(q_parent),
    'Q147_guard_sha256':sha(q_candidate),
    'B49_robust_body196_sha256':sha(b_candidate),
    'Q147_coordinate_support':sorted(q_support),
    'B49_coordinate_support':sorted(b_support),
    'supports_disjoint':True,'union_words':196,
    'Q147_norm2_exact':str(q2),'B49_norm2_exact':str(b2),
    'combined_norm2_exact':str(total),'combined_norm2_display':float(total),
    'Q147_radius2_exact':str(rq),'B49_radius2_exact':str(rb),
    'radius2_difference_exact':str(rb-rq),
    'combined_within_each_original_radius':True,
    'headroom_against_smaller_radius2_exact':str(min(rq,rb)-total),
    'used_fraction_of_smaller_squared_radius_display':float(total/min(rq,rb)),
    'new_candidate_serializations':0,'new_model_solver_gradient_PMF_world_calls':0,
    'existing_owners_authorize_joint_edits':False,
    'joint_teacher_actions_or_NDU_or_unseen_quality_evaluated':False,
    'quality_additivity_claimed':False,
}
path=HERE/'Q147_B49_DISJOINT_BUDGET_RESULT.json'
with path.open('x') as stream:
    json.dump(report,stream,sort_keys=True,indent=2)
    stream.write('\n')
print(json.dumps({'passed':True,'combined_norm2':float(total),'both_original_radii_pass':True,
    'result_bytes':path.stat().st_size,'result_sha256':sha(path.read_bytes())}))

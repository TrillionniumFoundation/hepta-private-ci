"""Independent parameter-only Fraction review; no H/loss/head/solver reads."""
import hashlib,json,math,struct,time
from fractions import Fraction as F
from pathlib import Path
p=Path('/workspace/scratch/4f65de059a71/b49_matched_execution_preparation')
out=Path(__file__).resolve().parent
started=time.process_time();pins={}
def read(relative):
    raw=(p/relative).read_bytes()
    pins[relative]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return raw
protocol=json.loads(read('PROTOCOL_FOR_REVIEW.json'))
read('METHOD_FOR_REVIEW_ZH.md')
meta=json.loads(read('common_inputs_v2/COMMON_INPUTS.json'))
allow=json.loads(read('common_inputs_v2/STORAGE_ALLOWANCE.json'))
geometry=json.loads(read('common_inputs_v2/EXACT_BOX_R4_REDUNDANCY.json'))
def head(relative):
    raw=read(relative);size=struct.unpack_from('<Q',raw)[0]
    header=json.loads(raw[8:8+size]);body=raw[8+size:]
    def tensor(name,shape):
        row=header[name];assert row['dtype']=='F32' and row['shape']==shape
        left,right=row['data_offsets'];chunk=body[left:right]
        assert len(chunk)==4*math.prod(shape)
        values=struct.unpack('<'+str(math.prod(shape))+'f',chunk)
        assert all(math.isfinite(x) for x in values)
        return list(map(F.from_float,values))
    w=tensor('network.w2',[4,48]);b=tensor('network.b2',[4])
    return [x for i in range(4) for x in w[48*i:48*i+48]+[b[i]]]
bp= head('inputs/BP4.safetensors');ref=head('inputs/R.safetensors')
for role,name in [('BP4','inputs/BP4.safetensors'),('R','inputs/R.safetensors')]:
    assert pins[name]=={k:protocol['raw_input_pins'][role][k] for k in ('bytes','sha256')}
def values(name,kind):
    raw=read('common_inputs_v2/'+name)
    assert pins['common_inputs_v2/'+name]=={k:meta['arrays'][name][k] for k in ('bytes','sha256')}
    return list(map(F.from_float,struct.unpack('<49'+kind,raw)))
lo=values('BOX_LOWER.f32le','f');hi=values('BOX_UPPER.f32le','f')
assert lo==values('BOX_LOWER.f64le','d') and hi==values('BOX_UPPER.f64le','d')
assert bp[147:]==values('START.f64le','d') and ref[147:]==values('CENTER_R.f64le','d')
eta=F(1,2);cq=sum(((x-y)**2 for x,y in zip(bp[:147],ref[:147])),F(0))
assert cq==F(meta['fixed_Q147_to_R_squared'])
def neighbor(value,direction):
    word=struct.unpack('<I',struct.pack('<f',float(value)))[0]
    if value==0:word=1 if direction>0 else 0x80000001
    else:word += direction if value>0 else -direction
    return F.from_float(struct.unpack('<f',struct.pack('<I',word))[0])
for center,left,right in zip(bp[147:],lo,hi):
    assert center-eta<=left<=right<=center+eta
    assert neighbor(left,-1)<center-eta and neighbor(right,1)>center+eta
    assert max(abs(center-eta),abs(center+eta))<1
epsilon=F(1,1<<25);rho=F(7,1<<25)
assert rho*rho==49*epsilon*epsilon==F(allow['rho_squared_exact'])
assert list(map(F,allow['epsilon49_exact']))==[epsilon]*49
assert rho==F(allow['rho_upper_exact'])
r=F(allow['common_radius_exact']);available=F(16)-cq
assert available==F(allow['available_B49_radius_squared_exact'])
assert (r+rho)**2<=available
next_r=F.from_float(math.nextafter(float(r),math.inf))
assert (next_r+rho)**2>available
original_max=cq+sum((max((x-eta-y)**2,(x+eta-y)**2) for x,y in zip(bp[147:],ref[147:])),F(0))
inward_B_max=sum((max((x-y)**2,(z-y)**2) for x,z,y in zip(lo,hi,ref[147:])),F(0))
assert original_max==F(geometry['original_box_full196_R_max_squared_exact'])<16
assert cq+inward_B_max==F(geometry['inward_F32_hull_full196_R_max_squared_exact'])
assert inward_B_max<=r*r==F(geometry['storage_safe_continuous_radius_squared_exact'])
for relative,pin in pins.items():
    raw=(p/relative).read_bytes();assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
result={'status':'PASS_MATH_SCOPE_ONLY','input_pins':pins,'fixed_Q_to_independent_R_squared_exact':str(cq),
        'rho_exact':str(rho),'maximal_safe_radius_exact':str(r),'rho_bound_justification':'whole original box lies strictly inside (-1,1); F32 gaps at most 2^-24, RN32 error at most 2^-25 per coordinate',
        'original_box_full196_R_max_squared_exact':str(original_max),
        'inward_box_full196_R_max_squared_exact':str(cq+inward_B_max),
        'whole_inward_box_inside_new_storage_safe_ball':True,'actual_common_domain_not_shrunk_by_radius_decrease':True,
        'projection_proof_conditional_on_exact_continuous_membership':True,
        'final_original_R4_and_all_nonB_word_checks_still_required':True,
        'all_other_inputs_objectives_fairness_control_review_delegated_to_primary_reviewer':True,
        'counts':{'parameter_head_words_parsed':392,'inward_endpoint_neighbors_checked':98,'new_H_reads':0,'new_loss_calls':0,'new_head_calls':0,'new_solver_calls':0,'new_candidate_checkpoints':0},
        'CPU_seconds':time.process_time()-started}
f=out/'RESULT.json';assert not f.exists();f.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
print(json.dumps({'status':result['status'],'CPU_seconds':result['CPU_seconds'],'result_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'bytes':f.stat().st_size}))

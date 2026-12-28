from pathlib import Path
from fractions import Fraction as F
import ast,hashlib,io,json,math,struct,zipfile
BASE=Path('/workspace/scratch/601614ff46a5/research_tmp')
ROOT=BASE/'q147_evidence_verified'
def get(name):return json.loads((ROOT/name).read_bytes())
def fr(v):
    if isinstance(v,dict) and 'exact' in v:return F(int(v['exact'][0],16),int(v['exact'][1],16))
    return F(v)
def enc(v):
    if isinstance(v,F):return {'exact':str(v),'value':float(v)}
    raise TypeError(type(v))
def array(raw,name):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:b=z.read(name+'.npy')
    assert b[:6]==b'\x93NUMPY'
    major=b[6]; hs=struct.unpack('<H' if major==1 else '<I',b[8:10 if major==1 else 12])[0]; start=10 if major==1 else 12
    h=ast.literal_eval(b[start:start+hs].decode());assert not h['fortran_order']
    count=math.prod(h['shape']);data=b[start+hs:]
    fmt={'<f8':'d','<i8':'q','|u1':'B','|b1':'?'}[h['descr']]
    assert len(data)==struct.calcsize('<'+fmt)*count
    return h['shape'],struct.unpack('<'+fmt*count,data)

quality=get('v2/output/FULL_ACTOR_FINITE_GRAPH_RESULT.json'); result=get('v2/output/RESULT.json')
geometry=get('v2/output/ROUNDING_AND_PRIMAL_EXACT.json'); certificate=get('v2/output/CONDITIONAL_OPTIMALITY_CERTIFICATE.json')
pre=get('v2/output/PRE_SOLVER.json'); summaries={}
for stratum in ['all161','old33','new128']:
    rows=[r for r in quality['worlds'] if stratum=='all161' or r['stratum']==stratum]; bylaw={}
    for law in ['independent','learned']:
        values=[(r['world'],fr(r['laws'][law]['root_delta_BP4'])) for r in rows]
        losses=sorted([(key,x) for key,x in values if x<0],key=lambda pair:pair[1])
        bylaw[law]={'worlds':len(rows),'better':sum(x>0 for _,x in values),'equal':sum(x==0 for _,x in values),'worse':len(losses),'mean_root_delta_BP4':sum((x for _,x in values),F(0))/len(rows),'worst_world':min(values,key=lambda p:p[1])[0],'maximum_root_loss_BP4':max(F(0),-min(x for _,x in values)),'regressing_roots':[{'world':key,'delta_BP4':x} for key,x in losses],'states_below_BP4':sum(r['laws'][law]['states_below_BP4'] for r in rows),'minimum_state_delta_BP4':min(fr(r['laws'][law]['minimum_state_delta_BP4']) for r in rows),'minimum_original_floor_delta':min(fr(r['laws'][law]['original_floor_delta']) for r in rows)}
    summaries[stratum]=bylaw
iid=next(r for r in quality['worlds'] if r['world']=='iid_45')
newraw=(ROOT/'v2/output/replay/iid_45.npz').read_bytes()
oldraw=(BASE/'BP4_iid_45_original.private.npz').read_bytes()
master=get('inputs/SCIENTIFIC_OUTPUT_MANIFEST.json'); pin=next(r for r in master['files'] if r['path']=='output/candidate_04/replay/iid_45.npz')
assert len(oldraw)==pin['bytes'] and hashlib.sha256(oldraw).hexdigest()==pin['sha256']
newshape,newactions=array(newraw,'actions');oldshape,oldactions=array(oldraw,'actions');assert newshape==oldshape==(206,)
newqshape,newq=array(newraw,'q');oldqshape,oldq=array(oldraw,'q');assert newqshape==oldqshape==(206,6)
checks=geometry['rows'];before=fr(geometry['BP4_total_head_objective']);after=fr(geometry['F32_total_head_objective'])
out={'schema':'hepta.Q147.saved_output_posthoc_summary.v1','scope':'read-only calculations over completed frozen output files; no forward, optimizer or DP calls','cost_new_solver_calls':0,'cost_new_Actor_calls':0,'cost_new_DP_calls':0,'result':result,'quality':summaries,'geometry':{k:v for k,v in geometry.items() if k!='rows'},'margin_minima':{'continuous_original_SM':min(fr(c['continuous_stored_H_margin_lower_bound']) for c in checks),'F32_stored_H':min(fr(c['F32_stored_H_margin_lower_bound']) for c in checks),'certified_current_platform_lower_bound':min(fr(c['certified_current_platform_linear_margin_lower_bound']) for c in checks),'actual_original_Actor_selected_margin':quality['actual_selected_minimum_margin']},'F32_head_objective_relative_reduction':(before-after)/before,'continuous_Q_objective_relative_reduction':1-fr(certificate['valid_continuous_Q_upper_bound'])/(fr(pre['BP4_Q147_squared_norm'])/2),'iid45_state23':{'state':23,'old_BP4_action':int(oldactions[23]),'candidate_action':int(newactions[23]),'old_BP4_q':oldq[23*6:24*6],'candidate_q':newq[23*6:24*6],'action_labels':{'1':'WAIT','2':'READ'},'root_laws':iid['laws'],'BP4_saved_file_sha256':pin['sha256'],'candidate_saved_file_sha256':hashlib.sha256(newraw).hexdigest()},'all_fixed_B_terminal_outputs_bit_equal':quality['all_fixed_B_terminal_outputs_bit_equal'],'certificate':certificate}
p=BASE/'Q147_SAVED_OUTPUT_SUMMARY.json';p.write_text(json.dumps(out,default=enc,sort_keys=True,indent=2)+'\n')
print(json.dumps({'summary_path':str(p),'summary_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'all161':summaries['all161'],'head_objective_relative_reduction':out['F32_head_objective_relative_reduction'],'Q_objective_relative_reduction':out['continuous_Q_objective_relative_reduction'],'margin_minima':out['margin_minima'],'iid45_state23':out['iid45_state23']},default=enc,indent=2))

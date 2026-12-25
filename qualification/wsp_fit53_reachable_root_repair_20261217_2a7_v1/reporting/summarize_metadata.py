"""Completed receipt/model-word summaries only, no inference or solver."""
from pathlib import Path
from fractions import Fraction as F
import json,math,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'source'))
from evidence_io import read,save,sha,unpack
from tensor_io import decode_f32
def sq(a,b):return sum(((F(float(x))-F(float(y)))**2 for x,y in zip(np.asarray(a).ravel(),np.asarray(b).ravel())),F(0))
def compact(x):
    if isinstance(x,dict):return x['value'] if set(x)=={'exact','value'} else {k:compact(v) for k,v in x.items()}
    if isinstance(x,list):return [compact(v) for v in x]
    return x
def main():
    p=decode_f32((ROOT/'inputs/models/parent.safetensors').read_bytes());r=decode_f32((ROOT/'inputs/models/robust_f32.safetensors').read_bytes())
    path=ROOT/'output/root_selected/candidate_03/CANDIDATE_FROZEN.safetensors';c=decode_f32(path.read_bytes());geometry={}
    for name,b in [('parent',p),('initial_robust',r)]:
        tensors={k:{'squared_norm_exact':str(sq(c[k],b[k])),'L2':math.sqrt(float(sq(c[k],b[k]))),
            'changed_words':int(np.count_nonzero(np.asarray(c[k],'<f4').view('<u4')!=np.asarray(b[k],'<f4').view('<u4')))} for k in ('w1','b1','w2','b2')}
        geometry[name]={'tensors':tensors,'full_L2':math.sqrt(float(sum((sq(c[k],b[k]) for k in tensors),F(0)))),
            'head_L2':math.sqrt(float(sq(c['w2'],b['w2'])+sq(c['b2'],b['b2']))),'changed_words':sum(v['changed_words'] for v in tensors.values())}
    rounds=[]
    for k in (1,2,3):
        a=ROOT/'output/root_selected'/f'candidate_{k:02d}';b=ROOT/'output/saved_gate'/f'candidate_{k:02d}'
        with np.load(a/'SOLVER_OUTPUT.npz') as x,np.load(b/'SOLVER_OUTPUT.npz') as y:diff=float(np.max(np.abs(x['theta']-y['theta'])))
        row={'round':k,'F32_files_equal':(a/'CANDIDATE_FROZEN.safetensors').read_bytes()==(b/'CANDIDATE_FROZEN.safetensors').read_bytes(),
            'maximum_continuous_theta_difference':diff,'arms':{}}
        for name,d in [('A',a),('B',b)]:
            at=read(d/'ATTEMPT.json');ex=read(d/'CONTINUOUS_PRIMAL_DUAL_EXACT.json');sl=read(d/'SOLVER_RESULT.json')
            row['arms'][name]={'states':at['accumulated_states'],'groups':at['constraints']['groups'],'comparisons':at['constraints']['comparisons'],
                'total_constraints':at['constraints']['total_constraints'],'iterations':sl['iterations'],'solver_seconds':sl['wall_seconds'],
                'continuous_objective_gap_upper':float(F(ex['objective_gap_upper_exact'])),
                'minimum_actual_score_margin':float(unpack(at['actual_margin']['minimum_exact'])),
                'root_floor_pass':at['root_floor_pass'],'strata':compact(at['strata'])}
        rounds.append(row)
    result=read(ROOT/'output/RESULT.json');out={'candidate_sha256':sha(path.read_bytes()),'parameter_geometry':geometry,
        'teacher_ablation_rounds':rounds,'absolute_and_paired_root_statistics':compact(read(ROOT/'reporting/AGGREGATES.json')),
        'BP_exposure_matched':False,'BP_precision_old33':'FP64 raw','BP_precision_new128':'F32 storage/original FP64 arithmetic',
        'scientific_result_sha256':sha((ROOT/'output/RESULT.json').read_bytes()),'scientific_cost':result['cost'],
        'supervisor':read(ROOT/'SUPERVISOR_RESULT.json'),'exact_value_artifacts':'Full exact values and sign comparisons retained in private evidence',
        'all_failed_and_passed_candidates_retained':True,'new_alpha':0,'generalization_or_deployment_admission':False}
    save(ROOT/'PUBLIC_RESULT_SUMMARY.json',out)
    print(json.dumps({'geometry':geometry,'round_solver_seconds':[[x['arms'][a]['solver_seconds'] for a in ('A','B')] for x in rounds],
        'maximum_dual_gap':max(x['arms'][a]['continuous_objective_gap_upper'] for x in rounds for a in ('A','B'))}))
if __name__=='__main__':main()

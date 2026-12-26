from pathlib import Path
import hashlib,json,itertools,sys
import numpy as np
root=Path('/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-actual-v2-execution-v1/repo/research/pft_boundary_solver_20261214/continuation_20261220')
p=root/'output_margin/INPUTS.npz'
expected='012631f1a37f171431ae43dfaab762442f7b61552b0e3a255baa19e063360ff6'
assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
protocol=json.loads((root/'path_probability_actual_v2/PROTOCOL.json').read_text())
cases={}
with np.load(p,allow_pickle=False) as a:
 for case in protocol['cases']:
  prompt=np.array(a[case['prompt_key']],copy=True)
  target=np.array(a[case['target_key']],copy=True)
  assert prompt.shape==(128,) and prompt.dtype==np.int64
  assert target.tolist()==case['target_tokens'] and int(target[-1])==0 and np.count_nonzero(target==0)==1
  cases[case['id']]={'prompt':prompt,'target':target,'prompt_raw_bytes_sha256':hashlib.sha256(prompt.tobytes()).hexdigest()}
pairs=[]
for left,right in itertools.combinations(cases,2):
 a,b=cases[left],cases[right]
 assert np.array_equal(a['prompt'],b['prompt'])
 differing=[i for i in range(min(len(a['target']),len(b['target']))) if a['target'][i]!=b['target'][i]]
 assert differing
 i=differing[0]
 pairs.append({'left':left,'right':right,'prompts_equal_elementwise':True,'first_differing_target_position_1based':i+1,'left_token':int(a['target'][i]),'right_token':int(b['target'][i]),'shorter_ends_with_eos_at_divergence':bool((a['target'][i]==0 and i==len(a['target'])-1) or (b['target'][i]==0 and i==len(b['target'])-1))})
assert all(x['shorter_ends_with_eos_at_divergence'] for x in pairs)
assert hashlib.sha256(p.read_bytes()).hexdigest()==expected
out={'schema':'pft.same-prompt-exclusive-events-readback.v1','passed':True,'archive_sha256':expected,'numpy':np.__version__,'python':sys.version.split()[0],'actual_npz_members_read':6,'candidate_updates_read':0,'model_calls':0,'cases':{k:{'prompt_raw_bytes_sha256':v['prompt_raw_bytes_sha256'],'target_length':len(v['target'])} for k,v in cases.items()},'pairs':pairs,'necessary_probability_mass_constraint':'sum_i P_theta(Y=target_i including EOS|same prompt)<=1','registered_floor_each':0.95,'sum_registered_floors':2.85,'joint_floor_feasible_for_one_unchanged_conditioning':False,'scope':'Input compatibility audit only; no new candidate or model execution. Separate restored per-case models are valid independent editing tasks.'}
d=Path('/home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-prompt-conflict-readback-v2')
d.mkdir(exist_ok=False)
(d/'READBACK.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(out,ensure_ascii=False))

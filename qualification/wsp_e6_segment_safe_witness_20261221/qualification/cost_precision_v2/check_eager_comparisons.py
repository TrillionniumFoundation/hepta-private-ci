"""Rerun only the seven saved synthetic helper cases after eager comparison fix."""
import ast
import hashlib
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path
root=Path(__file__).resolve().parents[2]


def main():
    if not __debug__ or sys.flags.optimize != 0:raise RuntimeError('qualification assertions required')
    base=Path(__file__).resolve().parent
    protocol=json.loads((base/'PROTOCOL_FROZEN.json').read_text())
    for pin in protocol['inputs'].values():
        raw=Path(pin['path']).read_bytes();assert len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256']
    out=base/'execution_v1';out.mkdir();started,wall=time.process_time(),time.monotonic()
    source=root/'source/affine_dominance.py';tree=ast.parse(source.read_text())
    assignments=[node for node in ast.walk(tree) if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='good' for t in node.targets)]
    assert len(assignments)==1
    call=assignments[0].value
    assert isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id=='all'
    assert len(call.args)==1 and isinstance(call.args[0],ast.ListComp)
    sys.path.insert(0,str(root/'source'));import affine_dominance
    original=json.loads(Path(protocol['inputs']['saved_synthetic_cases']['path']).read_text());outcomes=[]
    for case,previous in zip(original['cases'],original['outcomes']):
        left={i:F(x) for i,x in enumerate(case['left'])};right={i:F(x) for i,x in enumerate(case['right'])}
        value=affine_dominance.unsafe_dominates_allowed(left,right,F(case.get('lower','0')),F(1),case['allowed'],case['b'])
        assert value==previous['result'];outcomes.append(dict(case=case['name'],result=value))
    assert len(outcomes)==7
    (out/'CASES_AND_RESULTS.json').write_text(json.dumps(outcomes,sort_keys=True,indent=2)+'\n')
    result=dict(status='PASS_EAGER_TWO_ENDPOINT_COMPARISONS',synthetic_helper_cases=7,
        eager_list_comprehension_AST_verified=True,all_previous_exact_outputs_unchanged=True,
        new_fake_children=0,new_actual_Q_forms=0,actual_scientific_input_reads=0,
        new_model_Actor_argmax_DP_solver_candidate_calls=0,
        cpu_seconds=time.process_time()-started,wall_seconds=time.monotonic()-wall)
    (out/'RESULT.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()

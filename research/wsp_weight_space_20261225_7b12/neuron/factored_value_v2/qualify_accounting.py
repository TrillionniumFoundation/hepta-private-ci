"""Source-equivalence and isolated guard-order qualification; no model imports."""
import ast
import hashlib
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'factored_value_v1'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def section(raw):
    tree=ast.parse(raw)
    main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    block=next(n for n in main.body if isinstance(n,ast.Try)).body
    start=next(i for i,n in enumerate(block) if isinstance(n,ast.AugAssign)
        and isinstance(n.target,ast.Subscript) and isinstance(n.target.slice,ast.Constant)
        and n.target.slice.value=='original_prior_constructions')+1
    end=next(i for i,n in enumerate(block) if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call)
        and isinstance(n.value.func,ast.Name) and n.value.func.id=='phase'
        and n.value.args and isinstance(n.value.args[0],ast.Constant)
        and n.value.args[0].value=='compile_full_control_program')
    return ast.Module(body=block[start:end],type_ignores=[])


def main():
    old=(OLD/'driver.py').read_bytes();new=(HERE/'driver.py').read_bytes()
    a=b"        counts['original_initial_state_calls']+=1\n        assert sum(prior,F(0))==1 and context.initial(world['public'])==world['states'][0]"
    b=b"        assert sum(prior,F(0))==1\n        counts['original_initial_state_calls']+=1\n        assert context.initial(world['public'])==world['states'][0]"
    assert old.count(a)==1 and old.replace(a,b)==new
    assert (OLD/'circuit.py').read_bytes()==(HERE/'circuit.py').read_bytes()
    observations=[]
    for version,raw in [('v1',old),('v2',new)]:
        for valid,prior in [(True,(F(1),F(0))),(False,(F(1),F(1)))]:
            counts=defaultdict(int);calls=[];world=dict(public={},states=[{}])
            def initial(public):calls.append(1);return world['states'][0]
            namespace=dict(counts=counts,prior=prior,F=F,context=SimpleNamespace(initial=initial),world=world)
            passed=True
            try:exec(compile(section(raw),'isolated-original-guard','exec'),namespace)
            except AssertionError:passed=False
            assert passed==valid and len(calls)==int(valid)
            expected=int(valid) if version=='v2' else 1
            assert counts['original_initial_state_calls']==expected
            observations.append(dict(version=version,valid_prior=valid,passed=passed,
                actual_initial_calls=len(calls),recorded_initial_calls=counts['original_initial_state_calls']))
    pins={name:pin((HERE/name).read_bytes()) for name in ('circuit.py','driver.py','qualify.py')}
    protocol=dict(schema='hepta-factored-inherited-qualification-protocol-v2',source_pins=pins,
        predecessor_protocol=pin((OLD/'SYNTHETIC_PROTOCOL.json').read_bytes()),
        unchanged_evaluator_and_exporter=True,driver_only_prior_guard_accounting_changed=True)
    previous=json.loads((OLD/'SYNTHETIC_QUALIFICATION.json').read_bytes())
    result=dict(schema='hepta-factored-inherited-qualification-v2',completed=True,
        predecessor_result=pin((OLD/'SYNTHETIC_QUALIFICATION.json').read_bytes()),
        previous_104_action_equalities_reused_without_reexecution=True,
        inherited_summary={k:previous[k] for k in ('all_legal_action_equalities','positive_homogeneity_checks','zero_mass_passed','export_verification')},
        guard_checks=observations,new_real_or_synthetic_value_evaluations=0,
        new_Actor_calls=0,new_gradients=0,new_world_reads=0)
    for name,value in [('SYNTHETIC_PROTOCOL.json',protocol),('SYNTHETIC_QUALIFICATION.json',result),
        ('ACCOUNTING_REVISION.json',dict(source=pin(Path(__file__).read_bytes()),old_driver=pin(old),new_driver=pin(new),
            sole_source_difference='separate prior sum assertion before initial-call counter and initial assertion',
            numerical_algorithm_changed=False,guard_checks=observations))]:
        with (HERE/name).open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':main()

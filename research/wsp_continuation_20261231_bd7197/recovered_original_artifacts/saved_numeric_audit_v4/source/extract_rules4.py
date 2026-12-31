"""Derive and attest unchanged original rule ASTs; this does not run them."""
import ast
import copy
import hashlib
from pathlib import Path
from shared4 import ORIGINAL,digest,durable_json


def main():
    source=ORIGINAL/'source/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/verify.py'
    if digest(source)!='78318298de8ba51b706ff36e775aeb1afea5341b33a514be11796f6e4d38c33a':
        raise ValueError('Original verifier source changed')
    module=ast.parse(source.read_text())
    function=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='verify')
    trial=next(n for n in function.body if isinstance(n,ast.Try))
    loop=trial.body[0]
    if not isinstance(loop,ast.For) or len(trial.body)!=9:raise ValueError('Unexpected original structure')
    canon=lambda n:ast.dump(n,annotate_fields=True,include_attributes=False)
    revised=copy.deepcopy(loop)
    revised.iter=ast.parse('((5,C.SCENARIOS[5]),)',mode='eval').body
    if [canon(n) for n in revised.body]!=[canon(n) for n in loop.body]:raise AssertionError('Rule body drift')
    inner=next(n for n in revised.body if isinstance(n,ast.For))
    inner.body.append(ast.parse('if j % 2 == 1:\n    checkpoint_pair(g,j//2,maximum_q_error,maximum_readout_error,report,counters)').body[0])
    final_nodes=copy.deepcopy(trial.body[4:])
    here=Path(__file__).resolve().parent
    for name,nodes in [('original_tail_rules.py',[revised]),('original_final_rules.py',final_nodes)]:
        text=ast.unparse(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])))+'\n'
        compile(text,str(here/name),'exec')
        with (here/name).open('x') as f:f.write(text)
    value=dict(schema='hepta.saved-audit-rule-derivation.v4',original_verify_sha256=digest(source),
        original_loop_body_ast_sha256=hashlib.sha256('\n'.join(canon(n) for n in loop.body).encode()).hexdigest(),
        unchanged_final_rules_ast_sha256=hashlib.sha256('\n'.join(canon(n) for n in trial.body[4:]).encode()).hexdigest(),
        tail_control_changes='outer iterator fixed to original index 5; additive checkpoint after each completely verified mirror pair',
        all_original_row_assertions_unchanged_and_in_original_order=True,
        source_files={n:digest(here/n) for n in ['original_tail_rules.py','original_final_rules.py']},
        omitted_original_global_counter_assertions='replaced by explicit actual-new and logical-unique accounting',
        scientific_calls=0)
    durable_json(here/'RULE_DERIVATION.json',value,exclusive=True)


if __name__=='__main__':main()

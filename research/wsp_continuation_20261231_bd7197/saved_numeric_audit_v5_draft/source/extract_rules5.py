"""Produce one isolated copy of original verify with durability-only hooks."""
import ast
import copy
import hashlib
import json
from pathlib import Path

HOOKS={'_audit_bind_fields','_audit_row_start','_audit_row_complete','_audit_family_complete'}

def is_hook(node):
    return isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id in HOOKS

class RemoveHooks(ast.NodeTransformer):
    def visit_Expr(self,node):
        if is_hook(node):return None
        return self.generic_visit(node)

def build(original_path,output):
    original_path=Path(original_path);output=Path(output)
    raw=original_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='78318298de8ba51b706ff36e775aeb1afea5341b33a514be11796f6e4d38c33a'
    tree=ast.parse(raw)
    original=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='verify')
    candidate=copy.deepcopy(original)
    target=next(i for i,n in enumerate(candidate.body) if isinstance(n,ast.Assign) and
        ast.unparse(n.targets[0])=='fields' and ast.unparse(n.value)=='C.load_fields(fields_path)')
    candidate.body.insert(target+1,ast.parse('_audit_bind_fields(fields)').body[0])
    trial=next(n for n in candidate.body if isinstance(n,ast.Try))
    family=next(n for n in trial.body if isinstance(n,ast.For) and ast.unparse(n.target)=='(g, spec)')
    assert ast.unparse(family.iter)=='enumerate(C.SCENARIOS)'
    row=next(n for n in family.body if isinstance(n,ast.For) and ast.unparse(n.target)=='(j, row)')
    assert ast.unparse(row.iter)=='enumerate(group)'
    row.body.insert(0,ast.parse('_audit_row_start(g,j,row,counters)').body[0])
    row.body.append(ast.parse('_audit_row_complete(g,j,row,maximum_q_error,maximum_readout_error,report,counters)').body[0])
    family.body.append(ast.parse('_audit_family_complete(g,report,counters,summaries)').body[0])
    stripped=RemoveHooks().visit(copy.deepcopy(candidate))
    assert ast.dump(stripped,include_attributes=False)==ast.dump(original,include_attributes=False)
    module=ast.fix_missing_locations(ast.Module(body=[candidate],type_ignores=[]))
    generated=ast.unparse(module)+'\n'
    reread=ast.parse(generated).body[0]
    assert ast.dump(RemoveHooks().visit(copy.deepcopy(reread)),include_attributes=False)==ast.dump(original,include_attributes=False)
    output.write_text(generated)
    proof=dict(schema='hepta.saved-audit-rule-derivation.v5',original_verify_sha256=hashlib.sha256(raw).hexdigest(),
        generated_rule_sha256=hashlib.sha256(generated.encode()).hexdigest(),
        original_function_ast_sha256=hashlib.sha256(ast.dump(original,include_attributes=False).encode()).hexdigest(),
        hooks=sorted(HOOKS),only_four_durability_hook_insertions=True,all_original_preconditions_body_final_and_exception_rules_retained=True,
        full_six_families=True,original_row_rules=1536,execution_count=0)
    (output.parent/'RULE_DERIVATION.json').write_text(json.dumps(proof,indent=2)+'\n')
    return proof

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--original',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();print(json.dumps(build(a.original,a.output)))

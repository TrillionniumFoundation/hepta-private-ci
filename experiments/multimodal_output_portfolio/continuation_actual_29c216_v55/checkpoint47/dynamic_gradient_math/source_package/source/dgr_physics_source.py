"""Independent AST coefficient check against the original forward expression.

This is a source-relation check, not an execution or F64 error proof. It never
imports qvi_batch, the JVP, a model, or a producer. The two mutants are AST data.
"""
import ast
import copy
from hashlib import sha256


def need(ok, text):
    if not ok:
        raise ValueError(text)


def tree(raw):
    need(type(raw) is bytes and len(raw) <= 256 << 10, 'Complete bounded original source')
    result = ast.parse(raw)
    need(sum(1 for _ in ast.walk(result)) <= 20000, 'Finite source AST')
    return result


def spelling(node):
    return ast.dump(node, include_attributes=False)


def assignment(root, function, name):
    functions = [n for n in root.body if isinstance(n, ast.FunctionDef) and n.name == function]
    need(len(functions) == 1, 'One complete registered source function')
    found = [n.value for n in ast.walk(functions[0]) if isinstance(n, ast.Assign)
             and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name]
    need(len(found) == 1, 'One original assignment: ' + name)
    return found[0]


def coefficient(expr, atom):
    """Laurent polynomial in the symbolic SCALE multiplying exactly one atom."""
    def scale(node):
        return ((isinstance(node, ast.Name) and node.id == 'SCALE')
                or (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                    and node.value.id == 'q' and node.attr == 'SCALE'))
    if spelling(expr) == spelling(atom):
        return {0: 1}
    if not any(spelling(n) == spelling(atom) for n in ast.walk(expr)):
        return {}
    need(isinstance(expr, ast.BinOp), 'Registered linear source context')
    if isinstance(expr.op, (ast.Add, ast.Sub)):
        result = coefficient(expr.left, atom); right = coefficient(expr.right, atom)
        sign = -1 if isinstance(expr.op, ast.Sub) else 1
        for degree, value in right.items():
            result[degree] = result.get(degree, 0) + sign * value
        return {k: v for k, v in result.items() if v}
    need(isinstance(expr.op, ast.Div) and scale(expr.right), 'Only a declared SCALE divisor')
    return {k - 1: v for k, v in coefficient(expr.left, atom).items()}


def verify(qvi_bytes, jvp_bytes, old_draft_bytes):
    qvi, jvp, old = tree(qvi_bytes), tree(jvp_bytes), tree(old_draft_bytes)
    call_defs = [n.value for n in qvi.body if isinstance(n, ast.Assign)
                 and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'CALL']
    need(len(call_defs) == 1 and isinstance(call_defs[0], ast.BinOp)
         and isinstance(call_defs[0].op, ast.Div) and isinstance(call_defs[0].right, ast.Name)
         and call_defs[0].right.id == 'SCALE', 'Original CALL is already normalized once')
    original = assignment(qvi, 'step', 'observations')
    need(isinstance(original, ast.Call) and isinstance(original.args[0], ast.Tuple)
         and len(original.args[0].elts) == 2, 'Original two-observation tuple')
    original_c = original.args[0].elts[0]
    active = ast.parse('state.active @ CALL', mode='eval').body
    tangent_atom = ast.parse('dactive @ q.CALL', mode='eval').body
    original_coefficient = coefficient(original_c, active)
    current = assignment(jvp, 'trace_direction', 'dc')
    need(original_coefficient == {0: 1} and coefficient(current, tangent_atom) == original_coefficient,
         'Derivative of original active linear term retains CALL without a second SCALE')
    mutants = (('preserved_pre_freeze_double_scale', assignment(old, 'trace_direction', 'dc')),
               ('extra_outer_SCALE', ast.BinOp(left=copy.deepcopy(current), op=ast.Div(),
                                               right=ast.parse('q.SCALE', mode='eval').body)))
    rejected = []
    for name, mutant in mutants:
        bad = coefficient(mutant, tangent_atom)
        need(bad != original_coefficient, 'Deterministic wrong-scale AST must be rejected')
        rejected.append({'name': name, 'coefficient': sorted(bad.items()), 'rejected': True})
    return {'schema': 'ndu.dynamic-share.physics-source-scale-relations.v1',
        'source_sha256': {'qvi': sha256(qvi_bytes).hexdigest(), 'jvp': sha256(jvp_bytes).hexdigest(),
                          'old_draft': sha256(old_draft_bytes).hexdigest()},
        'reference_coefficient': sorted(original_coefficient.items()), 'negatives': rejected,
        'negative_count': 2, 'candidate_or_math_executions': 0,
        'full_physical_numerical_relation_proved': False, 'primitive_error_bound': None}

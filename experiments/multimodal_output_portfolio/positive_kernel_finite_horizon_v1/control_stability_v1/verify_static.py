"""Metadata and AST only. Does not import either proposed Python module."""
import ast
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHECKS = []


def check(name, ok):
    CHECKS.append({'name': name, 'passed': bool(ok)})
    if not ok:
        raise AssertionError(name)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2)+'\n').encode()
    path = ROOT/name
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise IOError('Static metadata readback')
    return {'path': str(path), 'bytes': len(raw), 'sha256': digest(raw)}


def main():
    entries = []
    trees = {}
    for path in sorted((ROOT/'source').glob('*.py')):
        raw = path.read_bytes()
        check('nonempty:'+path.name, bool(raw))
        tree = ast.parse(raw, filename=str(path))
        compile(tree, str(path), 'exec', dont_inherit=True)
        trees[path.name] = tree
        entries.append({'name': path.relative_to(ROOT).as_posix(), 'bytes': len(raw), 'sha256': digest(raw)})
        imports = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
        check('stdlib_fraction_only:'+path.name, imports == ['fractions']
              and not any(isinstance(node, ast.Import) for node in ast.walk(tree)))
        check('no_module_level_execution:'+path.name,
              all(isinstance(node, (ast.Expr, ast.ImportFrom, ast.Assign, ast.FunctionDef)) for node in tree.body)
              and all(isinstance(node.value, ast.Constant) for node in tree.body if isinstance(node, ast.Expr)))
    check('exact_two_proposed_modules', set(trees) == {'control_certificates.py', 'proposed_cases.py'})
    core_functions = {n.name:n for n in trees['control_certificates.py'].body if isinstance(n, ast.FunctionDef)}
    forbidden = {'open', 'exec', 'eval', '__import__', 'compile', 'exp', 'log', 'Popen', 'run', 'system'}
    for node in ast.walk(trees['control_certificates.py']):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr if isinstance(node.func, ast.Attribute) else '?'
            check('no_forbidden_call:%s:%d' % (name, node.lineno), name not in forbidden)
    calls = []
    for node in trees['proposed_cases.py'].body:
        if not isinstance(node, ast.FunctionDef):
            continue
        check('fixed_factory_body:'+node.name, len(node.body) == 1 and isinstance(node.body[0], ast.Return)
              and isinstance(node.body[0].value, ast.Tuple))
        for case in node.body[0].value.elts:
            check('literal_case_dictionary', isinstance(case, ast.Dict))
            fields = {k.value:v for k,v in zip(case.keys,case.values)}
            identity, function = fields['id'].value, fields['function'].value
            args = fields['args']
            check('known_operator:'+identity, function in core_functions and isinstance(args, ast.Tuple))
            target = core_functions[function]
            check('arity:'+identity, len(target.args.args)-len(target.args.defaults) <= len(args.elts) <= len(target.args.args))
            calls.append({'id': identity, 'function': function, 'factory': node.name,
                          'expected_exception': fields['expected_exception'].value if 'expected_exception' in fields else None})
    check('unique_case_ids', len({c['id'] for c in calls}) == len(calls) == 16)
    check('twelve_positive_four_reject', sum(c['factory']=='positive_cases' for c in calls)==12
          and sum(c['factory']=='reject_cases' for c in calls)==4)
    protocol = json.loads((ROOT/'PROTOCOL.json').read_bytes())
    check('protocol_counts', protocol['future_operator_matrix']['positive_operator_requests']==12
          and protocol['future_operator_matrix']['expected_reject_requests']==4
          and protocol['future_operator_matrix']['operator_requests_total']==16)
    for pin in json.loads((ROOT/'SOURCE_PINS.json').read_bytes())['pins']:
        raw = Path(pin['path']).read_bytes()
        check('old_original_unchanged:'+pin['path'], len(raw)==pin['bytes'] and digest(raw)==pin['sha256'])
    source_names = ['source/control_certificates.py', 'source/proposed_cases.py', 'THEORY_ZH.md',
                    'TRAINING_INTERFACE_ZH.md', 'PROTOCOL.json', 'SOURCE_PINS.json', 'MANUAL_KL_PEER.json']
    manifest = []
    for name in source_names:
        raw = (ROOT/name).read_bytes()
        check('deliverable_nonempty:'+name, len(raw)>0)
        manifest.append({'name': name, 'bytes': len(raw), 'sha256': digest(raw)})
    mf = write('SOURCE_MANIFEST.json', {'schema':'ndu.control-stability.source-manifest.v1','count':len(manifest),'members':manifest})
    report = {'schema':'ndu.control-stability.static-only.v1','passed':True,'conditions':len(CHECKS),
              'python_AST_and_compile_only':2,'candidate_imports':0,'candidate_function_calls':0,
              'numerical_case_executions':0,'original_scientific_reruns':0,'source_manifest':mf,
              'proposed_operator_matrix':calls,'checks':CHECKS}
    pin = write('STATIC_REPORT.json', report)
    print(json.dumps({'passed': True, 'static_conditions': len(CHECKS), 'manifest': mf, 'report': pin}, sort_keys=True))


if __name__ == '__main__':
    main()

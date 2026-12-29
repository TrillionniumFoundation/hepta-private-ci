"""Root source identity and unchanged arithmetic checks, no candidate import."""
from pathlib import Path
import ast
import hashlib
import json

B = Path(__file__).resolve().parent
N = B / 'ndu_actor72_composed_recovery_consumer_v1'
O = B / 'ndu_actor72_hard_generation_profile_v1/full_profile_v2r1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    checks = []
    def check(name, condition):
        checks.append({'name': name, 'passed': bool(condition)})
        if not condition:
            raise AssertionError(name)
    packet_raw = (N / 'SOURCE_PACKET.json').read_bytes()
    check('frozen source packet', pin(packet_raw) == {
        'bytes': 707761, 'sha256': '9a3d61fc81a9002e75d2c21eccca9514616201b6d7c1d1267e716d4bca7ed2cc'})
    packet = json.loads(packet_raw)
    ast_count = 0
    for part, key, manifest_name, expected in (
        ('source', 'science_files', 'SOURCE_MANIFEST.json', 67),
        ('execution', 'executor_files', 'EXECUTOR_MANIFEST.json', 5)):
        files = packet[key]
        check(part + ' member count', len(files) == expected)
        mf = json.loads((N / part / manifest_name).read_text())['files']
        check(part + ' exact manifest members', set(mf) | {manifest_name} == set(files))
        for path, content in files.items():
            raw = (N / part / path).read_bytes()
            check(part + '/' + path + ' full original', raw == content.encode())
            if path != manifest_name:
                check(part + '/' + path + ' manifest', pin(raw) == mf[path])
            if path.endswith('.py'):
                compile(ast.parse(raw, filename=path), path, 'exec')
                ast_count += 1
    inherit = json.loads((N / 'source/bindings/NUMERIC_INHERITANCE.json').read_text())
    for path, expected in inherit['unchanged_files'].items():
        old = (O / 'source' / path).read_bytes()
        new = (N / 'source' / path).read_bytes()
        check('unchanged arithmetic ' + path, old == new and pin(new) == expected)
    for path, excluded in [('source/actor72_hard_cache.py', {'_admission'}),
                           ('runner/a72_consumer.py', {'verify_consumer'})]:
        left = ast.parse((O / 'source' / path).read_text())
        right = ast.parse((N / 'source' / path).read_text())
        if path == 'source/actor72_hard_cache.py':
            check('explicit admission docstring correction', ast.get_docstring(left).replace(
                'Externally verified normal/archive evidence is mandatory.',
                'Original failed G plus successful complete independent readback evidence is mandatory.') == ast.get_docstring(right))
            left.body = left.body[1:]
            right.body = right.body[1:]
        def kept(tree):
            return [ast.dump(node, include_attributes=False) for node in tree.body
                    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name not in excluded]
        check(path + ' full remaining AST', kept(left) == kept(right))
    for path, count in [('runner/a72g_readback.py', 1), ('runner/a72_prior_generation.py', 2),
                         ('runner/a72_consumer.py', 1)]:
        old = (O / 'source' / path).read_text()
        fixed = (N / 'field_fix_proposals' / path).read_text()
        variable = 'cap["manifest"]' if path.endswith('a72_consumer.py') else 'm'
        needle = variable + '["manifest_sha256"]'
        check('field correction ' + path, old.count(needle) == count and
              old.replace(needle, variable + '["frame"]["manifest_sha256"]') == fixed)
    check('56 source AST compilations', ast_count == 56)
    request = json.loads((N / 'templates/PENDING_SCIENCE_REQUEST.json').read_text())
    check('bounded new consumer request', request['timeout_seconds'] == 150 and
          request['memory_max_bytes'] == 2 << 30 and request['cpu_quota_percent'] == 100 and
          request['idempotency_key'] == 'ndu-actor72-composed-cache-consumer-first-q1-29c216-20261226' and
          'consume' in request['args'] and 'generate' not in request['args'])
    out = B / 'root_composed_consumer_source_review_v1'
    out.mkdir(exist_ok=True)
    result = {'schema': 'ndu.actor72.composed-source.root-review.v1', 'passed': True,
              'checks': checks, 'checks_passed': len(checks), 'AST_only': ast_count,
              'source_packet': pin(packet_raw), 'candidate_imports': 0,
              'new_generation_C_native_target_codec_calls': 0,
              'actual_C_result_or_gain_claimed': False,
              'reader_correction': 'The first root reader compared the changed admission docstring as numeric AST; the second assumed the same variable name at all four field accesses. Both attempts and failures are retained. The final reader checks the exact one-line docstring change and exact per-file variable spelling, with the complete remaining arithmetic AST unchanged. No scientific execution was retried.',
              'semantic_review': ['Original failed G remains failed with exact known post-return failure.',
                                  'Distinct successful read-only normal, full original archives and all seven reports are required.',
                                  'Only after both evidence layers are checked are original five typed returns restored.',
                                  'Hard-cache admission changes; CE/support/all other arithmetic remain unchanged.',
                                  'Pending templates still require actual root publication and full readback binding.']}
    (out / 'ROOT_SOURCE_REVIEW.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': True, 'checks': len(checks), 'AST_only': ast_count,
                      'output': str(out / 'ROOT_SOURCE_REVIEW.json')}))


if __name__ == '__main__':
    main()

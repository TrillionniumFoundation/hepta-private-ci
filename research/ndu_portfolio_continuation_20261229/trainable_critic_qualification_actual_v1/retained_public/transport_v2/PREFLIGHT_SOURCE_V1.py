"""Independent stdlib readback of concrete bytes/AST/CLI; never imports task modules."""
import ast
import base64
import hashlib
import json
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve(strict=True).parent
BUNDLE = ROOT / 'bundle_v1'
checks = []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(label, value, detail=None):
    checks.append({'check': label, 'passed': bool(value), 'detail': detail})
    if not value:
        raise ValueError(label)


def read(path):
    check('regular:' + str(path), path.is_file() and not path.is_symlink())
    return path.read_bytes()


def constants(tree):
    result = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                result[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    return result


def main():
    source = read(BUNDLE / 'source.py')
    public_tree = ast.parse(source)
    c = constants(public_tree)
    check('public source exact cap', len(source) <= 262144, pin(source))
    dec = zlib.decompressobj()
    packet_raw = dec.decompress(base64.b64decode(c['ENCODED'], validate=True), 1048577)
    check('bounded complete packet', len(packet_raw) <= 1048576 and dec.eof
          and not dec.unused_data and not dec.unconsumed_tail)
    check('packet identity literal', pin(packet_raw)['sha256'] == c['PACKET_SHA256'])
    check('packet original exact', packet_raw == read(BUNDLE / 'PACKET.json'))
    packet = json.loads(packet_raw)
    check('packet v2', packet['schema'] == 'hepta.trainable42.public-source-packet.v2')
    payload = {}
    for row in packet['files']:
        check('unique member:' + row['path'], row['path'] not in payload)
        raw = row['text'].encode('utf-8')
        check('member exact:' + row['path'], pin(raw) == {k: row[k] for k in ('bytes', 'sha256')})
        payload[row['path']] = raw
    run_raw = read(BUNDLE / 'RUN_FREEZE_V1.json')
    check('run triple exact', run_raw == payload['RUN_FREEZE_V1.json']
          and pin(run_raw)['sha256'] == c['RUN_SHA256'])
    run = json.loads(run_raw)
    check('one fresh request', run['request_id'] == 'ndu-trainable42-ca8ebade3ce1-v1'
          and run['maximum_scientific_executions'] == 1 and run['automatic_retries'] == 0)
    expected = {'RUN_FREEZE_V1.json'}
    for field, prefix in [('source_originals', 'science_source/'), ('transport_files', 'transport/'),
                          ('transport_support_files', 'transport/'), ('prerequisites', 'prerequisites/')]:
        for name, identity in run[field].items():
            key = prefix + name
            expected.add(key)
            check('RUN member:' + key, pin(payload[key]) == identity)
            if field == 'source_originals':
                check('original science:' + name, payload[key] == read(ROOT / 'source_originals' / name))
            elif field in ('transport_files', 'transport_support_files'):
                check('original transport:' + name, payload[key] == read(ROOT / name))
    check('exact seventy payloads', set(payload) == expected and len(payload) == 70)
    science_freeze = json.loads(payload['science_source/SOURCE_FREEZE_V1.json'])
    check('45/49 original scientific files', len(science_freeze['files']) == 45
          and len(run['source_originals']) == 49)
    for row in science_freeze['files']:
        raw = payload['science_source/' + row['path']]
        identity = {**pin(raw), 'lines': len(raw.splitlines()), 'git_blob_sha1': hashlib.sha1(
            b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}
        check('scientific freeze:' + row['path'], all(row[k] == v for k, v in identity.items()))
    template = payload['transport/PUBLIC_ENTRY.py.in'].decode('utf-8')
    for key, value in {'__PACKET_SHA256__': c['PACKET_SHA256'], '__RUN_SHA256__': c['RUN_SHA256'],
                       '__PACKET_BASE64_ZLIB__': c['ENCODED']}.items():
        check('single template marker:' + key, template.count(key) == 1)
        template = template.replace(key, value)
    check('independent public entry reproduction', template.encode('utf-8') == source)
    ast_rows = []
    for name, raw in payload.items():
        if name.endswith('.py'):
            tree = ast.parse(raw, filename=name)
            ast_rows.append({'path': name, 'top_level_nodes': len(tree.body), **pin(raw)})
    contract = constants(ast.parse(payload['science_source/science_repo/trainable_critic_qualification_v1/q_contract.py']))
    pos, neg = contract['POSITIVE_IDS'], contract['NEGATIVE_SPECS']
    names = set(contract['TOP_FILES'])
    cases = list(pos) + [r[0] for r in neg]
    names |= {'cases/' + n + '/' + p + '.json' for n in cases for p in ('ENTERED', 'OBSERVED')}
    names |= {'partial/candidate_' + format(i, '02d') + '.json' for i in range(1, 33)}
    names |= {'reference/' + n + '/' + p + '.json' for n in pos for p in ('ENTERED', 'OBSERVED')}
    names |= {'partial/reference_' + format(i, '02d') + '.json' for i in range(1, 11)}
    check('134 literal names exactly bound', len(names) == 134 and run['normal_science_paths'] == sorted(names))
    check('32 and 10 literal identities', run['positive_ids'] == list(pos)
          and run['negative_specs'] == [list(x) for x in neg] and len(cases) == 32 and len(pos) == 10)
    check('single frozen scientific command', run['science_argv_template'] == ['{PYTHON}', '-B', '-I',
          '{SOURCE}/RUN_QUALIFICATION.py', '--source-root', '{SOURCE}', '--source-freeze',
          '{SOURCE}/SOURCE_FREEZE_V1.json', '--source-freeze-sha256',
          'e223c2aafdb38e30a75eff0ba113ad7402476c697ce8f1feff2d0a5de3d600ee', '--output', '{OUTPUT}'])
    env = json.loads(payload['prerequisites/TRAINABLE42_ENVIRONMENT.json'])
    check('real observed Python available', env['python312_available'] is True
          and run['python_binary'] == env['python312_candidates'][0]
          and c['PYTHON'] == run['python_binary']['path']
          and c['PYTHON_BYTES'] == run['python_binary']['bytes']
          and c['PYTHON_SHA256'] == run['python_binary']['sha256'])
    check('reused supervisor byte exact', pin(payload['transport/completion_supervisor.py'])['sha256']
          == 'acb21fda4d9f7b9c8bc6ab4ef8d1224dc808c6b61f2ebb364002a450e9841048')
    driver = ast.parse(payload['transport/transport_driver.py'])
    calls = [n for n in ast.walk(driver) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and isinstance(n.func.value, ast.Name) and n.func.value.id == 'supervisor' and n.func.attr == 'supervise']
    check('one supervise call site only', len(calls) == 1)
    binding_caps = constants(ast.parse(payload['transport/transport_binding.py']))['CAPS']
    check('identical literal resource caps', run['caps'] == binding_caps)
    caps = run['caps']
    check('original scientific caps preserved', caps['phase_seconds'] == 240 and caps['as_bytes'] == 536870912
          and caps['science_file_bytes'] == 2097152 and caps['science_bytes'] == 33554432
          and caps['science_files'] == 135 and caps['cpu_affinity'] == 1)
    check('ordered time headroom', 240 < caps['supervisor_deadline_seconds'] == 260
          < caps['tree_seconds'] == 270 < caps['driver_seconds'] == 285 < caps['provider_seconds'] == 300)
    static = sum(len(v) for v in payload.values())
    check('conservative static capacity', static + 1048576 + 262144 <= 2097152)
    check('measured static capacity', static + len(packet_raw) + len(source) <= 2097152)
    plan = json.loads(read(BUNDLE / 'PLAN_INVOCATION_V1.json'))
    execute = json.loads(read(BUNDLE / 'EXECUTE_INVOCATION_V1.json'))
    collect = json.loads(read(BUNDLE / 'COLLECT_INVOCATION_V1.json'))
    check('normal public request and timeout', plan['args'][plan['args'].index('--request-id') + 1] == run['request_id']
          and plan['args'][plan['args'].index('--timeout') + 1] == '300'
          and plan['args'][plan['args'].index('--colab-resource-profile') + 1] == run['formal_provider_profile'])
    check('same request execute', execute['args'] == ['execute', '--request-id', run['request_id']])
    check('same request bounded collect', collect['args'] == ['collect', '--request-id', run['request_id'],
          '--max-bytes', str(caps['collect_with_platform_logs_bytes'])])
    check('three exact declared artifacts', [plan['args'][i + 1] for i, x in enumerate(plan['args'])
          if x == '--artifact'] == run['artifact_names'])
    build = json.loads(read(BUNDLE / 'BUILD_RECEIPT_V1.json'))
    check('build before/after exact', build['inputs_before'] == build['inputs_after'])
    for name, identity in build['inputs_before'].items():
        check('current original:' + name, pin(read(Path(name))) == identity)
    report = {'schema': 'hepta.trainable42.independent-runtime-preflight.v1', 'passed': True,
              'checks': checks, 'check_count': len(checks), 'source': pin(source), 'run': pin(run_raw),
              'packet': pin(packet_raw), 'ast': ast_rows, 'packet_members': len(payload),
              'static_actual_bytes': static + len(packet_raw) + len(source),
              'scientific_calls': 0, 'candidate_imports': 0, 'reference_imports': 0,
              'provider_calls': 0, 'real_environment_binding_required_again_at_launch': True,
              'scope': 'Pure metadata/AST before the one authorized scientific execution. No success of scientific cases inferred.'}
    out = ROOT / 'PREFLIGHT_READBACK_V1.json'
    raw = (json.dumps(report, sort_keys=True, indent=2) + '\n').encode()
    with out.open('xb') as stream:
        stream.write(raw)
    check('preflight output exact', out.read_bytes() == raw)
    print(json.dumps({'path': str(out), **pin(raw), 'checks': report['check_count'],
                      'AST': len(ast_rows), 'passed': True, 'scientific_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()

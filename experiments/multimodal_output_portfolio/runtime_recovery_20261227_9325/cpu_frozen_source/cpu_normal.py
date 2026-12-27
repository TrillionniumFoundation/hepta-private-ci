"""Original normal-process and metadata qualification admission; no ML import."""
from pathlib import Path
import re
from gpu_io import checked, descriptor, need, parse, stable


def external(record, cap):
    need(type(record) is dict and {'path', 'bytes', 'sha256'} <= set(record), 'Complete external original descriptor')
    return checked(Path(record['path']), record, cap)


def tool(raw):
    value = parse(raw)
    need(type(value) is dict, 'Original normal object')
    if 'content' in value:
        need(not value.get('isError'), 'Original normal tool did not fail')
        if value.get('structuredContent') is not None:
            value = value['structuredContent']
        else:
            texts = [x['text'] for x in value['content'] if x.get('type') == 'text']
            need(len(texts) == 1, 'One original normal JSON text')
            value = parse(texts[0])
    need(type(value) is dict, 'Structured original normal result')
    return value


def normal(records, *, expected_job, expected_key, expected_request=None):
    need(type(expected_job) is str and re.fullmatch(r'[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}', expected_job), 'Actual normal job identity')
    need(set(records) == {'request', 'start', 'status', 'logs'}, 'Four complete actual normal controls')
    raw = {k: external(v, 20 << 20) for k, v in records.items()}
    request = parse(raw['request'])
    start, status, logs = (tool(raw[k]) for k in ('start', 'status', 'logs'))
    need(request['idempotency_key'] == expected_key and start['job']['id'] == expected_job
         and status['job_id'] == logs['job_id'] == expected_job and start['launch']['ok'] is True
         and status['state'] == 'succeeded' and status['exit_code'] == 0
         and all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
         and all(status[k] is False for k in ('automatic_retry', 'timed_out', 'cancelled')),
         'Original complete normal success and durable publication')
    for name in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        need(start['job'][name] == request[name], 'Actual start agrees with original request: ' + name)
    if expected_request is not None:
        need(request == expected_request, 'Exact frozen normal invocation including resource limits')
    streams = {}
    for name in ('stdout', 'stderr'):
        row = logs[name]; body = bytes.fromhex(row['bytes_hex'])
        need(row['offset'] == 0 and row['next_offset'] == row['size'] == len(body)
             and row['eof'] is True and row['text'].encode('utf-8') == body
             and status['log_bytes'][name] == {'seen': len(body), 'stored': len(body)}
             and status['log_errors'][name] is None and status['log_synced'][name] is True
             and status['log_truncated'][name] is False, 'Original complete durable normal ' + name)
        streams[name] = body
    return {'request': request, 'job_id': expected_job, 'originals': {k: descriptor(v) for k, v in raw.items()},
            'streams': streams}


def verify_environment_words(environment, requirement):
    need(environment['python'] == requirement['python'] and environment['packages'] == requirement['packages']
         and environment['transformers_sources'] == requirement['transformers_sources']
         and environment['device'] == 'cpu' and environment['cuda_device_access'] is False,
         'Exact existing CPU interpreter, all packages and eleven source identities')
    originals = environment['original_transformer_sources']
    need(set(originals) == set(requirement['transformers_sources']) and len(originals) == 11,
         'Full original ten sources and explicit image processor')
    for name, record in originals.items():
        raw = record['original_utf8'].encode('utf-8')
        need(descriptor(raw) == {k: record[k] for k in ('bytes', 'sha256')}
             == requirement['transformers_sources'][name], 'Complete environment source text: ' + name)
    need(type(environment['affinity']) is list and len(environment['affinity']) == 1
         and type(environment['affinity'][0]) is int, 'One CPU during actual environment observation')
    return True


def expected_assets(source):
    """Frozen complete SHA/Git identities already observed on the existing fifteen files."""
    raw = stable(Path(source) / 'ASSET_REQUIREMENT.json', 65536)
    record = parse(raw)
    need(record['schema'] == 'ndu.cpu28.existing-assets.v1' and len(record['assets']) == 15,
         'Fixed previously observed complete fifteen-asset contract')
    return record['assets']


def admit_environment_actual(binding, source, source_sha):
    """Read saved metadata only. No import of Torch, Transformers, model, or payload."""
    source = Path(source)
    need(binding['schema'] == 'ndu.cpu28.environment-actual.v1'
         and binding['source_manifest_sha256'] == source_sha, 'New explicit CPU environment evidence')
    plan = parse(stable(source / 'CPU_PLAN.json', 65536))
    expected = parse(stable(source / 'ENVIRONMENT_REQUEST.template.json', 1 << 20))
    expected['args'] = [source_sha if x == '$SOURCE_MANIFEST_SHA256' else x for x in expected['args']]
    admitted = normal(binding['normal'], expected_job=binding['job_id'],
                      expected_key=expected['idempotency_key'], expected_request=expected)
    names = {'result', 'process', 'environment', 'source_before', 'source_after'}
    need(set(binding['originals']) == names, 'Five full environment qualification originals')
    raw = {k: external(v, 2 << 20) for k, v in binding['originals'].items()}
    data = {k: parse(v) for k, v in raw.items()}
    result, process = data['result'], data['process']
    need(result['schema'] == 'ndu.cpu28.environment-ready.v1' and result['passed'] is True
         and result['backend'] == 'desktop-cpu-f32' and result['normal_job'] == admitted['job_id']
         and result['source_manifest_sha256'] == source_sha
         and process['passed'] is True and process['error'] is None and process['finalization_errors'] == [],
         'Complete actual CPU environment result and process')
    need(parse(admitted['streams']['stdout']) == {'passed': True, 'result': descriptor(raw['result'])}
         and admitted['streams']['stderr'] == b'', 'Actual normal bytes name the exact saved metadata result')
    requirement_raw = stable(source / 'ENVIRONMENT_REQUIREMENT.json', 65536)
    requirement = parse(requirement_raw)
    need(result['environment_requirement'] == descriptor(requirement_raw)
         and result['environment'] == data['environment'], 'Original environment return and requirement binding')
    verify_environment_words(data['environment'], requirement)
    mf = parse(stable(source / 'SOURCE_MANIFEST.json', 1 << 20))
    actual = {'same': True, 'source_manifest_sha256': source_sha, 'files': mf['files']}
    need(data['source_before'] == data['source_after'] == actual, 'All frozen source bytes before and after metadata work')
    need(result['model_api'] == descriptor(stable(source / 'MODEL_API.original.json', 1 << 20))
         and result['model_root'] == plan['model_root']
         and {name: {k: row[k] for k in ('bytes', 'sha256')} for name, row in result['assets'].items()} == expected_assets(source)
         and result['actual_environment_sources'] == 11
         and all(result[k] == 0 for k in ('model_loads', 'foundation_forwards', 'target_or_media_reads',
                                         'cuda_initializations', 'downloads')),
         'Actual full model file hashing with zero encoder/scientific calls')
    return {'schema': 'ndu.cpu28.environment-admission.v1', 'passed': True,
            'source_manifest_sha256': source_sha, 'normal_job': admitted['job_id'],
            'normal_originals': admitted['originals'], 'originals': {k: descriptor(v) for k, v in raw.items()},
            'environment': data['environment'], 'assets': result['assets'],
            'model_loads': 0, 'new_target_reads': 0, 'not_a_28_forward_success_claim': True}

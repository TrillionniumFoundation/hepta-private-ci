"""Exact desktop-only paths and normal requests. No service or model invocation."""
from pathlib import Path
from desktop_io import SOURCE, REMOTE, canonical, need, parse, path, pin, read, SHA
from desktop_placement import shape as placement_shape

# Actual successful preparation origin, distinct from this new execution source.
PREPARATION_REMOTE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4')
PREPARATION_SOURCE = PREPARATION_REMOTE / 'source'
PREPARATION_SOURCE_SHA = '026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145'
PREPARATION_JOB = '1a2bcb607c7-49c7-8869'
PREPARATION_BINDING_PIN = {'bytes':1787,'sha256':'384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb'}
SHARED = PREPARATION_REMOTE / 'shared_environment_v1'
PREPARATION = PREPARATION_REMOTE / 'preparation_once_v1'
MODEL = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3/first_resume_v3/assets')
BASE_PYTHON = '/usr/bin/python3'
PYTHON = str(SHARED / 'venv/bin/python')
EXECUTION = 'ndu.encoder-projection.desktop-placement-cpu1380-as16g-art96m.v2'
PROFILE = 'ndu.desktop-projection.shared-cpu-environment.v1'
PREP_KEY = 'ndu-desktop-projection-29c21622-v4-prepare-first'
COLUMNS = ('J','H_T','H_I','H_A','H_V')
MISSING_ALLOWED = {'1_Pooling/config.json', '2_Normalize/config.json', 'README.md',
                   'config.json', 'config_sentence_transformers.json'}


def contract(root=SOURCE, check=lambda: None):
    raw = read(Path(root) / 'DESKTOP_ENVIRONMENT_CONTRACT.json', 128 << 10, check=check)
    value = parse(raw)
    need(value['schema'] == 'ndu.projection.desktop-environment-contract.v1'
         and value['host'] == 'desktop' and value['python_version'] == '3.12.3'
         and value['model_root'] == str(MODEL) and value['shared_root'] == str(SHARED)
         and set(value['repair_only']) == MISSING_ALLOWED
         and len(value['wheels']) == len(value['packages']) == 39
         and len(value['model']['assets']) == 15 and len(value['transformers_sources']) == 11
         and value['offline_cache']['schema'] == 'ndu.desktop-projection.offline-exact-cache.v3'
         and value['public_downloads']['maximum_initial_attempts'] == value['public_downloads']['maximum_body_bytes'] == 0,
         'Fixed desktop recipe and exact dependency cardinalities')
    return value, raw


def preparation_config(raw):
    value = parse(raw)
    need(type(value) is dict and set(value) == {'schema', 'preparation_authorized',
         'source_manifest_sha256', 'normal_request_path'}
         and value['schema'] == 'ndu.desktop-projection.preparation-binding.v1'
         and value['preparation_authorized'] is True
         and type(value['source_manifest_sha256']) is str
         and SHA.fullmatch(value['source_manifest_sha256'])
         and value['normal_request_path'] == str(PREPARATION_REMOTE / 'PREPARE.NORMAL_REQUEST.json'),
         'Explicit preparation-only authorization and immutable source binding')
    return value


def unit_config(raw):
    value = parse(raw)
    need(type(value) is dict and set(value) == {'schema', 'execution_authorized',
         'source_manifest_sha256', 'stage', 'unit_id', 'column', 'preparation', 'input',
         'forward_actual', 'normal_request_path', 'placement'}
         and value['schema'] == 'ndu.desktop-projection.unit-binding.v1'
         and value['execution_authorized'] is True and value['stage'] == 'forward'
         and value['unit_id'] in ('02', '03')
         and type(value['source_manifest_sha256']) is str
         and SHA.fullmatch(value['source_manifest_sha256']),
         'Explicit fixed desktop F/R unit, separate from environment preparation')
    placement_shape(value['placement'])
    unit = work_root(value['stage'],value['unit_id'],value['column'])
    need(value['normal_request_path'] == str(unit / (value['stage'] + '.NORMAL_REQUEST.json')),
         'Unique normal request path for the declared stage')
    if value['stage'] == 'forward':
        need(value['forward_actual'] is None and value['input']['model_root'] == str(MODEL),
             'Forward reuses the one exact original model directory')
        original=parse(read(SOURCE/'OBSERVED_INPUT_PINS.json',65536))
        need(canonical(value['input']['observed'])==canonical(original['units'][value['unit_id']]),
             'Only the actual same four fixed observed payloads for this development identity')
    else:
        need(type(value['forward_actual']) is dict, 'Replay requires complete actual F normal and archive')
    return value


def work_root(kind, unit_id, column=None):
    need(unit_id in ('02','03') and kind in ('forward','replay'), 'Exact row/stage namespace')
    base=REMOTE/('unit_'+unit_id)
    if kind=='forward':
        need(column is None,'One F per row, shared by all five later R columns')
        return base
    need(column in COLUMNS,'Declared separate J/H_T/H_I/H_A/H_V replay column')
    return base/('replay_'+column)


def science_binding(config):
    return {'schema':'ndu.encoder-unit.binding.v1',
            'source_manifest_sha256':config['source_manifest_sha256'],
            'execution_authorized':True,'stage':config['stage'],
            'output_name':config['stage']+'_once_v1','cpu_execution_contract':EXECUTION,
            'input':config['input']}


def normal_request(kind, binding_file, binding_sha, unit_id=None, column=None):
    need(kind in ('prepare', 'forward', 'replay') and type(binding_sha) is str
         and SHA.fullmatch(binding_sha), 'Finite normal request kind and binding SHA')
    if kind == 'prepare':
        need(unit_id is None and column is None and binding_file == str(PREPARATION_REMOTE / 'PREPARE_BINDING.json'),
             'One shared preparation binding')
        executable, entry, cwd, key = BASE_PYTHON, 'PREPARE_ENVIRONMENT.py', PREPARATION_REMOTE, PREP_KEY
        wall, memory = 1080, 4 << 30
    else:
        need(unit_id in ('02', '03'), 'Only the two declared development identities')
        cwd = work_root(kind,unit_id,column)
        need(binding_file == str(cwd / (kind + '.BINDING.json')), 'Fixed complete unit binding path')
        executable, entry = PYTHON, 'DESKTOP_ENTRY.py'
        key = 'ndu-live-encoder-forward-29c21622-placement-v2-' + unit_id + '-' + kind + ('' if column is None else '-'+column) + '-first'
        wall, memory = 1440, 16 << 30
    return {'host': 'desktop', 'executable': executable,
            'args': ['-I', '-B', '-u', str((PREPARATION_SOURCE if kind=='prepare' else SOURCE) / entry), '--binding', binding_file,
                     '--binding-sha256', binding_sha],
            'cwd': str(cwd), 'idempotency_key': key, 'timeout_seconds': wall,
            'memory_max_bytes': memory, 'cpu_quota_percent': 100, 'nice': 15}


def request_input(config, original, config_path, kind, check=lambda: None):
    expected = normal_request(kind, str(config_path), pin(original)['sha256'], config.get('unit_id'), config.get('column'))
    raw = read(config['normal_request_path'], 1 << 20, check=check)
    need(canonical(parse(raw)) == canonical(expected), 'Complete actual planned normal request, without a circular hash')
    need(Path.cwd().resolve() == Path(expected['cwd']), 'Actual unique normal cwd')
    return expected, raw


def fixed_preparation_origin(check=lambda: None):
    raw=read(SOURCE/'V4_PREPARATION_BINDING.original.json',1 << 20,expected=PREPARATION_BINDING_PIN,check=check)
    value=parse(raw)
    need(value['job_id']==PREPARATION_JOB,'Only the actual completed original V4 preparation')
    return value,raw

"""Independent source/metadata checks. Does not import the candidate."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_colab_encoder_execution_v1')
SOURCE = BASE / 'source_v3'
OUT = Path(__file__).resolve().parent
CHECKS = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def ident(domain, value):
    return sha(domain.encode() + b'\0' + canonical(value))


def check(name, condition):
    CHECKS.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(name)


def rawpin(path):
    raw = path.read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def literal_value(node):
    try:
        return ast.literal_eval(node)
    except (TypeError, ValueError):
        if isinstance(node, ast.Dict):
            return {literal_value(k): literal_value(v) for k,v in zip(node.keys,node.values)}
        if isinstance(node, ast.List):
            return [literal_value(n) for n in node.elts]
        if isinstance(node, ast.Tuple):
            return tuple(literal_value(n) for n in node.elts)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
            a,b=literal_value(node.left),literal_value(node.right)
            if type(a) is list and type(b) is int and 0 <= b <= 32:
                return a*b
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            a,b=literal_value(node.left),literal_value(node.right)
            if type(a) is list and type(b) is list and len(a)+len(b)<=32:
                return a+b
        raise ValueError('Not an admitted constant expression')


def literals(path):
    values = {}
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                values[node.targets[0].id] = literal_value(node.value)
            except (ValueError, TypeError):
                pass
    return values


def main():
    manifest_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    check('formal V3 manifest', sha(manifest_raw) == 'b4d497def333ea55d98e9f3b941cef4100ac3ec92059ffa4e679b494728cdefa')
    mf = json.loads(manifest_raw)
    names = [row['name'] for row in mf['files']]
    check('40 distinct members', len(names) == len(set(names)) == 40)
    source_pins = []
    ast_count = 0
    for row in mf['files']:
        p = SOURCE / row['name']
        b = p.read_bytes()
        check('exact source ' + row['name'], len(b) == row['bytes'] and sha(b) == row['sha256'])
        source_pins.append(rawpin(p))
        if p.suffix == '.py':
            ast.parse(b, filename=str(p))
            ast_count += 1
    check('27 Python syntax trees only', ast_count == 27)
    check('packet identity', rawpin(BASE / 'SOURCE_PACKET_V3.json')['sha256'] == '36a7df75fc4adc4ba8f19691e41d4c286077a65c89f4d83ad7eb1be7c2de0e00')
    check('handoff identity', rawpin(BASE / 'HANDOFF_V3.json')['sha256'] == '7699923d3bc34e0d2bee7d5a163d348fc2791936a3b8077493be49440d1a6d58')
    changed = [name for name in names if (BASE / 'source_v2' / name).read_bytes() != (SOURCE / name).read_bytes()]
    handoff = json.loads((BASE / 'HANDOFF_V3.json').read_bytes())
    check('exact 21 declared changed members', changed == handoff['changed_from_V2'] and len(changed) == 21)
    check('preserved old V2 manifest', sha((BASE / 'source_v2/SOURCE_MANIFEST.json').read_bytes()) == '9523c767d9f458395a95c593a81cc69bd346f501339bc3d55ff52b7cffdfd832')
    check('exact source namespace', {p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file()} == set(names) | {'SOURCE_MANIFEST.json'})
    check('full V3 diff identity', sha((BASE/'SOURCE_V3_DIFF.patch').read_bytes()) == 'd011e29f509289a1987857394410e2ecbde0f995604e7c400596060ab771a3ec')

    science = json.loads((SOURCE / 'SCIENCE_SOURCES_MANIFEST.json').read_bytes())
    boot = literals(SOURCE / 'protocol/gpu_science_bootstrap.py')
    protocol = literals(SOURCE / 'adapter_overlay/colab_private_owned_gpu.py')
    check('eight scientific sources', len(science) == 8 and boot['EXPECTED'] == science)
    for name, pin in science.items():
        b = (SOURCE / 'science' / name).read_bytes()
        check('actual science ' + name, {'bytes': len(b), 'sha256': sha(b)} == pin)
    check('bootstrap pin', protocol['SCIENCE_SOURCE_SHA256'] == sha((SOURCE / 'protocol/gpu_science_bootstrap.py').read_bytes()))
    check('preparer exact source text', protocol['PREPARATION_SOURCE'].encode() == (SOURCE / 'protocol/gpu_prepare.py').read_bytes())
    check('preparer source pin', protocol['PREPARATION_CONTRACT']['source'] == {
        'bytes': len(protocol['PREPARATION_SOURCE'].encode()), 'sha256': sha(protocol['PREPARATION_SOURCE'].encode())})
    check('recipe hash with original newline', protocol['PREPARATION_CONTRACT']['recipe_sha256'] == sha(canonical(protocol['PREPARATION_RECIPE']) + b'\n'))
    assets = json.loads((BASE / 'metadata/MODEL_ASSET_CONTRACT.json').read_bytes())['model']['assets']
    check('all original 15 assets', protocol['PREPARATION_RECIPE']['files'] == assets and len(assets) == 15)
    check('exact all asset size', sum(row['bytes'] for row in assets) == 1525810627)
    model = [row for row in assets if row['name'] == 'model.safetensors']
    check('single original model asset', len(model) == 1 and model[0]['bytes'] == 1488915288 and model[0]['sha256'] == '197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79')
    resource = json.loads((SOURCE / 'GPU_RESOURCE_CONTRACT.json').read_bytes())
    check('literal resource contract', resource == protocol['GPU_RESOURCE_CONTRACT'])
    check('resource self identity', resource['sha256'] == sha(canonical({k: v for k, v in resource.items() if k != 'sha256'})))

    old_raw = (SOURCE / 'ORIGINAL_RELEASE_MAP.json').read_bytes()
    new_raw = (SOURCE / 'NEW_RELEASE_MAP.json').read_bytes()
    old, new = json.loads(old_raw), json.loads(new_raw)
    plan = json.loads((SOURCE / 'INSTALL_PLAN.json').read_bytes())
    check('installation old/new complete map hashes', plan['old_map_sha256'] == sha(old_raw) and plan['new_map_sha256'] == sha(new_raw))
    oreg, nreg = old['original_routing']['job_registry'], new['original_routing']['job_registry']
    check('15 old releases unchanged', len(oreg['releases']) == 15 and all(nreg['releases'][k] == v for k, v in oreg['releases'].items()))
    check('one new registry entry at existing limit', len(nreg['releases']) == 16 and len(set(nreg['releases']) - set(oreg['releases'])) == 1)
    njob, ctl = nreg['releases'][nreg['current']], new['original_routing']['control']
    check('complete proposed install descriptors', njob == plan['new_job_release'] and ctl == plan['new_control'])
    check('22 job and 27 control source modules', len(njob['files']) == 22 and len(ctl['files']) == 27)
    for name, expected in plan['changed_files'].items():
        p = SOURCE / name if name == 'owned_gpu_cli.py' else SOURCE / 'adapter_overlay' / name
        check('new closure pin ' + name, sha(p.read_bytes()) == expected == njob['files'][name] == ctl['files'][name])
    for new_desc, old_desc, label in [(njob, plan['old_job_release'], 'job'), (ctl, plan['old_control'], 'control')]:
        for name, pin in new_desc['files'].items():
            if name not in plan['changed_files']:
                check('retained ' + label + ' module ' + name, pin == old_desc['files'][name])
    check('control base entry', ctl['base_job_release'] == nreg['current'] and ctl['base_job_release_sha256'] == ident('hepta.colab.job-release.v1', njob))
    check('control self identity', ctl['sha256'] == ident('hepta.colab.control-closure.v1', {k: v for k, v in ctl.items() if k != 'sha256'}))
    obs = new['observation']
    check('observation new routing identity', obs['base_routing_sha256'] == ident('hepta.colab.original-routing.v1', new['original_routing']))
    check('observation original source closure', {k: v for k, v in obs.items() if k not in ('sha256', 'base_routing_sha256')} == {k: v for k, v in old['observation'].items() if k not in ('sha256', 'base_routing_sha256')})
    check('observation self identity', obs['sha256'] == ident('hepta.colab.observation-closure.v1', {k: v for k, v in obs.items() if k != 'sha256'}))
    runners = [row['runner_sha256'] for row in nreg['releases'].values()]
    check('16 unique actual runners', len(runners) == len(set(runners)))
    dispatcher = Path('/workspace/scratch/29c21622cfa1/repo_audit_colab_current_binding_v1/remote_source/release_dispatcher.py')
    check('pinned unchanged dispatcher whole source', sha(dispatcher.read_bytes()) == '17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264')
    check('control inherits actual dispatcher pin', ctl['files']['release_dispatcher.py'] == sha(dispatcher.read_bytes()))

    observed = json.loads((BASE / 'provenance/GPU_ENVIRONMENT.original.json').read_bytes())
    expected_python = {'executable':observed['python']['executable'], **observed['python']['resolved_binary'], 'version':'3.13.18'}
    check('separate actual alias and resolved binary', protocol['PREPARATION_CONTRACT']['python_identity'] == expected_python and expected_python['executable'] == '/usr/bin/python3' and expected_python['path'] == '/usr/bin/python3.13')
    check('probe retains same original interpreter identity', literals(SOURCE/'environment_probe.py')['PYTHON_IDENTITY'] == expected_python)
    prep=(SOURCE/'protocol/gpu_prepare.py').read_text()
    tree=ast.parse(prep)
    main_fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
    main_src=ast.get_source_segment(prep,main_fn)
    check('preparation environment before asset loop', main_src.index('prep.environment()') < main_src.index('prep.asset('))
    io=(SOURCE/'science/gpu_io.py').read_text()
    w=next(n for n in ast.parse(io).body if isinstance(n,ast.FunctionDef) and n.name=='write')
    ws=ast.get_source_segment(io,w)
    check('file sync then full readback then directory sync before return', ws.index('os.fsync(fd)') < ws.index('stable(file, len(raw))') < ws.index('sync_directory(file.parent)') < ws.index('return {'))
    check('numeric encoder files unchanged', all((BASE/'source_v2/science'/n).read_bytes()==(SOURCE/'science'/n).read_bytes() for n in ('gpu_arguments.py','gpu_encode_calls.py','gpu_tensor_words.py','neural_media_codecs.py','run_gpu_encoder.py')))
    cli=literals(SOURCE/'owned_gpu_cli.py')['LOCAL_OBSERVER_BUDGETS'];meta=BASE/'final_metadata_v3'
    check('local observer budgets literal and metadata agree', cli==json.loads((meta/'LOCAL_OBSERVER_BUDGETS.json').read_bytes())==json.loads((meta/'EXECUTION_PLAN.json').read_bytes())['local_observer_budgets'])
    for role,count in [('execute',2),('collect',11)]:
        budget=cli[role]
        check(role+' sum with all finite cleanup and reserve', count==budget['maximum_calls']==len(budget['requested_call_timeouts']) and sum(budget['requested_call_timeouts'])+count*cli['cleanup_seconds_per_failed_call']+cli['finalization_reserve_seconds']<=budget['work_seconds'] and budget['normal_seconds']-budget['work_seconds']==60)
        check(role+' normal template cap',json.loads((meta/('NORMAL_'+role.upper()+'.template.json')).read_bytes())['timeout_seconds']==budget['normal_seconds'])
    check('unchanged cloud work and one dispatch', cli['cloud_task_seconds_unchanged']==1560 and cli['new_cloud_dispatch_attempts']==1 and cli['local_timeout_proves_cloud_stop'] is False)
    check('actual qualification remains absent', handoff['fixture_calls']==0 and handoff['proposed_pure_qualification']['cases']==13 and handoff['proposed_pure_qualification']['actual_cases_run']==0 and handoff['environment_ten_source_actual_pins'] is None)
    slots = 7 * 4
    check('fixed records/count arithmetic', slots == 28 and slots * 4 == 112 and 112 * 3 + 28 + 8 == 372)
    payload = {
        'schema': 'repo-audit.owned-gpu-source-identities.v3', 'passed': True,
        'checks': CHECKS, 'source_members': source_pins, 'python_AST_only': ast_count,
        'candidate_imports': 0, 'cloud_calls': 0, 'pure_or_scientific_tests': 0,
        'source_changes': 0, 'known_semantic_blocker': None, 'changed_from_V2': changed,
        'extra_source': rawpin(dispatcher), 'actual_saved_environment': rawpin(BASE / 'provenance/GPU_ENVIRONMENT.original.json'),
    }
    output = OUT / 'IDENTITY_CHECKS.json'
    with output.open('xb') as f:
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n')
    print(json.dumps({'checks': len(CHECKS), 'all_identity_checks': True, 'semantic_status': 'NO_DEFINITE_BLOCKER_IN_REVIEWED_DELTA', 'output': rawpin(output)}))


if __name__ == '__main__':
    main()

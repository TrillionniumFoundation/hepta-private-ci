"""Independent source/metadata checks. Does not import the candidate."""
import ast
import hashlib
import json
from pathlib import Path

BASE = Path('/workspace/scratch/29c21622cfa1/runtime_hia_colab_encoder_execution_v1')
SOURCE = BASE / 'source_v2'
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


def literals(path):
    values = {}
    for node in ast.parse(path.read_bytes()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                values[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    return values


def main():
    manifest_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    check('formal V2 manifest', sha(manifest_raw) == '9523c767d9f458395a95c593a81cc69bd346f501339bc3d55ff52b7cffdfd832')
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
    check('packet identity', rawpin(BASE / 'SOURCE_PACKET_V2.json')['sha256'] == '6c75a583b34f37be21aec9b879381bb014fd77f0bb4d9748a90fa61d8bef4f4a')
    check('handoff identity', rawpin(BASE / 'HANDOFF_V2.json')['sha256'] == 'bab1066e4906626f16e3ac67efda6d83455fc3074a8d8974b32cf051c20dfc50')
    changed = [name for name in names if (BASE / 'source' / name).read_bytes() != (SOURCE / name).read_bytes()]
    check('only V2 consumer-memory revision', changed == ['admit_encoder.py'])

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

    # This records the deterministic alias/target inconsistency. It deliberately
    # does not import or invoke the candidate preparer or call the cloud.
    observed = json.loads((BASE / 'provenance/GPU_ENVIRONMENT.original.json').read_bytes())
    check('actual saved alias differs from resolved target', observed['python']['executable'] == '/usr/bin/python3' and observed['python']['resolved_binary']['path'] == '/usr/bin/python3.13')
    extra = (SOURCE / 'protocol/gpu_protocol_extra.py').read_text()
    prep = (SOURCE / 'protocol/gpu_prepare.py').read_text()
    check('alias launch and target-only validator are both present', "run_phase([sys.executable" in extra and "detail.get('python_executable') == '/usr/bin/python3.13'" in extra and '"python_executable": sys.executable' in prep)
    slots = 7 * 4
    check('fixed records/count arithmetic', slots == 28 and slots * 4 == 112 and 112 * 3 + 28 + 8 == 372)
    payload = {
        'schema': 'repo-audit.owned-gpu-source-identities.v2', 'passed': True,
        'checks': CHECKS, 'source_members': source_pins, 'python_AST_only': ast_count,
        'candidate_imports': 0, 'cloud_calls': 0, 'pure_or_scientific_tests': 0,
        'source_changes': 0, 'known_semantic_blocker': 'Unresolved interpreter alias versus resolved target comparison',
        'extra_source': rawpin(dispatcher), 'actual_saved_environment': rawpin(BASE / 'provenance/GPU_ENVIRONMENT.original.json'),
    }
    output = OUT / 'IDENTITY_CHECKS.json'
    with output.open('xb') as f:
        f.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2).encode() + b'\n')
    print(json.dumps({'checks': len(CHECKS), 'all_identity_checks': True, 'semantic_status': 'HOLD', 'output': rawpin(output)}))


if __name__ == '__main__':
    main()

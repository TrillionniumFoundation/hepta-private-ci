"""Independent metadata/AST audit only; never import any candidate module."""
import ast
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys

AUTHOR = Path('/workspace/scratch/29c21622cfa1/ndu_full_ndu_pullback_v1')
PEER = Path(__file__).resolve().parent
EXPECTED_MANIFEST = {'bytes': 2299, 'sha256': '9418cd0e759feff6ca87ee32eacedd28d0c78715d483e46ea8076376e3f3e113'}
EXPECTED_PACKET = {'bytes': 348899, 'sha256': '34730c88607e6a7b975a97664c72ffdc34376fd173c8c12640ac549b727f0f42'}
EXPECTED_HANDOFF = {'bytes': 6901, 'sha256': '5ad1d9cf3e99bd353f96f63ad830750041677f163dfd3e22df9dd99fc9b05524'}
checks = []


def pin(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def check(name, value, evidence=None):
    checks.append({'name': name, 'passed': bool(value), 'evidence': evidence})
    if not value:
        raise AssertionError(name)


def load(name):
    return json.loads((AUTHOR/name).read_bytes())


def descriptor(value):
    return {k: value[k] for k in ('bytes', 'sha256')}


def main():
    check('frozen_manifest_identity', pin(AUTHOR/'SOURCE_MANIFEST.json') == EXPECTED_MANIFEST)
    check('frozen_packet_identity', pin(AUTHOR/'SOURCE_PACKET.json') == EXPECTED_PACKET)
    check('frozen_handoff_identity', pin(AUTHOR/'HANDOFF.json') == EXPECTED_HANDOFF)
    mf = load('SOURCE_MANIFEST.json'); packet = load('SOURCE_PACKET.json'); handoff = load('HANDOFF.json')
    protocol = load('PROTOCOL.json'); index = load('FILE_INDEX.json')
    check('source_count_and_bytes', mf['count'] == 13 and len(mf['members']) == 13
          and mf['source_bytes'] == 128389 and sum(x['bytes'] for x in mf['members']) == 128389)
    check('packet_count_and_no_duplicate', len(packet['members']) == len({x['name'] for x in packet['members']}) == 32)
    packet_pins = {}
    for member in packet['members']:
        name = member['name']; relative = PurePosixPath(name)
        check('packet_namespace:'+name, not relative.is_absolute() and '..' not in relative.parts
              and member['encoding'] == 'base64' and not (AUTHOR/name).is_symlink())
        data = base64.b64decode(member['content'], validate=True)
        actual = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        check('packet_original_bytes:'+name, data == (AUTHOR/name).read_bytes() and actual == descriptor(member))
        packet_pins[name] = actual
    check('file_index_complete', len(index['members']) == index['count'] == 31
          and {x['name']: descriptor(x) for x in index['members']} ==
          {k: v for k, v in packet_pins.items() if k != 'FILE_INDEX.json'})
    check('packet_root_pins', packet['source_manifest'] == EXPECTED_MANIFEST
          and packet['protocol'] == pin(AUTHOR/'PROTOCOL.json'))
    check('handoff_root_pins', descriptor(handoff['source_manifest']) == EXPECTED_MANIFEST
          and descriptor(handoff['source_packet']) == EXPECTED_PACKET
          and descriptor(handoff['protocol']) == pin(AUTHOR/'PROTOCOL.json'))
    check('handoff_complete_package', sorted(handoff['complete_package_files']) ==
          sorted(list(packet_pins)+['SOURCE_PACKET.json','HANDOFF.json']))
    for name, expected in handoff['key_documents'].items():
        check('document_identity:'+name, pin(AUTHOR/name) == expected)
    check('source_namespace', sorted(x.relative_to(AUTHOR/'source').as_posix()
          for x in (AUTHOR/'source').rglob('*') if x.is_file()) == sorted(x['name'] for x in mf['members']))
    trees = {}; before = {}; read_source = []
    for member in mf['members']:
        name = member['name']; path = AUTHOR/'source'/name; data = path.read_bytes()
        check('source_identity:'+name, pin(path) == descriptor(member))
        before[name] = pin(path)
        tree = ast.parse(data, filename=str(path)); compile(tree, str(path), 'exec')
        checks.append({'name': 'AST_compile_only:'+name, 'passed': True, 'evidence': 'No eval/exec/import'})
        trees[name] = tree
        snapshots = [PEER/version/'source'/name for version in
                     ('draft_snapshot_v3', 'draft_snapshot_v2', 'draft_snapshot_v1')]
        present = [x for x in snapshots if x.is_file()]
        check('fully_read_version_matches:'+name, bool(present) and present[0].read_bytes() == data)
        read_source.append(dict(member, semantic_read='full source, including full deltas from prior complete read'))
    literals = {}
    for node in trees['experiment.py'].body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ('EXPECTED_MAIN', 'EXPECTED_INNER'):
                literals[node.targets[0].id] = ast.literal_eval(node.value)
    check('named_matrix_protocol_equals_source_literal', literals['EXPECTED_MAIN'] == protocol['expected_main_by_case'])
    check('inner_matrix_protocol_equals_source_literal', literals['EXPECTED_INNER'] == protocol['expected_inner_returns'])
    check('named_count_balance', sum(literals['EXPECTED_MAIN'].values()) == protocol['expected_named_requests'] == 89
          and protocol['expected_named_returns'] == 80 and protocol['expected_named_rejections'] == 9)
    check('fixed_FD_matrix', protocol['qualification']['FD_comparisons'] == 22
          and protocol['qualification']['FD_new_perturbed_primal_evaluations'] == 44
          and protocol['qualification']['FD_steps'] == ['1/4096','1/8192'])
    forbidden = {'numpy','torch','mm4_live_reverse','mm4_training_port'}
    for name, tree in trees.items():
        if name in ('mm4_live_reverse.py', 'mm4_training_port.py'):
            continue
        imports = {alias.name.split('.')[0] for node in ast.walk(tree)
                   if isinstance(node, ast.Import) for alias in node.names}
        imports |= {(node.module or '').split('.')[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        check('pure_import_boundary:'+name, not imports & forbidden, sorted(imports))
    inherited = load('INHERITED_STRICT_SOURCES.json')
    for member in inherited['members']:
        check('inherited_strict_original:'+member['member'], pin(AUTHOR/member['member']) ==
              descriptor(member) == pin(Path(member['source'])))
    check('resource_CPU_bounds', protocol['limits']['outer_cpu_soft_seconds'] == 20
          and protocol['limits']['outer_cpu_hard_seconds'] == 25
          and protocol['limits']['child_cpu_soft_seconds'] == 100
          and protocol['limits']['child_cpu_hard_seconds'] == 110)
    check('resource_wall_and_AS', protocol['limits']['work_wall_seconds'] == 120
          and protocol['limits']['normal_wall_seconds'] == 150
          and protocol['limits']['address_space_bytes'] == 536870912)
    check('resource_storage', protocol['limits']['raw_return_cap_bytes'] == 134217728
          and protocol['limits']['single_return_cap_bytes'] == 16777216
          and protocol['limits']['control_reserve_bytes'] == 8388608
          and protocol['limits']['record_count_cap'] == 20000
          and protocol['limits']['minimum_free_disk_bytes'] == 536870912)
    check('zero_execution_handoff_scope', handoff['actual_candidate_calls'] == handoff['actual_candidate_imports'] ==
          handoff['actual_runs'] == 0 and handoff['root_is_sole_scientific_launcher'] is True)
    check('proposal_harness_scope_corrected', load('QUALIFICATION_PROPOSAL.json')['harness_implemented'] is True)
    check('source_stable_after_read', before == {name: pin(AUTHOR/'source'/name) for name in before})
    report = {'schema': 'runtime-hia.full-ndu.frozen-source-peer-metadata.v1', 'passed': True,
        'source_manifest': EXPECTED_MANIFEST, 'source_packet': EXPECTED_PACKET, 'author_handoff': EXPECTED_HANDOFF,
        'checks': checks, 'check_count': len(checks), 'source_full_read': read_source,
        'AST_compile_only_modules': 13, 'packet_members_original_bytes_checked': 32,
        'source_bytes': 128389, 'candidate_imports': 0, 'candidate_calls': 0,
        'native_model_target_H_Git_Rust_CI_calls': 0, 'qualification_executed': False,
        'metadata_checks_are_not_scientific_cases': True, 'python': sys.version}
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()
    with (PEER/'FROZEN_SOURCE_CHECKS.json').open('xb') as stream:
        stream.write(raw)
    assert (PEER/'FROZEN_SOURCE_CHECKS.json').read_bytes() == raw
    print(json.dumps({'passed': True, 'metadata_checks': len(checks), 'AST_only': 13,
                      'packet_members': 32, 'candidate_imports': 0, 'candidate_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()

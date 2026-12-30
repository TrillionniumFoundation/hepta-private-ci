"""Bind the same historical child and direct candidate; no model-quality claim."""
import os
from pathlib import Path
import re
import struct
import sys

from recovery_support import (BINARY, BINARY_SHA, CONFIG, CONFIG_SHA, WORKSPACE, STATE,
    TASK, INPUTS, SOURCE, CHILD_SHA, CANDIDATE_SHA, canonical, parsed, sha, require,
    directory, read_file, file_record)

CONTROLLED_HISTORICAL_ARTIFACT_ONLY = True


def preflight(protocol, protocol_sha):
    require(Path(__file__).resolve().parent == TASK and sys.flags.isolated == 1 and
            sys.flags.no_site == 1 and sys.platform == 'linux', 'ISOLATED_EXISTING_LINUX_TASK')
    directory(TASK)
    directory(INPUTS)
    require(protocol['task_path'] == str(TASK) and
            protocol['runtime_binary_sha256'] == BINARY_SHA and
            protocol['unchanged_config_sha256'] == CONFIG_SHA, 'FIXED_RUNTIME_AND_TASK')
    require(protocol['quality_policy'] == 'PREDECLARED_INTERRUPTION_IS_REJECT' and
            protocol['new_HIA_calls'] == protocol['new_model_calls'] ==
            protocol['new_parameter_proposals'] == 0, 'FIXED_NON_QUALITY_SCOPE')
    snapshots = {}
    for name, path, private in (
            ('runtime_binary', BINARY, False), ('runtime_config', CONFIG, False),
            ('protocol', TASK/'PROTOCOL.json', True)):
        snapshots[name] = file_record(path, private=private)
    require(snapshots['runtime_binary']['sha256'] == BINARY_SHA and
            snapshots['runtime_config']['sha256'] == CONFIG_SHA and
            snapshots['protocol']['sha256'] == protocol_sha, 'RUNTIME_PROTOCOL_IDENTITY')
    config = parsed(read_file(CONFIG, private=False)[0])
    require(config['controller_workspace_roots'] == [str(WORKSPACE)] and
            config['state_dir'] == str(STATE), 'UNCHANGED_CONFIG_ROOTS')
    for name, expected in protocol['source_files_sha256'].items():
        snapshots['source/'+name] = file_record(TASK/name, private=True, cap=65536)
        require(snapshots['source/'+name]['sha256'] == expected, 'SOURCE_PIN_CHANGED')
    require({x.name for x in INPUTS.iterdir()} == set(protocol['input_files']), 'EXACT_INPUT_INVENTORY')
    documents, total = {}, 0
    for name, spec in protocol['input_files'].items():
        require(Path(name).name == name, 'FLAT_INPUT_NAME')
        raw, record = read_file(INPUTS/name, cap=524288)
        require(record['bytes'] == spec['bytes'] and record['sha256'] == spec['sha256'],
                'INPUT_SIZE_OR_SHA_CHANGED')
        total += len(raw)
        snapshots['input/'+name] = record
        if name.endswith('.json'):
            documents[name] = parsed(raw)
    require(total == protocol['input_total_bytes'] and total <= 262144, 'INPUT_TOTAL_BOUND')
    previous = documents['PRIOR_V2_RESULT.json']
    require(previous['status'] == 'PASS_KNOWN_HISTORICAL_CONDITIONAL_RESTORE' and
            previous['native_patch_receipt']['sha256'] == CANDIDATE_SHA and
            previous['native_restore_receipt']['sha256'] == CHILD_SHA,
            'PREVIOUS_COMPLETED_CHAIN_IDENTITY_ONLY')
    require(documents['PRIOR_V2_PROTOCOL.json']['input_files']['PATCH_TEMPLATE.private.json'] ==
            protocol['input_files']['PATCH_TEMPLATE.private.json'],
            'EXACT_PREVIOUS_PRIVATE_TEMPLATE_SPEC')
    source, _ = read_file(SOURCE, cap=9988)
    require(len(source) == 9988 and sha(source) == CHILD_SHA, 'EXACT_ORIGINAL_CHILD')
    n = struct.unpack_from('<Q', source)[0]
    require(0 < n <= len(source)-8, 'SAFETENSORS_HEADER_BOUND')
    tensor = parsed(source[8:8+n])['model.scorer.3.A']
    require(tensor['dtype'] == 'F32' and tensor['shape'] == [1,768] and
            [8+n+x for x in tensor['data_offsets']] == [6912,9984], 'ORIGINAL_A3_SUPPORT')
    template = documents['PATCH_TEMPLATE.private.json']
    require(set(template) == {'path','expected_sha256','tensor_name','edits'} and
            template['expected_sha256'] == CHILD_SHA and template['tensor_name'] == 'model.scorer.3.A'
            and len(template['edits']) == 768, 'EXACT_TEMPLATE_STRUCTURE')
    prospective = bytearray(source)
    changes = []
    for i, edit in enumerate(template['edits']):
        require(set(edit) == {'index','expected_hex','replacement_hex'} and
                type(edit['index']) is int and edit['index'] == i and
                edit['expected_hex'] == source[6912+4*i:6916+4*i].hex() and
                re.fullmatch('[0-9a-f]{8}',edit['replacement_hex']) is not None, 'EXACT_TEMPLATE_EDIT')
        replacement = bytes.fromhex(edit['replacement_hex'])
        require((int.from_bytes(replacement,'little') >> 23) & 255 != 255, 'FINITE_F32_REPLACEMENT')
        prospective[6912+4*i:6916+4*i] = replacement
        changes.append(dict(edit, file_offset=6912+4*i))
    require(sha(prospective) == CANDIDATE_SHA and
            sum(a != b for a,b in zip(source,prospective)) == 3022, 'FROZEN_DIRECT_CANDIDATE')
    request = dict(template, path=str(SOURCE))
    plan = {'tensor_name':'model.scorer.3.A','dtype':'F32','tensor_file_offset':6912,
            'tensor_byte_length':3072,'source_size_bytes':9988,'changes':changes}
    return snapshots, documents, source, request, plan


def verify_artifact(receipt, plan, source_path, source_sha, target_sha, kind, parent_id):
    require(set(receipt) >= {'schema','artifact_id','kind','artifact_path','manifest_path',
            'source_sha256','sha256','byte_length','changed_bytes','exact_no_op','reused',
            'source_modified','production_eligible','behavior_evaluated'}, 'NATIVE_RECEIPT_FIELDS')
    require(receipt['schema'] == 'hepta.weight.native-artifact-receipt.v1' and
            receipt['kind'] == kind and receipt['source_sha256'] == source_sha and
            receipt['sha256'] == target_sha and receipt['byte_length'] == 9988 and
            receipt['changed_bytes'] == 3022 and receipt['exact_no_op'] is False,
            'NATIVE_RECEIPT_IDENTITY')
    require(receipt['source_modified'] is receipt['production_eligible'] is
            receipt['behavior_evaluated'] is False and type(receipt['reused']) is bool,
            'UNCHANGED_NATIVE_SCOPE_FLAGS')
    aid = receipt['artifact_id']
    require(type(aid) is str and re.fullmatch('wa1_[0-9a-f]{64}', aid) is not None, 'ACTUAL_NATIVE_ID')
    root = STATE/'weight-artifacts-v1'
    directory(root)
    adir = root/aid
    directory(adir)
    require({f.name for f in adir.iterdir()} == {'model.safetensors','manifest.json'}, 'EXACT_NATIVE_FILES')
    path, manifest_path = adir/'model.safetensors', adir/'manifest.json'
    require(receipt['artifact_path'] == str(path) and receipt['manifest_path'] == str(manifest_path),
            'RETURNED_PATHS_UNDER_UNCHANGED_STATE')
    data, data_record = read_file(path, cap=9988)
    raw_manifest, manifest_record = read_file(manifest_path, cap=524288)
    require(data_record['sha256'] == target_sha and len(data) == 9988, 'NATIVE_FULL_BYTES')
    manifest = parsed(raw_manifest)
    expected = {'schema':'hepta.weight.native-artifact.v1','artifact_id':aid,'kind':kind,
                'source_path':str(source_path),'source_sha256':source_sha,'target_sha256':target_sha,
                'patch':plan,'parent_artifact_id':parent_id,'changed_bytes':3022,'no_op':False}
    require(manifest == expected, 'EXACT_NATIVE_MANIFEST_AND_SOURCE_PATH_BINDING')
    public = {k:receipt[k] for k in ('schema','artifact_id','kind','source_sha256','sha256','byte_length',
              'changed_bytes','exact_no_op','reused','source_modified','production_eligible','behavior_evaluated')}
    public.update(actual_file=data_record, manifest_file=manifest_record,
                  actual_returned_paths_verified=True, manifest_full_fields_verified=True)
    return data, path, public


def reverse_plan(plan):
    return dict(plan, changes=[dict(x,expected_hex=x['replacement_hex'],replacement_hex=x['expected_hex'])
                               for x in plan['changes']])


def assert_unchanged(snapshots):
    actual = {}
    for name, before in snapshots.items():
        if name == 'runtime_binary':
            path, private = BINARY, False
        elif name == 'runtime_config':
            path, private = CONFIG, False
        elif name == 'protocol':
            path, private = TASK/'PROTOCOL.json', True
        elif name.startswith('source/'):
            path, private = TASK/name[7:], True
        else:
            require(name.startswith('input/'), 'KNOWN_SNAPSHOT_ROLE')
            path, private = INPUTS/name[6:], True
        actual[name] = file_record(path, private=private)
        require(actual[name] == before, 'PINNED_IDENTITY_CHANGED_'+name.split('/')[0])
    return actual


def start_native(client, documents):
    loaded = client.pin_loaded_binary()
    from recovery_support import same_config_processes
    require(same_config_processes(exclude=(client.proc.pid,)) == [], 'CONCURRENT_SAME_CONFIG_OWNER')
    reply, _ = client.rpc('initialize', {'protocolVersion':'2026-07-28','capabilities':{},
        'clientInfo':{'name':'controlled-fresh-process-recovery','version':'1'}}, 'initialize')
    require('result' in reply and 'error' not in reply, 'NATIVE_INITIALIZE')
    reply, _ = client.rpc('tools/list', {}, 'tools_list')
    require('result' in reply and 'error' not in reply and not reply['result'].get('nextCursor'),
            'COMPLETE_NATIVE_CATALOG')
    rows = reply['result']['tools']
    tools = {x['name']:x for x in rows}
    require(len(tools) == len(rows) and
            {n:tools[n] for n in ('weight_artifact_patch','weight_artifact_restore')} ==
            documents['NATIVE_CAPABILITIES.json'], 'UNCHANGED_NATIVE_TOOL_CONTRACTS')
    return loaded

"""Export only immutable saved u8 actions; never import a model or evaluate a law."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
import os
import re
import stat
import zipfile
import encodings.cp437

ARMS = ('direct_q147', 'direct_belief49', 'direct_joint196',
        'pgd20', 'pgd100', 'pgd500', 'pgd2000')
PARENT = 'E6_BASELINE'
AXIS = ('case_id', 'group', 'split', 'ordinal', 'output_name', 'states')
META_CAP = 16 << 20


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def identity(ref):
    need(type(ref) is dict and type(ref['bytes']) is int and ref['bytes'] >= 0 and
         type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}', ref['sha256']),
         'complete size and SHA identity')
    return {key: ref[key] for key in ('bytes', 'sha256')}


def unique(raw):
    need(type(raw) is bytes and len(raw) <= META_CAP, 'bounded metadata JSON')
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def number(text):
        need(len(text.lstrip('-')) <= 1024, 'bounded metadata integer')
        return int(text)
    def floating(text):
        value = float(text)
        need(math.isfinite(value), 'finite metadata float')
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_int=number,
        parse_float=floating, parse_constant=lambda _: need(False, 'nonfinite metadata'))


def stable_fields(info):
    return tuple(getattr(info, key) for key in
                 ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def open_fixed(ref, allowed):
    path = Path(ref['path'])
    need(path.is_absolute() and '..' not in path.parts and str(path) in allowed,
         'fixed absolute read path')
    for part in (path, *path.parents):
        need(not part.is_symlink(), 'no input symlink')
    handle = open(path, 'rb', opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW))
    info = os.fstat(handle.fileno())
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
         info.st_size == ref['bytes'], 'regular fixed-size input')
    return handle, info


def read(ref, allowed, log, budget):
    need(identity(ref)['bytes'] <= META_CAP, 'metadata extent cap')
    handle, before = open_fixed(ref, allowed)
    with handle:
        chunks = []
        while True:
            budget()
            raw = handle.read(65536)
            if not raw:
                break
            chunks.append(raw)
        need(stable_fields(before) == stable_fields(os.fstat(handle.fileno())),
             'unchanged metadata file')
    raw = b''.join(chunks)
    need(pin(raw) == identity(ref), 'complete metadata byte identity')
    log.append(dict(path=ref['path'], **pin(raw)))
    return raw


def manifest(rows):
    need(type(rows) is list and len(rows) <= 8192, 'bounded saved manifest')
    result = {}
    for row in rows:
        name = row['name']
        need(type(name) is str and not name.startswith('/') and
             '..' not in Path(name).parts and name not in result,
             'unique relative manifest name')
        result[name] = identity(row)
    return result


def bind(protocol, allowed, log, budget):
    raw = {role: read(ref, allowed, log, budget)
           for role, ref in protocol['metadata_inputs'].items()}
    data = {role: unique(value) for role, value in raw.items()}
    ix = data['archive_index']
    need(len(ix['logical_files']) == 41050 and len(ix['assets']) == 20219,
         'complete original archive metadata axis')
    def ref(logical, expected=None):
        value = identity(ix['logical_files'][logical])
        need(ix['assets'][value['sha256']] == value['bytes'], 'archive object extent')
        if expected is not None:
            need(value == identity(expected), 'logical identity: ' + logical)
        return dict(logical_name=logical, archive_member='assets/' + value['sha256'],
                    original_source_path=ix['source_paths'][logical], **value)
    original = data['original_protocol']
    parameters = data['parameter_seal']
    sealed = data['action_seal']
    need(original['schema'] == 'hepta.own-c-head196.continuation-protocol.v3' and
         tuple(original['arms']) == ARMS, 'original complete continuation and seven arms')
    need(parameters['schema'] == 'hepta.own-c-head196.seven-sealed.v2' and
         set(parameters['candidates']) == set(ARMS) and parameters['fit_worlds'] == 177 and
         parameters['parameters_each'] == 196 and
         parameters['parent'] == protocol['parent_model'] and
         parameters['source_protocol_sha256'] == original['fit_binding']['original_protocol_sha256'],
         'original parent and seven parameter identities')
    need(sealed['schema'] == 'hepta.own-c-head196.all-actions-sealed.v3' and
         sealed['source_protocol_sha256'] == pin(raw['original_protocol'])['sha256'] and
         sealed['original_fit_protocol_sha256'] == parameters['source_protocol_sha256'] and
         sealed['parameters_seal'] == pin(raw['parameter_seal']) and
         sealed['worlds'] == 305 and sealed['states'] == 134211 and
         sealed['independent_law_evaluation_payloads_read'] is False and
         sealed['new_complete_application_profile_checked'] is True,
         'complete original action seal before independent evaluation')
    for role, logical in (
            ('original_protocol', 'v3/PROTOCOL.json'),
            ('original_input_manifest', 'v3/INPUT_MANIFEST.json'),
            ('parameter_seal', 'v3/fit/SEALED_PARAMETERS.json'),
            ('action_seal', 'v3/applied/SEALED_ACTIONS.json')):
        ref(logical, pin(raw[role]))
    parameter_refs = {}
    for arm in ARMS:
        item = parameters['candidates'][arm]
        parameter_refs[arm] = dict(active_heads=item['active_heads'])
        for role in ('parameters', 'model', 'head_safetensors', 'head_byte_mapping'):
            parameter_refs[arm][role] = ref('v3/fit/' + item[role]['name'], item[role])
    source_cases = data['original_input_manifest']['cases']
    need(type(source_cases) is list and len(source_cases) == 305 and
         sum(c['states'] for c in source_cases) == 134211 and
         Counter(c['group'] for c in source_cases) == dict(development177=177,
            previous_validation64=64, new_confirmation64=64) and
         len({c['case_id'] for c in source_cases}) == 305 and
         len({c['output_name'] for c in source_cases}) == 305,
         'complete unique original305 metadata axis')
    expected_names = {c['output_name'] + '/' + arm + '_ACTIONS.u8'
                      for c in source_cases for arm in (PARENT, *ARMS)}
    need(set(sealed['actions']) == expected_names and len(expected_names) == 2440 and
         set(sealed['block_provenance']) == {c['output_name'] for c in source_cases},
         'all305 sealed eight-action tables and provenance')
    need(Counter(x['kind'] for x in sealed['block_provenance'].values()) ==
         dict(reused_original_complete_block=301, new_original_AST_application=4),
         'preserve original301 plus four continuation provenance')
    for case in source_cases:
        need(type(case['states']) is int and 0 < case['states'] <= 5461,
             'bounded exact saved state count')
        for arm in (PARENT, *ARMS):
            name = case['output_name'] + '/' + arm + '_ACTIONS.u8'
            need(identity(sealed['actions'][name])['bytes'] == case['states'],
                 'sealed action axis length')
    selection = data['reward_selection']
    need(selection['archive'] == protocol['archive'] and
         identity(selection['archive_index']) == pin(raw['archive_index']) and
         selection['worlds'] == 177 and selection['states'] == 76984 and
         len(selection['cases']) == 177, 'previous reward export uses identical original archive')
    reward = manifest(data['reward_manifest'])
    risk = manifest(data['risk_manifest'])
    need(risk['CASE_INDEX.json'] == pin(raw['risk_case_index']) and
         risk['RESULT.json'] == pin(raw['risk_result']), 'saved completed risk metadata identities')
    need(data['risk_result']['complete'] is True and
         data['risk_result']['statistics']['states'] == 76984 and
         data['risk_result']['statistics']['worlds'] == 177 and
         data['risk_protocol']['metadata_inputs']['reward_manifest'] ==
         data['risk_result']['metadata_inputs']['reward_manifest'] and
         identity(data['risk_protocol']['metadata_inputs']['reward_manifest']) == pin(raw['reward_manifest']),
         'same completed risk/reward parent source binding')
    risk_cases = data['risk_case_index']
    need(type(risk_cases) is list and len(risk_cases) == 177, 'complete saved risk case metadata')
    rows = []
    for ordinal, (case, selected, risk_case) in enumerate(zip(
            source_cases[:177], selection['cases'], risk_cases)):
        budget()
        need(all(case[k] == selected[k] for k in AXIS) and
             case['ordinal'] == ordinal and case['fit'] is True and
             case['group'] == 'development177' and
             case['output_name'] == f'development_{ordinal:03d}' and
             all(risk_case[k] == case[k] for k in ('ordinal', 'case_id', 'split', 'states')),
             'same exact ordered development177 axis')
        need(sealed['block_provenance'][case['output_name']]['kind'] ==
             'reused_original_complete_block', 'all177 original complete head blocks')
        tables = {}
        for arm in (PARENT, *ARMS):
            name = case['output_name'] + '/' + arm + '_ACTIONS.u8'
            tables[arm] = ref('v3/applied/' + name, sealed['actions'][name])
        parent = tables[PARENT]
        need(identity(parent) == identity(selected['roles']['parent_actions']) and
             parent['logical_name'] == selected['roles']['parent_actions']['logical_name'] and
             identity(parent) == reward[case['output_name'] + '/PARENT_ACTIONS.u8'],
             'original saved parent actions equal reward/risk parent bytes')
        risk_name = f'development_{ordinal:03d}_RISK_GATE.json.gz'
        need(risk_case['output']['name'] == risk_name and
             identity(risk_case['output']) == risk[risk_name], 'risk file pin only; unopened')
        rows.append({key: case[key] for key in AXIS} | dict(actions=tables,
            risk_gate_reference=risk_case['output'],
            original_block_provenance=sealed['block_provenance'][case['output_name']]))
    need(all(c['fit'] is False for c in source_cases[177:]) and
         sum(c['states'] for c in rows) == 76984 and
         Counter(c['split'] for c in rows) == dict(old=1, train=16, validation=16, iid=72, ood=72),
         'frozen177 selection and all splits; no post-result selection')
    return rows, parameter_refs, raw['archive_index'], raw['parameter_seal']


def extract(protocol, allowed, writer, budget):
    log = []
    cases, parameters, index_bytes, parameter_bytes = bind(protocol, allowed, log, budget)
    writer.bytes('ORIGINAL_PARAMETER_SEAL.json', parameter_bytes)
    writer.json('MODEL_IDENTITIES.json', dict(parent=protocol['parent_model'], arms=parameters,
        parameter_payloads_read=False, head_or_model_execution=False))
    archive = protocol['archive']
    handle, before = open_fixed(archive, allowed)
    cache = {}
    with handle:
        digest = hashlib.sha256()
        while True:
            budget()
            block = handle.read(1 << 20)
            if not block:
                break
            digest.update(block)
        need(digest.hexdigest() == archive['sha256'], 'entire fixed original archive SHA')
        handle.seek(0)
        with zipfile.ZipFile(handle) as zipped:
            infos = zipped.infolist()
            need(len(infos) <= 20232 and len({x.filename for x in infos}) == len(infos),
                 'bounded archive central directory without duplicate names')
            by_name = {x.filename: x for x in infos}
            def member(name, expected):
                budget()
                info = by_name[name]
                need(not info.is_dir() and not info.flag_bits & 1 and
                     info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) and
                     info.file_size == expected['bytes'] and info.file_size <= META_CAP,
                     'declared bounded unencrypted archive member')
                with zipped.open(info) as stream:
                    body = stream.read(expected['bytes'] + 1)
                need(pin(body) == identity(expected), 'complete selected member byte identity')
                return body
            need(member('ARCHIVE_INDEX.json', pin(index_bytes)) == index_bytes,
                 'embedded index matches fixed standalone index')
            selected = {ref['archive_member']: identity(ref)
                        for case in cases for ref in case['actions'].values()}
            need(len(selected) <= 1416 and sum(x['bytes'] for x in selected.values()) <= 615872,
                 'bounded unique selected u8 assets')
            for name, expected in selected.items():
                cache[name] = member(name, expected)
            need(stable_fields(before) == stable_fields(os.fstat(handle.fileno())),
                 'unchanged fixed archive through selected reads')
    output_cases = []
    for case in cases:
        budget()
        table_outputs = {}
        for arm in (PARENT, *ARMS):
            ref = case['actions'][arm]
            body = cache[ref['archive_member']]
            need(len(body) == case['states'] and all(value < 6 for value in body),
                 'original u8 action axis and code range only')
            name = f"{case['output_name']}_{arm}_ACTIONS.u8"
            table_outputs[arm] = writer.bytes(name, body)
        output_cases.append({key: case[key] for key in AXIS} | dict(actions=table_outputs,
            original_action_assets=case['actions'], risk_gate_reference=case['risk_gate_reference'],
            original_block_provenance=case['original_block_provenance']))
    writer.json('CASE_INDEX.json', output_cases)
    writer.json('FIXED_METADATA_READ_LOG.json', log)
    writer.json('SELECTED_ARCHIVE_MEMBERS.json', dict(metadata=['ARCHIVE_INDEX.json'],
        action_assets=[dict(member=name, **selected[name]) for name in sorted(selected)],
        nonselected_members_decompressed=0))
    return dict(complete=True, cases=177, states=76984, arms=list(ARMS),
        original305_seal_bound=True, original_parameters_bound=True,
        original_parent_actions_identical_to_reward_risk_parent=True,
        saved_action_tables_exported=1416, candidate_action_bytes=538888,
        parent_action_bytes=76984, selected_unique_action_assets=len(selected),
        selected_unique_action_bytes=sum(x['bytes'] for x in selected.values()),
        metadata_archive_members_decoded=1, action_codes_checked=615872,
        split_counts=dict(Counter(c['split'] for c in cases)),
        metadata_inputs=protocol['metadata_inputs'], archive=archive,
        new_model_forwards=0, new_hidden_or_head_forwards=0, new_action_argmax_decodes=0,
        new_DP=0, new_LP=0, new_gradient_steps=0, new_worlds=0,
        parameter_payloads_decoded=0, own_or_independent_law_members_decoded=0,
        risk_gate_members_decoded=0, quality_or_risk_comparisons=0,
        all_worlds_previously_exposed=True, production_NDU=False)

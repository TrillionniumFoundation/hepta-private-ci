"""Original manifest joins and exact-byte role loading for the one fixed teacher."""
from collections import Counter
from pathlib import Path
import math
import struct
from bounded_io import need, pin, unique

AXIS = ('ordinal','output_name','case_id','group','split','states')
ROLES = ('teacher','own','hidden48','parent_q6','parent_actions')
SPLITS = dict(old=1, train=16, validation=16, iid=72, ood=72)


def manifest(rows):
    need(type(rows) is list and len(rows) <= 2048, 'bounded original output manifest')
    answer = {}
    for row in rows:
        need(type(row) is dict and set(row) == {'name','bytes','sha256'} and
            row['name'] not in answer and not row['name'].startswith('/') and
            '..' not in Path(row['name']).parts, 'unique relative source object')
        answer[row['name']] = row
    return answer


def ref_identity(ref):
    return {k: ref[k] for k in ('bytes','sha256')}


def bind(index, reader, extra_metadata):
    need(index['worlds'] == 177 and index['states'] == 76984 and
        index['teacher_arm'] == 'filtered_direct_q147' and len(index['cases']) == 177,
        'fixed teacher and complete exposed-world axis')
    need(set(index['common']) == {'PARENT_BODY196.f64le','REFERENCE_BODY196.f64le',
        'PARAMETER_BINDING.json','ACTION_AFFINE_SCHEMA.json'}, 'only four fixed common inputs')
    data = {k: unique(reader.read(v)) for k,v in index['metadata_inputs'].items()}
    data.update({k: unique(reader.read(v)) for k,v in extra_metadata.items()})
    fm = manifest(data['filter_OUTPUT_MANIFEST.json'])
    rm = manifest(data['reward_OUTPUT_MANIFEST.json'])
    fc, rc = data['filter_CASE_INDEX.json'], data['reward_CASE_INDEX.json']
    seal = data['filter_global_seal']
    need(len(fm) == 1427 and len(rm) == 716 and len(fc) == len(rc) == len(seal['cases']) == 177,
        'three original full axes')
    need(seal['schema'] == 'hepta.fixed-joint-gate-filter-seal.v1' and
        seal['event'] == 'wsp0b80-old196-joint-gate-filter-development177-once-v1' and
        seal['worlds'] == 177 and seal['states'] == 76984 and
        seal['action_files'] == 1239 and seal['before_any_own_risk_or_payoff_payload_read'] is True,
        'fixed completed all-seven filter construction seal')
    need(fm['GLOBAL_FILTER_SEAL.json'] == dict(name='GLOBAL_FILTER_SEAL.json',
        **ref_identity(extra_metadata['filter_global_seal'])), 'full original filter seal bytes')
    need(data['filter_RESULT.json']['complete'] is True and data['reward_RESULT.json']['complete'] is True,
        'completed saved construction/evaluation and reward export')
    need(data['filter_RESULT.json']['seal'] == fm['GLOBAL_FILTER_SEAL.json'], 'evaluated fixed global filter seal')
    for kind, mapping in (('filter',fm),('reward',rm)):
        for name in ('RESULT.json','CASE_INDEX.json'):
            need(mapping[name] == dict(name=name,**ref_identity(index['metadata_inputs'][kind+'_'+name])),
                'original result/index manifest binding')
    for i, case in enumerate(index['cases']):
        name = f'development_{i:03d}'
        need(case['ordinal'] == i and case['output_name'] == name and case['group'] == 'development177' and
            type(case['states']) is int and 1 <= case['states'] <= 1035 and
            set(case['roles']) == set(ROLES), 'exact fixed case role axis')
        need(all(case[k] == fc[i][k] for k in ('ordinal','case_id','group','split','states')) and
            all(case[k] == seal['cases'][i][k] for k in AXIS), 'case metadata and original seal equality')
        expected_names = dict(teacher=name+'_filtered_direct_q147_ACTIONS.u8',
            own=name+'/OWN_SAFE_INPUTS.json.gz', hidden48=name+'/H48.f64le.gz',
            parent_q6=name+'/PARENT_Q6.f64le.gz', parent_actions=name+'/PARENT_ACTIONS.u8')
        need(rc[i] == rm[expected_names['own']], 'reward ordered own-input member')
        for role, selected in case['roles'].items():
            owner = fm if role == 'teacher' else rm
            expected = owner[expected_names[role]]
            need(expected == dict(name=expected_names[role], **ref_identity(selected)), 'all selected payload member pins')
            origin = Path(index['metadata_inputs'][('filter' if role == 'teacher' else 'reward')+'_OUTPUT_MANIFEST.json']['path']).parent
            need(selected['path'] == str(origin/expected_names[role]), 'original exact source path')
        need(seal['cases'][i]['filtered']['direct_q147'] == fm[expected_names['teacher']],
            'pre-evaluation sealed sole teacher')
    need(Counter(x['split'] for x in index['cases']) == SPLITS and
        sum(x['states'] for x in index['cases']) == 76984 and
        max(x['states'] for x in index['cases']) == 1035, 'complete split and exact maximum state count')
    need(sum(r['bytes'] for c in index['cases'] for r in c['roles'].values())+
        sum(r['bytes'] for r in index['common'].values()) == 28486330, 'exact fixed payload bytes')
    for name, ref in index['common'].items():
        need(rm[name] == dict(name=name,**ref_identity(ref)), 'original shared parameter metadata pin')
    return data


def common(index, reader):
    values = {name: reader.read(ref) for name,ref in index['common'].items()}
    parent, reference = values['PARENT_BODY196.f64le'], values['REFERENCE_BODY196.f64le']
    binding = unique(values['PARAMETER_BINDING.json'])
    schema = unique(values['ACTION_AFFINE_SCHEMA.json'])
    need(pin(parent) == binding['parent_body'] and pin(reference) == binding['reference_body'],
        'actual body identities before new arithmetic')
    return parent, reference, binding, schema


def load_case(case, reader):
    refs, n = case['roles'], case['states']
    teacher, parent = reader.read(refs['teacher']), reader.read(refs['parent_actions'])
    law = unique(reader.expand(reader.read(refs['own'])))
    hidden = reader.expand(reader.read(refs['hidden48']), 384*n)
    scores = reader.expand(reader.read(refs['parent_q6']), 48*n)
    need(law['schema'] == 'hepta.reward147.own-parent-sparse-export.v1' and
        all(law[k] == case[k] for k in AXIS) and law['root'] == 0 and
        law['feature_ref'] == case['output_name']+'/H48.f64le.gz' and
        law['parent_score_ref'] == case['output_name']+'/PARENT_Q6.f64le.gz', 'same original feature/own state semantics')
    need(len(teacher) == len(parent) == len(law['masks']) == len(law['normalized_own_edges']) == n,
        'all original byte/mask/edge extents')
    need(pin(parent) == ref_identity(law['input_roles']['parent_actions']), 'original parent action source')
    for s, mask in enumerate(law['masks']):
        need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask) and
            mask[0] and mask[4] and mask[5] and parent[s] < 6 and teacher[s] < 6 and
            mask[parent[s]] and mask[teacher[s]], 'complete legal parent/teacher axis')
    need(all(math.isfinite(row[0]) and -1 <= row[0] <= 1 for row in struct.iter_unpack('<d',hidden)),
        'every original cached hidden word finite and in tanh range')
    need(all(math.isfinite(row[0]) for row in struct.iter_unpack('<d',scores)), 'every original saved Q word finite')
    return dict(teacher=teacher, parent=parent, law=law, hidden=hidden, scores=scores)

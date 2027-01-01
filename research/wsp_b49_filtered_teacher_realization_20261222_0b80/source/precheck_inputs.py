"""Closed metadata binding and saved bytes for the sole fixed B49 teacher."""
from collections import Counter
from pathlib import Path
from bounded_io import need, pin, unique
from predecessor_checks import verify as verify_predecessors

AXIS = ('ordinal','output_name','case_id','group','split','states')
ROLES = ('teacher','own','hidden48','parent_q6')
SPLITS = dict(old=1,train=16,validation=16,iid=72,ood=72)


def identity(ref):
    return {k:ref[k] for k in ('bytes','sha256')}


def manifest(rows, count):
    need(type(rows) is list and len(rows)==count, 'complete original manifest count')
    answer={}
    for row in rows:
        need(type(row) is dict and set(row)=={'name','bytes','sha256'} and
             type(row['name']) is str and row['name'] not in answer and
             not row['name'].startswith('/') and '..' not in Path(row['name']).parts,
             'unique original relative manifest name')
        answer[row['name']]=row
    return answer


def provenance_refs(controls):
    refs=[controls['producer_result']]
    need(set(controls['executions'])=={'filter','reward_export','parent_producer'},
         'only three known successful predecessor identities')
    for value in controls['executions'].values():
        if 'combined' in value:
            refs.append(value['combined'])
        else:
            refs.extend((value['status'],value['logs']))
    return refs


def bind(protocol, index, reader):
    need(index['schema']=='hepta.b49-fixed-teacher-g-precheck-inputs-draft.v1' and
         index['worlds']==177 and index['states']==76984 and
         index['maximum_states_per_world']==1035 and
         index['teacher']=='filtered_direct_belief49' and len(index['cases'])==177 and
         index['original_payload_files']==708 and index['payload_bytes']==28397531,
         'fixed sole teacher and full exposed-world axis')
    controls=protocol['provenance']
    need(identity(controls['producer_result'])==index['original_producer_result'],
         'same completed original producer result')
    metas=index['original_metadata_inputs']
    need(set(metas)=={'filter_CASE_INDEX.json','filter_OUTPUT_MANIFEST.json','filter_RESULT.json',
                     'reward_CASE_INDEX.json','reward_OUTPUT_MANIFEST.json','reward_RESULT.json'},
         'six original metadata roles')
    refs=list(metas.values())+[index['original_global_seal']]+provenance_refs(controls)
    need(len({r['path'] for r in refs})==len(refs), 'unique metadata paths')
    reader.scope.reads.update(r['path'] for r in refs)
    predecessors=verify_predecessors(controls,reader.read)
    data={k:unique(reader.read(v)) for k,v in metas.items()}
    seal=unique(reader.read(index['original_global_seal']))
    fm=manifest(data['filter_OUTPUT_MANIFEST.json'],1427)
    rm=manifest(data['reward_OUTPUT_MANIFEST.json'],716)
    producer=predecessors['producer_source_bindings']
    for source_key,meta_key in (('reward_manifest','reward_OUTPUT_MANIFEST.json'),
                               ('reward_case_index','reward_CASE_INDEX.json'),
                               ('reward_result','reward_RESULT.json')):
        need(producer['metadata_inputs'][source_key]==metas[meta_key],
             'actual parent producer binds this precise reward export')
    need(producer['source_files']['ORIGINAL_NUMERIC_PROFILE.json']==index['original_producer_profile'] and
         identity(producer['parent_body'])==identity(rm['PARENT_BODY196.f64le']),
         'same original producer profile and parent parameter identity')
    for source_key,meta_key in (('reward_manifest','reward_OUTPUT_MANIFEST.json'),
                               ('reward_case_index','reward_CASE_INDEX.json')):
        need(seal['metadata_inputs'][source_key]==metas[meta_key],
             'filtered teacher seal binds this precise reward state export')
    fc,rc=data['filter_CASE_INDEX.json'],data['reward_CASE_INDEX.json']
    need(type(fc) is list and type(rc) is list and len(fc)==len(rc)==len(seal['cases'])==177,
         'all original ordered case axes')
    need(seal['schema']=='hepta.fixed-joint-gate-filter-seal.v1' and
         seal['event']=='wsp0b80-old196-joint-gate-filter-development177-once-v1' and
         seal['worlds']==177 and seal['states']==76984 and seal['action_files']==1239 and
         seal['before_any_own_risk_or_payoff_payload_read'] is True,
         'fixed pre-evaluation full seven-arm filter seal')
    need(fm['GLOBAL_FILTER_SEAL.json']==dict(name='GLOBAL_FILTER_SEAL.json',
         **identity(index['original_global_seal'])), 'original complete seal bytes')
    need(data['filter_RESULT.json']['complete'] is True and data['reward_RESULT.json']['complete'] is True and
         data['filter_RESULT.json']['seal']==fm['GLOBAL_FILTER_SEAL.json'],
         'original completed results bound to the evaluated seal')
    for kind,mapping in (('filter',fm),('reward',rm)):
        for name in ('RESULT.json','CASE_INDEX.json'):
            need(mapping[name]==dict(name=name,**identity(metas[kind+'_'+name])),
                 'original result/index complete manifest identity')
    totals=Counter();payload_refs=[]
    for i,case in enumerate(index['cases']):
        name=f'development_{i:03d}'
        need(case['ordinal']==i and case['output_name']==name and case['group']=='development177' and
             type(case['states']) is int and 1<=case['states']<=1035 and
             set(case['roles'])==set(ROLES), 'exact case and four-role axes')
        need(all(case[k]==fc[i][k] for k in ('ordinal','case_id','group','split','states')) and
             all(case[k]==seal['cases'][i][k] for k in AXIS), 'case identities joined with original seal')
        names=dict(teacher=name+'_filtered_direct_belief49_ACTIONS.u8',
                   own=name+'/OWN_SAFE_INPUTS.json.gz', hidden48=name+'/H48.f64le.gz',
                   parent_q6=name+'/PARENT_Q6.f64le.gz')
        need(rc[i]==rm[names['own']], 'ordered original own member')
        for role,ref in case['roles'].items():
            owner=fm if role=='teacher' else rm
            parent=Path(metas[('filter' if role=='teacher' else 'reward')+'_OUTPUT_MANIFEST.json']['path']).parent
            need(owner[names[role]]==dict(name=names[role],**identity(ref)) and
                 ref['path']==str(parent/names[role]), 'every selected role has original owner/path/bytes/SHA')
            totals[role]+=ref['bytes'];payload_refs.append(ref)
        need(seal['cases'][i]['filtered']['direct_belief49']==fm[names['teacher']] and
             case['roles']['teacher']['bytes']==case['states'], 'pre-evaluation B49 teacher byte extent')
        need(identity(seal['cases'][i]['source_actions']['E6_BASELINE'])==
             identity(rm[name+'/PARENT_ACTIONS.u8']), 'same sealed parent action origin without reading actions')
    need(Counter(c['split'] for c in index['cases'])==SPLITS and
         sum(c['states'] for c in index['cases'])==76984 and
         max(c['states'] for c in index['cases'])==1035,
         'full fixed splits, states and exact maximum')
    need(len({c['case_id'] for c in index['cases']})==177,'all fixed case identities unique')
    need(dict(totals)==index['role_bytes'] and sum(totals.values())==28397531 and
         len(payload_refs)==len({r['path'] for r in payload_refs})==708,
         'complete original payload byte/role accounting')
    reader.scope.reads.update(r['path'] for r in payload_refs)
    return dict(predecessors=predecessors,filter_seal=identity(index['original_global_seal']),
                metadata_files=len(refs),payload_files=708,payload_bytes=28397531,
                full_original_teacher_bound_before_payload_read=True)


def load_case(case, reader):
    refs,n=case['roles'],case['states']
    teacher=reader.read(refs['teacher'])
    law=unique(reader.expand(reader.read(refs['own'])))
    hidden=reader.expand(reader.read(refs['hidden48']),384*n)
    scores=reader.expand(reader.read(refs['parent_q6']),48*n)
    need(law['schema']=='hepta.reward147.own-parent-sparse-export.v1' and
         all(law[k]==case[k] for k in AXIS) and law['root']==0 and
         law['feature_ref']==case['output_name']+'/H48.f64le.gz' and
         law['parent_score_ref']==case['output_name']+'/PARENT_Q6.f64le.gz',
         'same original full state, feature and fixed score axis')
    need(len(teacher)==len(law['masks'])==len(law['normalized_own_edges'])==n,
         'complete teacher/mask/edge extents')
    for s,mask in enumerate(law['masks']):
        need(type(mask) is list and len(mask)==6 and all(type(v) is bool for v in mask) and
             mask[0] and mask[4] and mask[5] and teacher[s]<6 and mask[teacher[s]],
             'full original teacher legal axis with both terminals and STOP')
    return dict(teacher=teacher,law=law,hidden=hidden,scores=scores)

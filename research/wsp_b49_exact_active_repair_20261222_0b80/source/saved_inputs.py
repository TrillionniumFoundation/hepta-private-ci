"""Closed original-output binding; no world, graph, encoder or QP input reads."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import math
import re
import struct
from bounded_io import need, unique
from predecessor_checks import unwrap, durable_receipt

OLD_ROOT = '/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'
OLD_KEY = 'wsp0b80-b49-shared-head-real-once-v1'
OLD_JOB = '1a29e8e91f9-d253-b7bd'
ACTIVE = (1852,1786,960,1551,1762,367,236,1905,392,1534,263,1248,961,792,
          906,1778,1717,1913,1781,1944,1698,92,1448)
ROLES = ('hidden', 'scores', 'axis', 'parent', 'system')
METADATA = {'protocol','top_result','terminal','request','start','proposal'} | {
    phase+'_'+kind for phase in ('prepare','solve','actual') for kind in ('result','seal')}


def identity(ref):
    return {key:ref[key] for key in ('bytes','sha256')}


def rational(text, work):
    need(type(text) is str and len(text) <= 9868 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?',text), 'bounded exact rational syntax')
    need(all(len(part.lstrip('-')) <= 4933 for part in text.split('/')), 'pre-int rational digits')
    value = work.value(F(text))
    need(str(value) == text, 'canonical saved rational')
    return value


def bind(index, reader, protocol):
    need(index['schema']=='hepta.b49-exact-active-inputs.v1' and
         index['old_root']==OLD_ROOT and index['old_event_key']==OLD_KEY and
         index['old_job_id']==OLD_JOB and index['active_indices']==list(ACTIVE),
         'one fixed prior event and original ordered23 active rows')
    refs=index['metadata'];need(set(refs)==METADATA, 'complete bounded original metadata axis')
    reader.scope.reads.update(ref['path'] for ref in refs.values())
    values={name:unique(reader.read(ref)) for name,ref in refs.items()}
    old=values['protocol'];top=values['top_result'];terminal=values['terminal']
    need(type(terminal) is list and len(terminal)==2, 'original complete H status and logs')
    receipt=durable_receipt(*terminal,OLD_JOB)
    request=values['request'];start=unwrap(values['start'])['job']
    need(request['host']=='rog' and request['idempotency_key']==OLD_KEY and
         request['cwd']==OLD_ROOT and request['executable']=='/bin/bash' and
         request['args']==[OLD_ROOT+'/run_real_once.sh',refs['protocol']['sha256']] and
         start['id']==OLD_JOB and all(start[key]==request[key] for key in
             ('args','cwd','executable','host','idempotency_key')), 'original request/start/source binding')
    need(old['status']=='FROZEN_REVIEWED_ONCE' and old['execution_authorized'] is True and
         old['event_key']==OLD_KEY and old['root']==OLD_ROOT and
         old['source_files']==index['prior_source_files'], 'unchanged complete original source contract')
    for name in ('actual_producer.py','body_geometry.py','cached_program.py','joint_deploy.original.py'):
        need(old['source_files'][name]==protocol['source_files'][name], 'exact original producer/word source reuse')
    need(identity(old['original_numeric_profile'])==identity(protocol['original_numeric_profile']),
         'same original complete producer profile')
    need(top['complete'] is True and top['failure'] is None and top['event_key']==OLD_KEY and
         top['protocol_sha256']==refs['protocol']['sha256'] and top['teacher']=='filtered_direct_belief49'
         and top['worlds']==177 and top['support_states']==1236 and
         top['actual_teacher_realized'] is False, 'complete original failed candidate is retained')
    logs=unwrap(terminal[1]);response=unique(bytes.fromhex(logs['stdout']['bytes_hex']))
    need(response['complete'] is True and response['event_key']==OLD_KEY and
         response['result']['path']==OLD_ROOT+'/real_once/RESULT.json' and
         identity(response['result'])==identity(refs['top_result']), 'durable stdout binds original result')
    for phase in ('prepare','solve','actual'):
        seal=values[phase+'_seal'];result=values[phase+'_result']
        need(identity(top['phase_seals'][phase])==identity(refs[phase+'_seal']) and
             seal['complete'] is True and seal['phase']==phase and seal['event_key']==OLD_KEY and
             seal['protocol_sha256']==refs['protocol']['sha256'] and
             identity(seal['result'])==identity(refs[phase+'_result']) and
             result['complete'] is True and result['phase']==phase and result['event_key']==OLD_KEY and
             result['protocol_sha256']==refs['protocol']['sha256'] and
             result['analysis']==top['phases'][phase], 'complete original phase seal/result/aggregate join')
        need(len(seal['files'])<=64 and len({row['name'] for row in seal['files']})==len(seal['files']),
             'unique bounded original sealed file axis')
        for ref in result['analysis'].get('files',{}).values():
            need(any(all(item[key]==ref[key] for key in ('path','bytes','sha256')) for item in seal['files']),
                 'original analysis artifact is in whole phase seal')
    prepared=top['phases']['prepare'];solved=top['phases']['solve'];actual=top['phases']['actual']
    need(prepared['branch']=='ONE_BOUNDED_CONVEX_PROPOSAL' and prepared['row_count']==1977 and
         prepared['zero_rows']==prepared['modular_rank']==0 and prepared['support_rows']==1236 and
         prepared['counts']['fixed_slabs']==741 and prepared['counts']['submit_minus']==243 and
         prepared['counts']['submit_plus']==252, 'complete original exact-inner system scope')
    need(solved['solver_calls']==1 and solved['proposal_status']=='FLOAT_TOLERANCE_REACHED' and
         solved['exact_inner_rows_pass'] is False and solved['exact_inner_row_failures']==10 and
         actual['teacher_action_mismatches']==1 and actual['accepted'] is False and
         actual['teacher_PMF_reused'] is False, 'original near-miss outcome never relabeled')
    proposal=values['proposal']
    need(identity(solved['files']['proposal'])==identity(refs['proposal']) and
         proposal['active_indices']==list(ACTIVE) and proposal['status']=='FLOAT_TOLERANCE_REACHED',
         'unaltered prior active list; saved floating point is not the repair center')
    need(set(index['payloads'])==set(ROLES), 'only five compact saved roles admitted')
    for role,ref in index['payloads'].items():
        need(ref==prepared['files'][role] and ref['path'].startswith(OLD_ROOT+'/real_once/prepare/'),
             'exact original compact source role')
    reader.scope.reads.update(ref['path'] for ref in index['payloads'].values())
    return dict(complete=True,original_H=receipt,old_result=refs['top_result'],
                prepared=prepared,active_indices=list(ACTIVE),old_candidate_accepted=False,
                original_source_contract=refs['protocol'],no_prior_science_reexecution=True)


def load_compact(index, reader, work, budget, *, with_system):
    refs=index['payloads']
    hraw=reader.read(refs['hidden']);qraw=reader.read(refs['scores'])
    axes=unique(reader.read(refs['axis']));parent=reader.read(refs['parent'])
    need(len(hraw)==1236*384 and len(qraw)==1236*48 and len(parent)==1568 and
         type(axes) is list and len(axes)==1236, 'complete original compact1236/49/196 extent')
    features=[];seen=set()
    for i,axis in enumerate(axes):
        budget();hb=hraw[i*384:(i+1)*384];qb=qraw[i*48:(i+1)*48]
        need(hashlib.sha256(hb).hexdigest()==axis['hidden_sha256'] and
             hashlib.sha256(qb).hexdigest()==axis['q6_sha256'], 'each original support word block')
        h=struct.unpack('<48d',hb);q=struct.unpack('<6d',qb)
        need(all(math.isfinite(x) and abs(x)<=1 for x in h) and
             all(math.isfinite(x) for x in q) and q[0]==0, 'bounded finite original support and legal zero STOP')
        mask=axis['mask'];teacher=axis['teacher'];source=axis['source']
        need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask) and
             all(mask[a] for a in (0,4,5)) and type(teacher) is int and 0<=teacher<6 and mask[teacher],
             'original terminal legality and fixed filtered teacher')
        key=(source['ordinal'],source['state'])
        need(key not in seen and type(key[0]) is int and 0<=key[0]<177 and
             type(key[1]) is int and key[1]>=0, 'unique original supported world/state')
        seen.add(key)
        if with_system:features.append(tuple(work.value(F.from_float(x)) for x in h)+(F(1),))
    need(len({axis['source']['ordinal'] for axis in axes})==177, 'complete177 support axis')
    if not with_system:return None,axes,parent,hraw,qraw
    system=unique(reader.read(refs['system']))
    need(system['schema']=='hepta.b49-shared-logit-system.v1' and system['parameter_dimension']==49 and
         system['support_rows']==1236 and system['strict_margin']=='1/1099511627776' and
         system['zero_row_indices']==[] and system['branch']=='ONE_BOUNDED_CONVEX_PROPOSAL',
         'unchanged original1977 rational inward constraints')
    for role in ('hidden','scores','axis','parent'):
        need(system['original_support'][role]==refs[role], 'saved system binds exact compact words')
    rows=system['inequalities'];need(type(rows) is list and len(rows)==1977, 'all original inequalities retained')
    for row in rows:
        need(type(row['feature']) is int and 0<=row['feature']<1236 and type(row['sign']) is int and
             row['sign'] in (-1,1), 'strict signed row axis')
        row['bound']=rational(row['bound'],work)
    need(len(system['descriptions'])==1236 and all(description['support_row']==i and
         description['source']==axes[i]['source'] and description['teacher']==axes[i]['teacher']
         for i,description in enumerate(system['descriptions'])), 'all original row descriptions and teacher identities')
    system['features']=features
    return system,axes,parent,hraw,qraw

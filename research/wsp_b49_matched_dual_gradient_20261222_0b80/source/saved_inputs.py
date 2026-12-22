"""Closed original prepare outputs; no prior active-set or candidate payload."""
from fractions import Fraction as F
import hashlib,math,re,struct
from bounded_io import need,unique
from predecessor_checks import unwrap,durable_receipt

OLD_ROOT='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'
OLD_KEY='wsp0b80-b49-shared-head-real-once-v1'
OLD_JOB='1a29e8e91f9-d253-b7bd'
ROLES=('hidden','scores','axis','parent','system')
METADATA={'protocol','top_result','terminal','request','start','prepare_result','prepare_seal'}


def identity(ref):return {k:ref[k] for k in ('bytes','sha256')}


def rational(text,work):
    need(type(text) is str and len(text)<=9868 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?',text),'bounded canonical rational')
    need(all(len(p.lstrip('-'))<=4933 for p in text.split('/')),'pre-int rational digits')
    value=work.value(F(text));need(str(value)==text,'canonical exact saved rational')
    return value


def bind(index,reader,protocol):
    need(index['schema']=='hepta.b49-matched-gradient-inputs.v1' and
         index['old_root']==OLD_ROOT and index['old_event_key']==OLD_KEY and
         index['old_job_id']==OLD_JOB,'single original prepare event')
    need(set(index)=={'schema','old_root','old_event_key','old_job_id','metadata','payloads',
        'prior_source_files','worlds','support_states','inequalities','declared_payload_bytes',
        'forbidden_prior_roles','metadata_only_preparation'},'closed index fields')
    need(index['forbidden_prior_roles']==['active_indices','proposal','multipliers','repaired_candidate'],
         'optimizer cannot consume prior active set or candidate')
    refs=index['metadata'];need(set(refs)==METADATA,'only seven execution metadata files')
    reader.scope.reads.update(ref['path'] for ref in refs.values())
    values={name:unique(reader.read(ref)) for name,ref in refs.items()}
    old,top=values['protocol'],values['top_result']
    terminal=values['terminal'];need(type(terminal) is list and len(terminal)==2,'original two-channel receipt')
    receipt=durable_receipt(*terminal,OLD_JOB)
    request,start=values['request'],unwrap(values['start'])['job']
    need(request['host']=='rog' and request['idempotency_key']==OLD_KEY and request['cwd']==OLD_ROOT
         and request['executable']=='/bin/bash' and
         request['args']==[OLD_ROOT+'/run_real_once.sh',refs['protocol']['sha256']]
         and start['id']==OLD_JOB and all(start[k]==request[k] for k in
             ('host','args','cwd','executable','idempotency_key')),'original request/start/source identity')
    need(old['status']=='FROZEN_REVIEWED_ONCE' and old['execution_authorized'] is True
         and old['root']==OLD_ROOT and old['event_key']==OLD_KEY and
         old['source_files']==index['prior_source_files'],'whole fixed prior source closure')
    for name in ('body_geometry.py','cached_program.py','joint_deploy.original.py'):
        need(old['source_files'][name]==protocol['source_files'][name],'original word and AST source')
    need(identity(old['original_numeric_profile'])==identity(protocol['original_numeric_profile']),
         'unchanged original numerical producer profile')
    need(top['complete'] is True and top['failure'] is None and top['event_key']==OLD_KEY
         and top['protocol_sha256']==refs['protocol']['sha256'] and top['worlds']==177
         and top['support_states']==1236 and top['teacher']=='filtered_direct_belief49',
         'complete original bounded support preparation')
    logs=unwrap(terminal[1]);response=unique(bytes.fromhex(logs['stdout']['bytes_hex']))
    need(response['complete'] is True and response['event_key']==OLD_KEY and
         response['result']['path']==OLD_ROOT+'/real_once/RESULT.json' and
         identity(response['result'])==identity(refs['top_result']),'durable stdout binds top result')
    seal,result=values['prepare_seal'],values['prepare_result']
    need(identity(top['phase_seals']['prepare'])==identity(refs['prepare_seal']) and
         seal['complete'] is True and seal['phase']=='prepare' and seal['event_key']==OLD_KEY and
         seal['protocol_sha256']==refs['protocol']['sha256'] and
         identity(seal['result'])==identity(refs['prepare_result']) and
         result['complete'] is True and result['phase']=='prepare' and result['event_key']==OLD_KEY
         and result['protocol_sha256']==refs['protocol']['sha256'] and
         result['analysis']==top['phases']['prepare'],'complete original prepare join')
    prepared=result['analysis']
    need(prepared['complete'] is True and prepared['row_count']==1977 and
         prepared['support_rows']==1236 and prepared['worlds']==177,'fixed support/row counts')
    need(len(seal['files'])<=64 and len({r['name'] for r in seal['files']})==len(seal['files']),
         'unique bounded original prepare seal')
    need(set(index['payloads'])==set(ROLES),'only five compact scientific roles')
    for role,ref in index['payloads'].items():
        need(ref==prepared['files'][role] and ref['path'].startswith(OLD_ROOT+'/real_once/prepare/')
             and any(all(item[k]==ref[k] for k in ('path','bytes','sha256')) for item in seal['files']),
             'original source role belongs to whole sealed preparation')
    need(sum(ref['bytes'] for ref in index['payloads'].values())==index['declared_payload_bytes']<=4<<20,
         'complete small saved payload extent')
    reader.scope.reads.update(ref['path'] for ref in index['payloads'].values())
    return dict(complete=True,original_H=receipt,original_prepare_seal=refs['prepare_seal'],
        original_prepare_result=refs['prepare_result'],original_protocol=refs['protocol'],
        original_payloads=index['payloads'],prior_active_or_candidate_payload_reads=0,
        no_prior_science_reexecution=True)


def load_compact(refs,original_refs,reader,work,budget,*,with_system):
    need(set(refs)==set(original_refs)==set(ROLES),'five complete compact roles')
    for role in ROLES:need(identity(refs[role])==identity(original_refs[role]),'copies preserve original bytes')
    raw={role:reader.read(refs[role]) for role in ROLES if with_system or role!='system'}
    hraw,qraw,parent=raw['hidden'],raw['scores'],raw['parent'];axes=unique(raw['axis'])
    need(len(hraw)==1236*384 and len(qraw)==1236*48 and len(parent)==1568 and
         type(axes) is list and len(axes)==1236,'complete1236/49/196 extent')
    features=[];seen=set()
    for i,axis in enumerate(axes):
        budget();hb=hraw[i*384:(i+1)*384];qb=qraw[i*48:(i+1)*48]
        need(hashlib.sha256(hb).hexdigest()==axis['hidden_sha256'] and
             hashlib.sha256(qb).hexdigest()==axis['q6_sha256'],'each original support word block')
        h,q=struct.unpack('<48d',hb),struct.unpack('<6d',qb)
        need(all(math.isfinite(x) and abs(x)<=1 for x in h) and
             all(math.isfinite(x) for x in q) and q[0]==0,'bounded original H/Q and zero STOP')
        mask,teacher,source=axis['mask'],axis['teacher'],axis['source']
        need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask) and
             all(mask[a] for a in (0,4,5)) and type(teacher) is int and 0<=teacher<6 and mask[teacher],
             'exact six-action mask and fixed teacher')
        key=(source['ordinal'],source['state'])
        need(key not in seen and type(key[0]) is int and 0<=key[0]<177 and
             type(key[1]) is int and key[1]>=0,'unique original supported world/state')
        seen.add(key)
        if with_system:features.append(tuple(work.value(F.from_float(x)) for x in h)+(F(1),))
    need(len({a['source']['ordinal'] for a in axes})==177,'whole177 world axis')
    if not with_system:return None,axes,parent,hraw,qraw,raw
    system=unique(raw['system'])
    need(system['schema']=='hepta.b49-shared-logit-system.v1' and system['parameter_dimension']==49
         and system['support_rows']==1236 and system['strict_margin']=='1/1099511627776',
         'unchanged original inward constraints')
    for role in ('hidden','scores','axis','parent'):
        need(system['original_support'][role]==original_refs[role],'system binds original compact words')
    rows=system['inequalities'];need(type(rows) is list and len(rows)==1977,'all original rows retained')
    for row in rows:
        need(type(row['feature']) is int and 0<=row['feature']<1236 and type(row['sign']) is int
             and row['sign'] in (-1,1),'strict signed row axis')
        row['bound']=rational(row['bound'],work)
    need(len(system['descriptions'])==1236 and all(d['support_row']==i and
         d['source']==axes[i]['source'] and d['teacher']==axes[i]['teacher']
         for i,d in enumerate(system['descriptions'])),'all original descriptions and teacher identity')
    system['features']=features
    return system,axes,parent,hraw,qraw,raw

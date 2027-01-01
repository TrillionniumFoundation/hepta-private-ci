"""Only the sealed B49 support reports and their original saved H/Q words."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import math
import struct
from bounded_io import need,pin,unique
from predecessor_checks import durable_receipt

AXIS=('ordinal','output_name','case_id','group','split','states')
SPLITS=dict(old=1,train=16,validation=16,iid=72,ood=72)
META_NAMES={'PRECHECK_INDEX.json','PRECHECK_RESULT.json','PRECHECK_AGGREGATE.json',
    'PRECHECK_MANIFEST.json','PRECHECK_PROTOCOL.json','PRECHECK_H_TERMINAL.json',
    'REFERENCE_SEAL.json','REFERENCE_RECOVERY_RESULT.json','REFERENCE_RECOVERY_MANIFEST.json',
    'REFERENCE_H_STATUS.json','REFERENCE_H_LOGS.json','ORIGINAL_NUMERIC_PROFILE.json'}


def identity(ref):return {k:ref[k] for k in ('bytes','sha256')}


def bind(index,reader):
    need(index['schema']=='hepta.b49-shared-head-input-index.v1' and index['teacher']=='filtered_direct_belief49'
        and index['worlds']==177 and index['states']==76984 and index['support_states']==1236
        and len(index['cases'])==177 and index['selected_payload_files']==533,
        'same complete fixed teacher/support axis, never Q147 teacher')
    metas=index['metadata'];need(set(metas)==META_NAMES,'complete declared metadata closure')
    need(len({r['path'] for r in metas.values()})==12,'unique metadata paths')
    reader.scope.reads.update(r['path'] for r in metas.values())
    data={name:unique(reader.read(ref)) for name,ref in metas.items()}
    terminal=data['PRECHECK_H_TERMINAL.json']
    need(type(terminal) is list and len(terminal)==2,'original successful H status and complete log pair')
    precheck=durable_receipt(*terminal,index['precheck_job'])
    recovery_receipt=durable_receipt(data['REFERENCE_H_STATUS.json'],data['REFERENCE_H_LOGS.json'],
                                    index['reference_recovery_job'])
    result,aggregate=data['PRECHECK_RESULT.json'],data['PRECHECK_AGGREGATE.json']
    previous=data['PRECHECK_PROTOCOL.json'];original=data['PRECHECK_INDEX.json']
    need(result['complete'] is True and result['protocol_sha256']==metas['PRECHECK_PROTOCOL.json']['sha256']
        and previous['event_key']=='wsp0b80-b49-fixed-teacher-g-precheck-once-v1'
        and identity(previous['input_index'])==identity(metas['PRECHECK_INDEX.json'])
        and identity(result['complete_aggregate_artifact'])==identity(metas['PRECHECK_AGGREGATE.json']),
        'original frozen successful compatibility analysis identity')
    need(aggregate['complete'] is True and aggregate['teacher']=='filtered_direct_belief49'
        and aggregate['worlds']==177 and aggregate['states']==76984
        and aggregate['counts']['teacher_support_states']==1236
        and aggregate['counts']['support_traversals']==177
        and aggregate['counts']['positive_support_edges']==1059
        and aggregate['counts']['empty_individual_intervals']==0 and aggregate['groups']['empty_groups']==0,
        'full existing support/interval result; no support traversal here')
    manifest=data['PRECHECK_MANIFEST.json']
    need(type(manifest) is list and len(manifest)==193,'complete original output manifest')
    by_path={r['path']:r for r in manifest}
    need(len(by_path)==193,'unique complete original output members')
    seal=data['REFERENCE_SEAL.json'];recovery=data['REFERENCE_RECOVERY_RESULT.json']
    need(seal['candidates']['direct_belief49']['active_heads']==[False,False,False,True]
        and seal['rho_squared_exact']==index['parameter_contract']['rho_squared']
        =='7473634191514381335401/18889465931478580854784'
        and index['parameter_contract']['mutable']==list(range(144,192))+[195]
        and index['parameter_contract']['protected_count']==147,
        'original B49 subspace and original sphere, no Q147 coordinate box')
    recovered={r['name']:r for r in data['REFERENCE_RECOVERY_MANIFEST.json']}
    for role,name in [('parent','ORIGINAL_PARENT_BODY196.f64le'),('reference','REFERENCE_BELIEF_BODY196.f64le')]:
        ref=index['bodies'][role]
        need(identity(recovered[name])==identity(ref)==recovery[role+'_body'] and ref['bytes']==1568,
            'same fully recovered original parameter-body bytes')
    need(recovery['original_seal']==identity(metas['REFERENCE_SEAL.json']), 'recovered B49 budget seal identity')
    producer=aggregate['binding']['predecessors']['producer_source_bindings']
    need(identity(producer['parent_body'])==identity(index['bodies']['parent'])
        and producer['source_files']['ORIGINAL_NUMERIC_PROFILE.json']==identity(metas['ORIGINAL_NUMERIC_PROFILE.json'])
        ==original['original_producer_profile'], 'same parent body and original actual-producer profile')
    cases=index['cases'];payload=[]
    need(len(original['cases'])==len(aggregate['cases'])==177,'all three world axes')
    for i,(case,old,summary) in enumerate(zip(cases,original['cases'],aggregate['cases'])):
        need(all(case[k]==old[k] for k in AXIS) and case['ordinal']==i
            and case['output_name']==f'development_{i:03d}' and case['group']=='development177'
            and all(case[k]==summary[k] for k in ('ordinal','case_id','split','states','support_states','positive_edges')),
            'complete original177 case/support axes')
        need(set(case['roles'])=={'hidden48','parent_q6','precheck_report'},'only saved feature/score/report roles')
        need(case['roles']['hidden48']==old['roles']['hidden48'] and case['roles']['parent_q6']==old['roles']['parent_q6']
            and case['original_teacher_reference_only']==old['roles']['teacher']
            and case['original_own_reference_only']==old['roles']['own'], 'original bytes, own/teacher references not reopened')
        report=case['roles']['precheck_report'];m=by_path[report['path']]
        need(report==summary['output'] and identity(report)==identity(m), 'saved positive-support report is sealed')
        payload.extend(case['roles'].values())
    payload.extend(index['bodies'].values())
    need(Counter(c['split'] for c in cases)==SPLITS and sum(c['states'] for c in cases)==76984
        and sum(c['support_states'] for c in cases)==1236 and len({c['case_id'] for c in cases})==177
        and len(payload)==len({r['path'] for r in payload})==533
        and sum(r['bytes'] for r in payload)==index['selected_payload_bytes']==21451286,
        'complete 177/1236/533 input extent, no data-dependent selection')
    reader.scope.reads.update(r['path'] for r in payload)
    return dict(precheck=precheck,reference_recovery=recovery_receipt,
        original_teacher='filtered_direct_belief49',states=76984,teacher_support_states=1236,
        source_law='same pinned own normalized graph; no law payload opened here',
        metadata_files=12,payload_files=533,payload_bytes=21451286,
        original_profile=identity(metas['ORIGINAL_NUMERIC_PROFILE.json']))


def load_records(index,reader,work,budget):
    records=[];hidden_parts=[];score_parts=[];totals=Counter()
    for case in index['cases']:
        budget();roles=case['roles'];report=unique(reader.read(roles['precheck_report']))
        n=case['states']
        need(report['schema']=='hepta.b49-teacher-g-case.v1' and all(report['case'][k]==case[k] for k in AXIS)
            and report['empty_individual_intervals']==[],'complete saved supported interval case')
        need(report['inputs']['hidden48']==roles['hidden48'] and report['inputs']['parent_q6']==roles['parent_q6']
            and report['inputs']['teacher']==case['original_teacher_reference_only']
            and report['inputs']['own']==case['original_own_reference_only'],'original H/Q/teacher/law source binding')
        support=report['support'];states=support['states'];rows=report['rows']
        need(type(states) is list and len(states)==len(rows)==case['support_states']
            and states==sorted(set(states)) and states and states[0]==0 and all(type(s) is int and 0<=s<n for s in states)
            and support['positive_edges']==case['positive_edges'] and support['roots']==[0],
            'complete previously verified positive-support axis; no new BFS')
        hidden=reader.expand(reader.read(roles['hidden48']),384*n)
        scores=reader.expand(reader.read(roles['parent_q6']),48*n)
        for state,row in zip(states,rows):
            budget();need(row['state']==state and row['ordinal']==case['ordinal'] and row['case_id']==case['case_id']
                and row['split']==case['split'],'saved member identity')
            hraw=hidden[state*384:(state+1)*384];qraw=scores[state*48:(state+1)*48]
            h=struct.unpack('<48d',hraw);q=struct.unpack('<6d',qraw)
            need(all(math.isfinite(x) and abs(x)<=1 for x in h) and all(math.isfinite(x) for x in q) and q[0]==0,
                'only supported H/Q words finite and bounded')
            bits=row['legal_bits'];need(type(bits) is int and 0<=bits<64 and bits&49==49,'original legal STOP/both submissions')
            mask=[bool(bits&(1<<i)) for i in range(6)]
            target=row['teacher'];need(type(target) is int and 0<=target<6 and mask[target],'fixed legal supported teacher')
            need(hashlib.sha256(hraw).hexdigest()==row['hidden_sha256']
                and hashlib.sha256(qraw[:32]).hexdigest()==row['fixed_score_sha256']
                and [v.hex() for v in q[:4]]==row['fixed_score_hex']
                and hashlib.sha256(hraw+qraw[:32]+bytes([bits])).hexdigest()==row['key_sha256'],
                'original exact supported hidden/fixed-score/key bytes')
            phi=tuple(work.value(F.from_float(v)) for v in h)+(F(1),)
            fixed=tuple(work.value(F.from_float(v)) for v in q[:4])
            source={k:row[k] for k in ('ordinal','case_id','state','split')}
            records.append(dict(source=source,feature49=phi,fixed_scores=fixed,mask=mask,teacher=target,
                saved_interval=row['interval'],hidden_sha256=row['hidden_sha256'],q6_sha256=hashlib.sha256(qraw).hexdigest()))
            hidden_parts.append(hraw);score_parts.append(qraw);totals['support_rows']+=1
        totals['worlds']+=1;totals['source_states']+=n
        del report,hidden,scores
    need(totals==dict(worlds=177,source_states=76984,support_rows=1236),'complete fixed read/row work axis')
    return records,b''.join(hidden_parts),b''.join(score_parts)

"""Bind the one completed synthetic event, without executing its targets."""
from bounded_io import need,unique
from predecessor_checks import durable_receipt,unwrap


def identity(ref):return {k:ref[k] for k in ('bytes','sha256')}


def verify(protocol,read):
    contract=protocol['synthetic_qualification']
    need(type(contract) is dict and set(contract)=={'protocol','result','seal','profiles','terminal','job_id'},
        'complete one-event qualification identity')
    raw={name:read(ref['path'],ref) for name,ref in contract.items() if name!='job_id'}
    values={k:unique(v) for k,v in raw.items()}
    terminal=values['terminal']
    need(type(terminal) is list and len(terminal)==2,'original synthetic status and complete logs')
    receipt=durable_receipt(*terminal,contract['job_id'])
    logs=unwrap(terminal[1])
    need(bytes.fromhex(logs['stderr']['bytes_hex'])==b'','original synthetic stderr empty')
    response=unique(bytes.fromhex(logs['stdout']['bytes_hex']))
    need(response['phase']=='synthetic' and response['complete'] is True and
        all(response[name]==contract[name] for name in ('result','seal')),
        'original durable stdout directly binds the same complete result and seal')
    old=values['protocol'];result=values['result'];seal=values['seal']
    need(old['status']=='FROZEN_REVIEWED_ONCE' and old['execution_authorized'] is True
        and old['event_key']=='wsp0b80-b49-shared-head-exact-active-synthetic-once-v1'
        and old['source_files']==protocol['source_files'] and old['resources']==protocol['resources'],
        'synthetic executed the identical complete source closure')
    need(result['complete'] is True and result['phase']=='synthetic' and result['analysis']['passed'] is True
        and result['protocol_sha256']==contract['protocol']['sha256']
        and result['numerical_profiles_complete']==2 and result['ledger']['target_returned'] is True,
        'whole successful fixed synthetic qualification')
    need(seal['complete'] is True and seal['phase']=='synthetic'
        and seal['protocol_sha256']==contract['protocol']['sha256']
        and identity(seal['result'])==identity(contract['result']), 'complete synthetic seal/result join')
    p=values['profiles'];expected=unique(read(protocol['original_numeric_profile']['path'],protocol['original_numeric_profile']))
    need(type(p) is list and len(p)==2 and p[0]==p[1]==expected,'complete before/after original numeric profile')
    need(any(identity(row)==identity(contract['profiles']) and row['name']=='NUMERIC_PROFILES.json'
        for row in seal['files']),'profiles in original phase seal')
    return dict(complete=True,original_H=receipt,source_bytes_identical=True,
        result=contract['result'],protocol=contract['protocol'],profiles=contract['profiles'],
        no_qualification_reexecution=True)

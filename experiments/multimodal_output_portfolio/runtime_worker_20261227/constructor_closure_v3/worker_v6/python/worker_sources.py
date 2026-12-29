"""Admit the explicit host-owned profile and recheck unchanged original code."""
import hashlib
from pathlib import Path
import sys
from artifact_wire import checked,descriptor,parse_json,path_below,put,canonical,IDENTITIES

def admit_profile(profile,request,mode,script_root,output):
    if (type(profile) is not dict or profile.get('schema')!='ndu.registered-worker-profile.v1'
        or profile.get('execution_authorized') is not True or profile.get('operation')!=mode):
        raise ValueError('Separate pinned host registration required')
    if profile.get('authority')!='DENY_ALL' or profile.get('target_access')!='forbidden':
        raise ValueError('No authority or target capability in this worker')
    if profile.get('input_semantics')!='research-TIAV-frozen-encoder-F64LE':
        raise ValueError('MP1 TAIV and main Q24 dispatch are unsupported; no positional or word cast')
    expected=profile['expected']
    for k in IDENTITIES:
        if expected[k]!=request[k]:raise ValueError('Frozen provenance differs: '+k)
    for k in ('embedding','missing','kernel_weight','kernel_bias','qualification_initial_fee'):
        if profile['input_bindings'][k]!=request[k]:raise ValueError('Actual producer word binding differs: '+k)
    if profile['input_bindings']['visible_packets']!=request['visible_packets']:
        raise ValueError('Ordered original TIAV payloads differ from registered encoder input')
    if profile['input_bindings']['retained_leaf_diagnostic']!=request['retained_leaf_diagnostic']:
        raise ValueError('Retained scalar original differs')
    if profile['initial_mode']!=request['initial_mode']:raise ValueError('Initial-field mode differs')
    worker={}
    for name,ref in profile['worker_files'].items():
        worker[name]=descriptor(checked(path_below(script_root,name),ref,1<<20))
    if not {'artifact_wire.py','worker_sources.py','worker_driver.py','worker_ndu.py','worker_readback.py'}<=set(worker):
        raise ValueError('Complete worker Python closure required')
    result={'worker':worker,'scientific':None,'mode':mode}
    if mode=='retained-ndu-vjp':
        if profile.get('scientific_entry_admitted') is not True:
            raise ValueError('Scientific entry is not authorized by this trusted registration')
        science=Path(profile['scientific_source_root'])
        raw=checked(science/'SOURCE_MANIFEST.json',profile['scientific_source_manifest'],1<<20)
        if descriptor(raw)['sha256']!=request['source_manifest']:raise ValueError('Actual numerical source manifest')
        mf=parse_json(raw);rows={}
        for name,ref in mf['files'].items():rows[name]=descriptor(checked(path_below(science,name),ref,1<<20))
        if len(rows)>256 or len(rows)<30:raise ValueError('Bounded complete original scientific source closure')
        envraw=checked(path_below(science,'prior427/bindings/ENVIRONMENT_LOCK.json'),profile['environment_lock'],1<<20)
        if descriptor(envraw)['sha256']!=request['environment_manifest']:raise ValueError('Original environment lock identity')
        # These are fixed host-admitted evidence bytes, never a caller-created
        # pass flag. No prior tree/model/qualification is recomputed here.
        evidence={}
        for name,row in profile['accepted_evidence'].items():
            evidence[name]=descriptor(checked(Path(row['path']),row['artifact'],16<<20))
        if not {'numerical_qualification','group_storage_qualification','native_build'}<=set(evidence):
            raise ValueError('Three distinct accepted prior evidence bindings')
        result['scientific']={'files':rows,'manifest':descriptor(raw),'environment_lock':descriptor(envraw),'accepted_evidence':evidence}
    put(output/'SOURCE_BEFORE.json',canonical(result))
    return result

def scientific_paths(profile):
    root=Path(profile['scientific_source_root'])
    # Qualified group reader precedes the old legacy copies. The candidate
    # imports fixed module names; only these pinned directories may resolve them.
    sys.path[:0]=[str(root/p) for p in ('research','group','candidate','prior427/research',
        'prior427/vendor_c0/research','prior427/vendor_c0/legacy')]
    return root

def source_after(profile,script_root,before):
    after={'worker':{},'scientific':None,'mode':before['mode']}
    for name,ref in profile['worker_files'].items():after['worker'][name]=descriptor(checked(path_below(script_root,name),ref,1<<20))
    if before['scientific'] is not None:
        root=Path(profile['scientific_source_root']);rows={}
        for name,ref in before['scientific']['files'].items():rows[name]=descriptor(checked(path_below(root,name),ref,1<<20))
        after['scientific']=dict(before['scientific'],files=rows)
        checked(root/'SOURCE_MANIFEST.json',profile['scientific_source_manifest'],1<<20)
        for name,module in tuple(sys.modules.items()):
            file=getattr(module,'__file__',None)
            if file is None:continue
            p=Path(file).resolve()
            if p.is_relative_to(root):
                rel=p.relative_to(root).as_posix()
                if rel not in rows or descriptor(p.read_bytes())!=rows[rel]:raise ValueError('Loaded scientific module origin differs: '+name)
        if 'torch' in sys.modules or 'transformers' in sys.modules:raise ValueError('No foundation execution in this worker')
    if after!=before:raise ValueError('Frozen source changed')
    return {'unchanged':True,'before':before,'after':after}

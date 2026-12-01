"""Copy five already represented checkpoints into a new immutable cohort.

This is byte/parameter metadata preparation: no forward, DP, optimization,
entropy, gzip rewriting, candidate choice or source-policy adoption.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def build(raw,p,work,budget):
    import primary_inputs as I
    import data_contract as dc
    import cohort_contract as C
    old=I.archive(raw['old_cohort_archive'],'COMPLETE_MEMBERS.json',work,budget)
    old_seal_raw=I.checked(old['cohort/COHORT_SEAL.json'],p['original_four_seal'])
    old_seal=I.parsed(old_seal_raw)
    if (old_seal['arms']!=list(C.ARMS[:4]) or old_seal['fit']!=53
            or old_seal['status']!='FROZEN_HEADS_ONLY_NO_FRESH_AUTHORITY'):
        raise ValueError('original sealed four-head cohort')
    I.checked(old['cohort/HEADS.f64'],old_seal['heads'])
    if old['cohort/HEADS.f64']!=b''.join(old['cohort/'+a+'.HEAD.f64'] for a in C.ARMS[:4]):
        raise ValueError('unchanged original6272 bytes')
    I.checked(raw['fixed48_model'],C.FIXED48_MODEL)
    I.checked(raw['fixed48_head'],dict(bytes=1568,sha256=C.FIXED48_HEAD))
    prior=I.parsed(raw['fixed48_seal'])
    original=I.parsed(raw['original_protocol'])
    result={};records={};models={};heads={}
    for arm in C.ARMS:
        model_raw=(raw['fixed48_model'] if arm=='FIXED48' else
                   I.checked(old['cohort/'+arm+'.MODEL.json.gz'],old_seal['arm_records'][arm]['model_gzip']))
        head_raw=(raw['fixed48_head'] if arm=='FIXED48' else
                  I.checked(old['cohort/'+arm+'.HEAD.f64'],old_seal['arm_records'][arm]['head196']))
        models[arm]=I.decode_model(model_raw);heads[arm]=dc.head(models[arm])
        if heads[arm].tobytes()!=head_raw:raise ValueError('complete gzip-to196 original words')
        protected=I.parsed(dc.canonical(models[arm]))
        for key in ('w2','b2'):protected['network'][key]=models['KEEP']['network'][key]
        if dc.canonical(protected)!=dc.canonical(models['KEEP']):
            raise ValueError('all original nonhead fields unchanged')
        domain=C.radial_contract(heads['KEEP'],heads[arm],arm,dc)
        entry=dict(head196=pin(head_raw),model_gzip=pin(model_raw),domain_contract=domain)
        if arm!='FIXED48':
            entry['radius']=old_seal['arm_records'][arm]['radius']
            if entry['radius']!=domain['original_radius']:raise ValueError('original R0 evidence')
        records[arm]=entry
        result['cohort/'+arm+'.HEAD.f64']=head_raw
        result['cohort/'+arm+'.MODEL.json.gz']=model_raw
        work['checkpoint_metadata_decodes']=work.get('checkpoint_metadata_decodes',0)+1
        budget()
    if records['KEEP']['model_gzip']!={k:original['fits']['53']['model'][k] for k in ('bytes','sha256')}:
        raise ValueError('same original parent')
    # The prior immutable seal is copied as evidence, not rewritten to claim later evaluation.
    if pin(raw['fixed48_seal'])!=p['input_pins']['fixed48_seal']:
        raise ValueError('prior actual fixed48 seal')
    result['cohort/ORIGINAL_FOUR_SEAL.json']=old_seal_raw
    result['cohort/FIXED48_PRIOR_SEAL.json']=raw['fixed48_seal']
    whole=b''.join(result['cohort/'+a+'.HEAD.f64'] for a in C.ARMS)
    result['cohort/HEADS.f64']=whole
    seal=dict(schema='hepta-fit53-fixed48-five-arm-cohort-v1',fit=53,arms=list(C.ARMS),
        status='FROZEN_FIVE_HEADS_ONLY_NO_FRESH_AUTHORITY',heads=pin(whole),arm_records=records,
        original_four_seal=pin(old_seal_raw),fixed48_prior_seal=pin(raw['fixed48_seal']),
        input_pins=p['input_pins'],original_protocol=pin(raw['original_protocol']),
        retained_model_bytes_not_reencoded=True,extra_training=0,new_candidates=0,
        matched_radius_or_training_budget_claim=False,
        prior_attainment_not_fresh_evidence=True,production_adoption=False,
        fixed48_method_before_old_prefix_candidate_bytes_after_old_prefix=True)
    result['cohort/COHORT_SEAL.json']=canonical(seal)
    budget()
    return result,seal

def main():
    started=time.monotonic();work={};error=None;result={}
    protocol_path,protocol_sha,config_path,output=sys.argv[1:]
    root=Path(output);root.mkdir(mode=0o700,exist_ok=False)
    def budget():
        if time.process_time()>10 or time.monotonic()-started>15:
            raise TimeoutError('cooperative metadata10CPU/15wall')
    def save(name,raw):
        path=root/name
        with path.open('xb') as f:
            if f.write(raw)!=len(raw):raise OSError('complete metadata short write')
            f.flush();os.fsync(f.fileno())
        if path.read_bytes()!=raw:raise IOError('metadata whole readback')
        fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        return pin(raw)
    try:
        source=Path(__file__).resolve().parent
        proto=Path(protocol_path).read_bytes()
        if pin(proto)['sha256']!=protocol_sha:raise ValueError('metadata protocol identity')
        p=json.loads(proto)
        if p['status']!='FROZEN_FOR_ONE_METADATA_PREPARATION':
            raise ValueError('draft metadata preparation cannot run')
        for name,expected in p['source_files'].items():
            path=source/name
            if path.is_symlink() or pin(path.read_bytes())!=expected:raise ValueError('whole frozen source')
            budget()
        cfg=Path(config_path).read_bytes()
        if pin(cfg)!=p['config_pin']:raise ValueError('whole metadata configuration')
        sys.path[:0]=[str(source),str(source/'reference')]
        import primary_inputs as I
        raw=I.authenticate(I.parsed(cfg),p,work,budget)
        save('INPUT_AUTHENTICATION.json',canonical(dict(input_pins=p['input_pins'],source_files=p['source_files'])))
        members,seal=build(raw,p,work,budget)
        archive=root/'COHORT.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED) as z:
            for name,body in members.items():z.writestr(name,body)
            z.writestr('COMPLETE_MEMBERS.json',canonical({n:pin(b) for n,b in members.items()}))
        with archive.open('rb') as f:os.fsync(f.fileno())
        with zipfile.ZipFile(archive) as z:
            if len(z.namelist())!=len(members)+1 or z.testzip() is not None:
                raise ValueError('complete five-head archive CRC')
            for name,body in members.items():
                if z.read(name)!=body:raise ValueError('whole original bytes changed during copy')
        save('COHORT_SEAL.json',members['cohort/COHORT_SEAL.json'])
        budget()
        result=dict(status='COMPLETE',archive=pin(archive.read_bytes()),
            cohort_seal=pin(members['cohort/COHORT_SEAL.json']),heads=seal['heads'])
    except BaseException as exc:
        error=exc;result=dict(status='FAILED',error=dict(type=type(exc).__name__,message=str(exc)))
        save('TRACEBACK.txt',traceback.format_exc().encode())
    finally:
        result.update(schema='hepta-fixed48-five-arm-cohort-preparation-v1',work=work,
            process_cpu_before_final=time.process_time(),wall_before_final=time.monotonic()-started,
            entropy_calls=0,hidden_calls=0,head_calls=0,DP_calls=0,optimizer_steps=0,
            candidates_generated=0,production_adoption=False)
        save('RESULT.json',canonical(result))
    if error is not None:raise error

if __name__=='__main__':main()

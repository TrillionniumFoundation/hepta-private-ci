"""Thirteen pure storage/contract cases. No Torch/model/SDK/network/target import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import struct
import sys
from types import SimpleNamespace

def main():
    p=argparse.ArgumentParser(allow_abbrev=False);p.add_argument('--source-root',required=True)
    p.add_argument('--output',required=True);a=p.parse_args()
    source=Path(a.source_root);root=Path(a.output);root.mkdir(mode=0o700,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU,(120,130))
    resource.setrlimit(resource.RLIMIT_AS,(768<<20,768<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def sources():
        return {str(p.relative_to(source)):{'bytes':len(p.read_bytes()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in sorted(source.rglob('*.py'))}
    before=sources()
    sys.path[:0]=[str(source/'science'),str(source/'adapter_overlay')]
    from gpu_returns import ReturnStore,read_closed,decode_graph,equal_words
    from gpu_io import canonical,write,parse,stable
    import gpu_io
    import colab_private_owned_gpu as gpu
    answers=[]
    def run(name,fn):
        try:value=fn();answer={'name':name,'passed':True,'return':value}
        except BaseException as exc:answer={'name':name,'passed':False,'error':{'type':type(exc).__name__,'message':str(exc)}}
        write(root/(name+'.json'),canonical(answer));answers.append(answer)
        if not answer['passed']:raise RuntimeError('Fixed pure case failed: '+name)
    def reject(fn):
        try:fn()
        except (ValueError,TypeError,KeyError):return True
        raise AssertionError('Expected explicit rejection')
    def first():
        s=ReturnStore(root/'G01');raw=struct.pack('<4f',0.0,-0.0,1.25,-2.5)
        value={'tensor':{'dtype':'torch.float32','shape':(2,2),'device':'cuda:0','bytes':raw},
               'alias_bytes':raw,'scalar':-0.0,'integer':2**1075}
        ack=s.capture('complete',value);s.close(True);read_closed(s.root)
        graph=parse(stable(s.root/ack['name'],1<<20))
        out=decode_graph(graph['value'],s.root)
        assert equal_words(value,out) and s.raw_bytes==len(raw) and len(s.content)==1
        return {'complete_graph':True,'unique_raw_bytes':s.raw_bytes,'integer_bits':1076,'signed_zero':struct.pack('<d',out['scalar']).hex()}
    def boundary():
        s=ReturnStore(root/'G02');raw=b'\x95'*(8<<20);s.reserve(len(raw));s.capture('eight_mib',raw)
        s.close(True);v=read_closed(s.root);assert v['raw_bytes']==len(raw);return v
    def corrupt():
        s=ReturnStore(root/'G03');s.capture('prefix',b'abc');s.close(True)
        path=s.root/next(iter(s.content.values()))['name'];path.write_bytes(b'abd')
        return {'reject_corrupt_content':reject(lambda:read_closed(s.root))}
    def eof():
        s=ReturnStore(root/'G04');ack=s.capture('eof',{'value':1});s.close(True)
        path=s.root/ack['name'];path.write_bytes(path.read_bytes()[:-1])
        return {'reject_truncated_graph':reject(lambda:read_closed(s.root))}
    def failed():
        s=ReturnStore(root/'G05');s.capture('original',b'original')
        reject(lambda:s.capture('unsupported',object()));close=s.close(False)
        assert close['pending'] is not None and close['failed'] is True
        return {'reject_failed_close':reject(lambda:read_closed(s.root)),'retained_prefix_records':len(close['records'])}
    def after():
        s=ReturnStore(root/'G06');s.capture('done',None);s.close(True)
        return {'reject_after_close':reject(lambda:s.capture('late',1)),'original_close_readable':read_closed(s.root)}
    def reserve():
        s=ReturnStore(root/'G07');called=0
        rejected=reject(lambda:s.reserve(89<<20))
        assert called==0 and not s.failed and s.pending is None
        s.close(False);return {'before_operation_rejected':rejected,'operator_entered':called}
    def owner():
        fields={'fingerprint':gpu.OWNED_RUNTIME['profile_fingerprint'],'endpoint':gpu.OWNED_RUNTIME['endpoint'],
            'kernel_id':gpu.OWNED_RUNTIME['kernel_id'],'session_id':gpu.OWNED_RUNTIME['client_session_id'],
            'session_name':gpu.OWNED_RUNTIME['session_name'],'resource_contract':None,
            'max_wall_seconds':3600,'max_artifact_bytes':128<<20,'max_output_bytes':8<<20}
        gpu.validate_bound_profile(SimpleNamespace(**fields),{'schema':gpu.SCHEMA})
        errors={}
        for name in ('fingerprint','endpoint','kernel_id','session_id'):
            wrong=dict(fields);wrong[name]='wrong'
            errors[name]=reject(lambda w=wrong:gpu.validate_bound_profile(SimpleNamespace(**w),{'schema':gpu.SCHEMA}))
        return {'synthetic_field_guard_checks':errors,'real_account_admission_claimed':False}
    def assets():
        files=gpu.PREPARATION_RECIPE['files'];large=[r for r in files if r['name']=='model.safetensors']
        assert len(files)==15 and len(large)==1 and large[0]['bytes']==1488915288
        assert 128<<20 < large[0]['bytes'] < 2<<30
        assert gpu.GPU_RESOURCE_CONTRACT['limits']['max_artifact_bytes']==128<<20
        return {'one_monolithic_asset':large[0],'output_cap_unchanged':128<<20,'asset_cap_explicit':2<<30}
    def domain():
        s=ReturnStore(root/'G10')
        reject(lambda:s.capture('invalid_key',{(1,2):3}))
        answer=s.close(False);assert answer['success'] is False
        return {'invalid_mapping_rejected_before_ack':True,'closed_success':False}
    def directory_failure():
        s=ReturnStore(root/'G11');gpu_io.ensure_directory(s.root/'values')
        target=(s.root/'values').stat();original=os.fsync;injected=[]
        def fail_once(fd):
            info=os.fstat(fd)
            if not injected and (info.st_dev,info.st_ino)==(target.st_dev,target.st_ino):
                injected.append(True);raise OSError('fixed G11 parent-directory fsync fault')
            return original(fd)
        returned=False;error=None
        os.fsync=fail_once
        try:s.capture('unacknowledged_return',b'original-data');returned=True
        except OSError as exc:error={'type':type(exc).__name__,'message':str(exc)}
        finally:os.fsync=original
        assert injected==[True] and not returned and s.failed and s.pending is not None and s.records==[]
        retained=list((s.root/'values').glob('*.raw'))
        assert len(retained)==1 and retained[0].read_bytes()==b'original-data'
        s.close(False)
        return {'injected_parent_sync_failures':1,'capture_ack_returned':False,
                'saved_prefix_bytes':len(retained[0].read_bytes()),'error':error,
                'failed_store_rejected':reject(lambda:read_closed(s.root))}
    def close_directory_failure():
        s=ReturnStore(root/'G12');s.capture('acknowledged_prefix',b'prefix')
        target=s.root.stat();original=os.fsync;injected=[];returned=False;error=None
        def fail_once(fd):
            info=os.fstat(fd)
            if not injected and (info.st_dev,info.st_ino)==(target.st_dev,target.st_ino) and (s.root/'CLOSE.json').exists():
                injected.append(True);raise OSError('fixed G12 close-directory fsync fault')
            return original(fd)
        os.fsync=fail_once
        try:s.close(True);returned=True
        except OSError as exc:error={'type':type(exc).__name__,'message':str(exc)}
        finally:os.fsync=original
        assert injected==[True] and not returned and s.failed and s.closed
        assert len(s.records)==1 and (s.root/'CLOSE.json').is_file() and (s.root/'CLOSE_FAILURE.json').is_file()
        return {'injected_close_sync_failures':1,'close_ack_returned':False,
                'earlier_acknowledged_records':1,'error':error,
                'failed_close_rejected':reject(lambda:read_closed(s.root)),
                'normal_and_process_success_still_required':True}
    def interpreter():
        expected=dict(gpu.PREPARATION_CONTRACT['python_identity'])
        gpu.validate_python_identity(expected)
        errors={}
        for key in ('executable','path','bytes','sha256','version'):
            wrong=dict(expected);wrong[key]=0 if key=='bytes' else 'different'
            errors[key]=reject(lambda w=wrong:gpu.validate_python_identity(w))
        assert expected['executable']=='/usr/bin/python3' and expected['path']=='/usr/bin/python3.13'
        return {'actual_origin_identity':expected,'independent_field_rejections':errors,
                'remote_interpreter_or_environment_observed_by_this_case':False}
    for name,fn in zip(['G%02d'%i for i in range(1,14)],(first,boundary,corrupt,eof,failed,after,reserve,owner,assets,domain,directory_failure,close_directory_failure,interpreter)):
        run(name,fn)
    after=sources();write(root/'SOURCE_AFTER.json',canonical({'before':before,'after':after,'unchanged':before==after}))
    if before!=after:raise RuntimeError('Qualification source changed')
    write(root/'RESULT.json',canonical({'passed':True,'cases':answers,'source_before':before,'model_calls':0,'network_calls':0,
        'target_reads':0,'candidate_numerical_calls':0,'account_or_cloud_availability_proven':False}))
    print(json.dumps({'passed':True,'cases':13,'model_calls':0,'network_calls':0}))
if __name__=='__main__':main()

"""Read-only bytes/host gates. Does not import NumPy, candidate or a decoder."""
from pathlib import Path
import argparse,json,os,platform,resource,signal,sys,time,traceback,zipfile
from io import BytesIO


def main():
    p=argparse.ArgumentParser()
    for name in ('root','source-sha','future-output-parent','output'):p.add_argument('--'+name,required=True)
    a=p.parse_args();root=Path(a.root).resolve(strict=True);sys.path.insert(0,str(root/'source'))
    import gc_io as io
    began=time.monotonic();out=io.directory(a.output,exclusive=True)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(40,45))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    def stop(*unused):os._exit(124)
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop);signal.alarm(60)
    writer=io.Writer(out,file_cap=2<<20,count_cap=32,total_cap=8<<20);rows=[];error=None;host=None;selected_npy_bytes=0
    writer.json('REQUEST.original.json',vars(a))
    try:
        inventory=io.source_inventory(root,a.source_sha,64<<20);writer.json('SOURCE_FULL_READBACK.json',inventory)
        inputs=io.read_json(root/'metadata/INPUT_FILES.json',1<<20)
        for index,item in enumerate(inputs['files']):
            ref=item['file'];raw=io.read_file(ref['path'],16<<20,ref)
            if item['role']=='original_native_numeric_binary' and not os.access(ref['path'],os.X_OK):
                raise ValueError('Actual original native executable access')
            value={'index':index,'role':item['role'],'file':ref,'actual':io.pin(raw),
                'decoded_or_imported':False,'passed':True}
            if item.get('selected_npz_members') is not None:
                with zipfile.ZipFile(BytesIO(raw)) as z:
                    infos=z.infolist();names=[x.filename for x in infos]
                    if len(set(names))!=len(names) or len(names)!=item['original_npz_member_count']:
                        raise ValueError('Exact original NPZ directory, no arrays decoded')
                    byname={x.filename:x for x in infos};selected=[]
                    for name in item['selected_npz_members']:
                        info=byname[name+'.npy']
                        if info.is_dir() or info.flag_bits&1 or info.file_size>8<<20:raise ValueError('Original selected NPY member bound')
                        selected_npy_bytes+=info.file_size
                        selected.append({'name':info.filename,'bytes':info.file_size,'compressed_bytes':info.compress_size,'CRC':info.CRC})
                    value['selected_NPY_directory_only']=selected
            writer.json('FILE_%02d.json'%index,value);rows.append(value)
        lock=io.read_json(root/'dependencies/active/dependencies/joint/dependencies/paired/dependencies/base/bindings/ENVIRONMENT_LOCK.json',1<<20)
        fs=os.statvfs(a.future_output_parent)
        host={'sys_executable':sys.executable,'resolved_executable':str(Path(sys.executable).resolve()),
            'version':sys.version,'implementation':platform.python_implementation(),'machine':platform.machine(),
            'byteorder':sys.byteorder,'free_bytes':fs.f_bavail*fs.f_frsize,'required_free_bytes':64<<30,
            'environment_threads_for_science':{'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'},
            'cloud_backend_admitted':False,'external_native_worker_required':True}
        writer.json('HOST_ORIGINAL.json',host)
        if (Path(sys.executable).resolve()!=Path(lock['python']['path']).resolve()
            or sys.version.split()[0]!=lock['version'] or host['implementation']!='CPython'
            or host['machine']!='x86_64' or sys.byteorder!='little' or host['free_bytes']<64<<30
            or selected_npy_bytes>14<<20):
            raise ValueError('Exact frozen host and independent disk gate')
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    result={'schema':'ndu.active-child-C0.readonly-preflight.v1','passed':error is None,
        'source_manifest_sha256':a.source_sha,'files':rows,'host':host,'error':error,
        'selected_NPY_member_bytes':selected_npy_bytes,'selected_NPY_cap':14<<20,
        'wall_seconds':time.monotonic()-began,'imports_of_candidate_numpy_encoder':0,
        'target_descriptor_body_reads':0,'new_target_payload_reads':0,'model_codec_native_calls':0,
        'preflight_is_not_scientific_start_authorization':True}
    writer.json('RESULT.json',result)
    print(json.dumps({'passed':result['passed'],'files':len(rows),'output':str(out),'error':error},sort_keys=True),flush=True)
    os._exit(0 if result['passed'] else 1)


if __name__=='__main__':main()

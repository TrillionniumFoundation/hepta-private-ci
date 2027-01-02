"""One create-only data/source stage; this program never launches inference."""
from pathlib import Path
import hashlib
import json
import os
import stat
import sys

MIB = 1024 * 1024


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def info(value):
    return {name:getattr(value,'st_'+name) for name in
            ('dev','ino','mode','uid','gid','nlink','size','mtime_ns','ctime_ns')}


def error_record(error):
    text=str(error);raw=text.encode('utf-8','surrogatepass')
    return dict(type=type(error).__name__,message=text[:2048],message_complete=len(text)<=2048,
                full_message_characters=len(text),full_message_utf8=pin(raw))


def require(value,message):
    if not value:raise ValueError(message)


def read(path,expected,row,maximum=4*MIB,private=True):
    row.update(path=str(path),status='STARTED',bytes_read=0,secondary_errors=[])
    descriptor=None;primary=None;parts=[];digest=hashlib.sha256()
    try:
        p=Path(path)
        require(p.is_absolute() and not any(x.is_symlink() for x in (p,*p.parents)),
                'absolute nonsymlink stage source')
        first=p.lstat();row['before']=info(first)
        require(stat.S_ISREG(first.st_mode) and first.st_size<=maximum and
                (not private or (first.st_uid==os.getuid() and first.st_nlink==1 and
                                 not stat.S_IMODE(first.st_mode)&0o077)), 'owned bounded stage source')
        descriptor=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
        require(info(os.fstat(descriptor))==row['before'],'same source at open')
        while True:
            part=os.read(descriptor,min(65536,maximum+1-row['bytes_read']))
            if not part:break
            parts.append(part);digest.update(part);row['bytes_read']+=len(part)
            require(row['bytes_read']<=maximum,'stage read capacity')
        raw=b''.join(parts)
        row.update(observed=pin(raw),after=info(os.fstat(descriptor)),path_after=info(p.lstat()))
        require(pin(raw)==expected and len(raw)==first.st_size and
                row['before']==row['after']==row['path_after'],'complete exact stage source')
        row['status']='COMPLETE';return raw
    except BaseException as error:
        primary=error;row.update(status='FAILED',first_error=error_record(error),
            prefix_sha256=digest.hexdigest(),prefix_bytes=row['bytes_read'],
            original_prefix_bytes_embedded=False)
        raise
    finally:
        if descriptor is not None:
            try:os.close(descriptor)
            except BaseException as error:
                row['secondary_errors'].append(error_record(error))
                if primary is None:raise


def write(path,raw,row):
    row.update(path=str(path),status='STARTED',bytes_written=0,expected=pin(raw),secondary_errors=[])
    descriptor=parent=None;primary=None;digest=hashlib.sha256()
    try:
        require(len(raw)<=4*MIB,'stage single-file bound')
        descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        while row['bytes_written']<len(raw):
            start=row['bytes_written'];n=os.write(descriptor,raw[start:start+65536])
            if n<=0:raise OSError('nonprogressing stage write')
            digest.update(raw[start:start+n]);row['bytes_written']+=n
            row['prefix_sha256']=digest.hexdigest()
        os.fsync(descriptor)
        parent=os.open(Path(path).parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        os.fsync(parent)
        row['readback']={};actual=read(path,pin(raw),row['readback'])
        require(actual==raw,'complete private copied bytes')
        row['status']='COMPLETE'
    except BaseException as error:
        primary=error;row.update(status='FAILED',first_error=error_record(error));raise
    finally:
        for fd in (parent,descriptor):
            if fd is not None:
                try:os.close(fd)
                except BaseException as error:
                    row['secondary_errors'].append(error_record(error))
                    if primary is None:primary=error
        if primary is not None:raise primary


def document(raw):
    def pairs(items):
        result={}
        for name,value in items:
            require(name not in result,'duplicate stage JSON');result[name]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda _:require(False,'nonfinite stage JSON'))


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()


def main(argv):
    require(len(argv)==4,'stage config path, byte count and SHA256')
    require(sys.flags.isolated and sys.dont_write_bytecode,'isolated no-bytecode source stage')
    os.umask(0o077)
    report=dict(schema='hepta.machine-mix.stage.v1',status='STARTED',first_error=None,
                secondary_errors=[],config_before={},sources={},copies={},after={},current=None,
                model_calls=0,torch_imports=0,provider_calls=0,worker_launches=0)
    root=None;primary=None;plan=[];created=False
    try:
        config_item=dict(path=argv[1],pin=dict(bytes=int(argv[2]),sha256=argv[3]))
        plan.append(('stage_config',config_item,MIB,True))
        raw=read(argv[1],config_item['pin'],report['config_before'],MIB)
        config=document(raw)
        require(set(config)=={'schema','target_root','files','inputs','interpreter','runtime',
                             'limits','rog_request_id'} and
                config['schema']=='hepta.machine-mix.stage-config.v1','fixed stage schema')
        require(Path(__file__).resolve()==Path(config['files']['PREPARE_MIX.py']['path']) and
                Path(sys.executable).resolve()==Path(config['interpreter']['path']) and
                list(sys.version_info[:3])==config['interpreter']['version'],
                'exact stage program and original actual Python')
        require(set(config['files'])==set(config['inputs'])|{'SOURCE.py','PRIVATE_INPUT_MANIFEST.json',
                'interpreter','torch_initializer','numpy_initializer','pyvenv_cfg',
                'provenance_receipt','PREPARE_MIX.py'},'fixed fourteen source inventory')
        root=Path(config['target_root'])
        require(root.is_absolute() and not root.exists() and
                not any(p.is_symlink() for p in root.parents),'new exact staging root')
        v=os.statvfs(root.parent)
        report['available_bytes']=v.f_bavail*v.f_frsize
        require(report['available_bytes']>=256*MIB,'fixed staging 256 MiB floor')
        prepared={}
        for name,item in config['files'].items():
            row={};report['sources'][name]=row;report['current']=name
            maximum=32*MIB if name=='interpreter' else 4*MIB
            private=name not in ('interpreter','torch_initializer','numpy_initializer','pyvenv_cfg')
            plan.append((name,item,maximum,private))
            prepared[name]=read(item['path'],item['pin'],row,maximum,private)
        require(len(config['inputs'])==6 and sum(p['bytes'] for p in config['inputs'].values())==8156017,
                'exact six runtime inputs')
        source=prepared['SOURCE.py'];manifest=document(prepared['PRIVATE_INPUT_MANIFEST.json'])
        require(manifest['total_bytes']==8156017 and
                {x['name']:{k:x[k] for k in ('bytes','sha256')} for x in manifest['files']}==config['inputs'],
                'normal complete input manifest')
        root.mkdir(mode=0o700,exist_ok=False);created=True
        (root/'inputs').mkdir(mode=0o700)
        for name in config['inputs']:
            row={};report['copies']['inputs/'+name]=row;report['current']='inputs/'+name
            require(pin(prepared[name])==config['inputs'][name],'same fixed private runtime input')
            write(root/'inputs'/name,prepared[name],row)
        for name in ('SOURCE.py','PRIVATE_INPUT_MANIFEST.json'):
            row={};report['copies'][name]=row;report['current']=name
            write(root/name,prepared[name],row)
        work=root/'rog_work_v1';work.mkdir(mode=0o700)
        interpreter=config['interpreter']
        require(pin(prepared['interpreter'])==interpreter['pin'],'fixed restored actual Python')
        binding=dict(schema='hepta.machine-mix.rog-binding.v1',run_identity=config['rog_request_id'],
            source=pin(source),input_root=str(root/'inputs'),output_root=str(work),inputs=config['inputs'],
            interpreter=interpreter,limits=config['limits'],runtime=config['runtime'])
        binding_raw=canonical(binding);report['native_binding_write']={}
        write(root/'ROG_BINDING.json',binding_raw,report['native_binding_write'])
        report.update(native_binding=pin(binding_raw),normal_source=pin(source),
            target_root=str(root),native_working_directory=str(work),status='STAGED_NOT_EXECUTED',current=None)
    except BaseException as error:
        primary=error;report.update(status='FAILED',first_error=error_record(error))
    finally:
        for name,item,maximum,private in plan:
            row={};report['after'][name]=row
            try:read(item['path'],item['pin'],row,maximum,private)
            except BaseException as error:
                if primary is None:primary=error;report.update(status='FAILED',first_error=error_record(error))
                else:report['secondary_errors'].append(dict(scope='after:'+name,**error_record(error)))
        if created:
            try:write(root/'PREPARE_RESULT.json',canonical(report),{})
            except BaseException as error:
                if primary is None:primary=error;report.update(status='FAILED',first_error=error_record(error))
                else:report['secondary_errors'].append(dict(scope='retention',**error_record(error)))
        print(json.dumps(report,sort_keys=True,separators=(',',':'),ensure_ascii=True),flush=True)
    return 1 if primary is not None else 0


if __name__=='__main__':
    raise SystemExit(main(sys.argv))

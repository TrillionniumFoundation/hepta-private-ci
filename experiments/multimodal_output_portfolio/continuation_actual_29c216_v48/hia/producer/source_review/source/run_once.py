"""Root-only once entry. Full raw output precedes assertions and publication."""
import argparse
from hashlib import sha256
import json
import os
import platform
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from budget import Budget
from retention import Store,need,wire,MAX_BYTES
import replay_contract as C


def pin(path):
    data=Path(path).read_bytes()
    return {'bytes':len(data),'sha256':sha256(data).hexdigest()}


def sources(root):
    manifest=json.loads((root/'SOURCE_MANIFEST.json').read_bytes())
    result={}
    for row in manifest['files']:
        name=row['path'];p=root/name
        need(not p.is_symlink() and p.is_file() and '..' not in Path(name).parts,'Regular declared source')
        got=pin(p);need(got=={'bytes':row['bytes'],'sha256':row['sha256']},'Exact frozen source '+name)
        result[name]=got
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--binding',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    budget=Budget();root=Path(__file__).resolve().parents[1]
    need(sys.platform=='linux' and platform.machine()=='x86_64','Actual direct x86-64 Linux target')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(840,870))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_BYTES,MAX_BYTES))
    cpus=os.sched_getaffinity(0);need(bool(cpus),'Actual available CPU')
    os.sched_setaffinity(0,{min(cpus)})
    need(root==C.SOURCE and args.output==C.OUTPUT and args.binding==C.REMOTE/'BINDING.json',
         'Exact new installed source/binding/output namespace')
    need(not any(p.is_symlink() for p in (root,*root.parents,args.binding,args.output)),
         'No source/binding/output aliases')
    output=args.output.resolve();need(not output.exists(),'Create-only once output')
    output.mkdir(parents=True);Store.sync_dir(output.parent)
    store=Store(output/'retained',budget)
    report={'passed':False,'candidate_imports_before_admission':0,'automatic_retry':False}
    errors=[];before=None;binding=None
    try:
        raw=args.binding.read_bytes();store.raw('BINDING.original.json',raw);binding=json.loads(raw)
        expected={'schema','source_manifest_sha256','hepta_root','python','installation','normal_request',
                  'output','root_authorization','origin','extractor','state_root',
                  'retained_state_scope','root_authorizes_public_retained_state_updates'}
        need(type(binding)is dict and set(binding)==expected,'Exact actual binding fields')
        need(binding['schema']==C.PROFILE,'Exact new profile')
        need(binding['source_manifest_sha256']==pin(root/'SOURCE_MANIFEST.json')['sha256'],'Bound source manifest')
        need(binding['output']==str(output),'Bound new output')
        need(binding['root_authorization']is True
             and binding['root_authorizes_public_retained_state_updates']is True
             and binding['retained_state_scope']==C.STATE_SCOPE
             and binding['state_root']==str(C.STATE),
             'Root authorizes the exact public retained service lifecycle, not a cloned owner')
        need(binding['hepta_root']==str(C.HEPTA) and binding['python']==C.PYTHON
             and binding['installation']==C.INSTALLATION,'Exact previously qualified backend')
        need(Path(binding['python']).resolve(strict=True)==Path(sys.executable).resolve(strict=True),
             'Actual admitted HIA interpreter; never the model venv by inference')
        request=binding['normal_request']
        need(request==C.normal_request(),'Exact new normal request and original finite resource envelope')
        need(request['idempotency_key']==C.KEY
             and request['timeout_seconds']==1000 and request['memory_max_bytes']==2*1024**3
             and request['cpu_quota_percent']==100,'Fixed external normal resource request')
        need(request['executable']==binding['python'] and request['cwd']==str(root)
             and request['args']==['-I','-B',str(root/'source/run_once.py'),'--binding',str(args.binding.resolve()),
                                   '--output',str(output)],'Actual declared argv and cwd')
        before=sources(root);store.obj('SOURCE_BEFORE.json',before)
        from execute import execute
        report=execute(binding,store)
    except BaseException as error:
        report['passed']=False
        errors.append({'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()})
    budget.begin_closing()
    try:
        after=sources(root);store.obj('SOURCE_AFTER.json',after)
        need(before is not None and after==before,'Frozen source unchanged through actual run')
    except BaseException as error:
        report['passed']=False;errors.append({'phase':'after','type':type(error).__name__,'message':str(error)})
    report.update(errors=errors,observed_wall_seconds=time.monotonic()-budget.started,
                  source_manifest_sha256=pin(root/'SOURCE_MANIFEST.json')['sha256'],
                  memory_as_bytes=1024**3,cpu_affinity=sorted(os.sched_getaffinity(0)),
                  work_wall_seconds=900,closing_wall_seconds=60,normal_wall_seconds=1000)
    if errors:report['passed']=False
    try:
        store.obj('RESULT.json',report);store.close();budget.check()
        # Include every retained actual state snapshot, public return and input; fail rather than
        # omit anything exceeding the fixed output/ZIP caps. No results are
        # copied from expected values into actual return positions.
        members=[];total=0
        for p in sorted(output.rglob('*')):
            budget.check()
            if p.is_symlink():raise ValueError('Output symlink not admissible')
            if not p.is_file():continue
            value=pin(p);total+=value['bytes'];need(total<=MAX_BYTES,'Complete output hard cap')
            members.append({'path':p.relative_to(output).as_posix(),**value})
        need(len(members)<=4096,'Complete output member cap')
        archive=output/'ACTUAL.original.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
            for row in members:
                budget.check();p=output/row['path']
                need(pin(p)=={k:row[k]for k in ('bytes','sha256')},'Stable exact archive member')
                z.write(p,row['path']);need(archive.stat().st_size<=MAX_BYTES,'ZIP hard cap')
        with archive.open('rb')as f:os.fsync(f.fileno())
        Store.sync_dir(output)
        with zipfile.ZipFile(archive)as z:
            need(z.namelist()==[r['path']for r in members],'Full ordered ZIP inventory')
            for row in members:
                budget.check();data=z.read(row['path'])
                need(len(data)==row['bytes'] and sha256(data).hexdigest()==row['sha256'],'Full ZIP CRC/hash/EOF')
        receipt={'passed':report['passed'] and not errors,'archive':pin(archive),'members':members,
                 'result':pin(output/'retained/RESULT.json'),'closing_deadline_extension':False,
                 'actual_wall_seconds':time.monotonic()-budget.started}
        data=wire(receipt)+b'\n'
        with (output/'RECEIPT.json').open('xb')as f:f.write(data);f.flush();os.fsync(f.fileno())
        Store.sync_dir(output);budget.check()
        sys.stdout.buffer.write(wire({'passed':receipt['passed'],'receipt_sha256':sha256(data).hexdigest()})+b'\n')
        sys.stdout.buffer.flush();budget.check()
        os._exit(0 if receipt['passed'] else 1)
    except BaseException as error:
        # Partial immutable prefix remains. No fresh closing interval and no
        # fabricated success receipt after a failed archive.
        budget.check()
        try:
            data=wire({'passed':False,'type':type(error).__name__,'message':str(error)})+b'\n'
            with (output/'CLOSING_ERROR.json').open('xb')as f:f.write(data);f.flush();os.fsync(f.fileno())
            Store.sync_dir(output)
        except BaseException:pass
        budget.check();os._exit(1)


if __name__=='__main__':main()

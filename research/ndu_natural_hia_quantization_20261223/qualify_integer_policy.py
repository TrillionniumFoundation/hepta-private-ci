"""One prospective exact arithmetic qualification; requires separate Root execution GO."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types
import zipfile
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
OLD_SHA = 'b5f856430ffbe253da5530ea499ddad1820463833792ce02b33fd38b86ca94f2'
OLD_FILES = {'DERIVATION_ZH.md','integer_policy.py','QUALIFICATION_PROTOCOL.json','DISPLAY_TABLE.json'}
FILES = OLD_FILES | {'SOURCE_MANIFEST.json','quantization_cases.py',
                     'qualify_integer_policy.py','RUNNER_PROTOCOL.json'}
STAMP = ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
RAW_CAP, FILE_CAP = 32*1024**2, 512


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def parse(raw):
    def pairs(rows):
        result={}
        for k,v in rows:
            need(k not in result,'Unique metadata keys')
            result[k]=v
        return result
    def nonfinite(_value):
        raise ValueError('Finite metadata only')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=nonfinite)


def render(value):
    if type(value) is Fraction:
        return dict(type='Fraction',numerator=str(value.numerator),denominator=str(value.denominator))
    if type(value) is tuple:
        return dict(type='tuple',items=[render(v) for v in value])
    if type(value) is float:
        return dict(type='float',hex=value.hex())
    if type(value) is list:
        return [render(v) for v in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value),'String metadata keys')
        return {k:render(v) for k,v in value.items()}
    need(value is None or type(value) in (str,int,bool),'Explicit retained value type')
    return value


def canonical(value):
    return (json.dumps(render(value),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def read(path, cap=262144):
    path=Path(path).absolute()
    need(path.resolve()==path,'Canonical original path')
    before=path.lstat()
    stamp=tuple(getattr(before,k) for k in STAMP)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
         'Bounded single-link regular original')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        need(tuple(getattr(os.fstat(stream.fileno()),k) for k in STAMP)==stamp,'Opened original inode')
        raw=stream.read(cap+1)
        need(tuple(getattr(os.fstat(stream.fileno()),k) for k in STAMP)==stamp,'Unchanged opened original')
    need(len(raw)==before.st_size and tuple(getattr(path.lstat(),k) for k in STAMP)==stamp,
         'Complete original byte read')
    return raw,dict(**identity(raw),stat=list(stamp))


def sources(expected):
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0,'Use -I -B; no -O')
    raw,row=read(ROOT/'RUNNER_SOURCE_MANIFEST.json')
    need(row['sha256']==expected,'External complete runner manifest')
    manifest=parse(raw)
    need(manifest['schema']=='integer-policy-qualification-runner-source-v1'
         and set(manifest['files'])==FILES and manifest['candidate_manifest_sha256']==OLD_SHA,
         'Exact runner source closure')
    words={'RUNNER_SOURCE_MANIFEST.json':raw};before={'RUNNER_SOURCE_MANIFEST.json':row}
    for name,pin in manifest['files'].items():
        word,seen=read(ROOT/name)
        need(identity(word)==pin,'Every runner source byte pinned')
        words[name],before[name]=word,seen
    original=parse(words['SOURCE_MANIFEST.json'])
    need(identity(words['SOURCE_MANIFEST.json'])['sha256']==OLD_SHA
         and original['schema']=='fixed-model-hia-integer-count-source-v1'
         and set(original['files'])==OLD_FILES,'Unchanged original four-file closure')
    need(all(original['files'][n]==manifest['files'][n] for n in OLD_FILES),'All four old bytes unchanged')
    return words,before


class Store:
    def __init__(self, root):
        self.root,self.attempts=root,{}
    def put(self,name,raw):
        need(type(name) is str and '\\' not in name and not name.startswith('/')
             and all(p not in ('','.','..') for p in name.split('/')),'Relative retained name')
        need(type(raw) is bytes and name not in self.attempts,'New complete byte write only')
        self.attempts[name]=dict(intended=identity(raw),created=False,durable=False)
        need(len(self.attempts)<=FILE_CAP and sum(r['intended']['bytes'] for r in self.attempts.values())<=RAW_CAP,
             'Finite original budget; no deletion or truncation on failure')
        path=self.root/name
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        need(path.parent.resolve()==path.parent,'No symlink output parent')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        self.attempts[name]['created']=True
        with os.fdopen(fd,'wb') as stream:
            need(stream.write(raw)==len(raw),'Complete original write')
            stream.flush();os.fsync(stream.fileno())
        need(read(path,RAW_CAP)[0]==raw,'Full durable original readback')
        self.attempts[name]['durable']=True
        return dict(name=name,**identity(raw))
    def json(self,name,value):
        return self.put(name,canonical(value))


def inventory(root,excluded=()):
    files={};total=0;dirs=0
    def failed(error):
        raise error
    for parent,children,names in os.walk(root,followlinks=False,onerror=failed):
        parent=Path(parent);dirs+=1
        need(dirs<=FILE_CAP and stat.S_ISDIR(parent.lstat().st_mode),'Bounded directory namespace')
        need(all(stat.S_ISDIR((parent/n).lstat().st_mode) for n in children),'No symlink directories')
        for name in names:
            path=parent/name;rel=path.relative_to(root).as_posix()
            if rel in excluded:
                continue
            raw,_=read(path,RAW_CAP);files[rel]=identity(raw);total+=len(raw)
            need(len(files)<=FILE_CAP and total<=RAW_CAP,'Entire raw namespace fits; never truncate')
    return dict(files=files,raw_bytes=total,file_count=len(files))


def finish(store, verification_passed):
    root=store.root
    excluded=('ORIGINALS.private.zip','TERMINAL.json','FINALIZATION_FAILURE.json')
    current=inventory(root,excluded)
    if verification_passed:
        need(set(current['files'])==set(store.attempts)
             and all(row['created'] and row['durable']
                 and current['files'][name]==row['intended'] for name,row in store.attempts.items()),
             'All successful originals are complete registered writes; no extras')
    manifest=store.json('OUTPUT_MANIFEST.json',dict(
        schema='integer-policy-qualification-output-files-v1',**current,write_attempts=store.attempts))
    full=dict(current['files']);full['OUTPUT_MANIFEST.json']={k:manifest[k] for k in ('bytes','sha256')}
    need(len(full)<=FILE_CAP and sum(r['bytes'] for r in full.values())<=RAW_CAP,'Final manifest in whole budget')
    archive_path=root/'ORIGINALS.private.zip'
    with zipfile.ZipFile(archive_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,pin in sorted(full.items()):
            raw,_=read(root/name,RAW_CAP);need(identity(raw)==pin,'Original unchanged before packaging')
            archive.writestr(name,raw)
    fd=os.open(archive_path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    need(archive_path.stat().st_size<=RAW_CAP,'Finite complete ZIP size')
    with zipfile.ZipFile(archive_path,'r') as archive:
        need(len(archive.namelist())==len(set(archive.namelist()))==len(full)
             and set(archive.namelist())==set(full) and archive.testzip() is None,'Full ZIP namespace/CRC')
        for name,pin in full.items():
            need(identity(archive.read(name))==pin,'Every original ZIP member SHA')
    need(inventory(root,excluded)['files']==full,'Full raw namespace unchanged after ZIP')
    return dict(archive=dict(name=archive_path.name,**identity(read(archive_path,RAW_CAP)[0])),
                manifest=manifest,files=len(full),raw_bytes=sum(r['bytes'] for r in full.values()),
                fsync_CRC_and_every_member_SHA=True,complete_raw_namespace_rechecked=True)


def load_module(name,raw,filename):
    need(name not in sys.modules,'Unique qualification-only module name')
    module=types.ModuleType(name);module.__file__=str(filename);sys.modules[name]=module
    exec(compile(raw,str(filename),'exec'),module.__dict__)
    return module


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--runner-manifest-sha256',required=True)
    args=parser.parse_args()
    words,before=sources(args.runner_manifest_sha256)
    protocol=parse(words['RUNNER_PROTOCOL.json'])
    plan=parse(words['QUALIFICATION_PROTOCOL.json'])
    need(protocol['candidate_manifest_sha256']==OLD_SHA and protocol['case_groups']==12
         and protocol['max_raw_bytes']==RAW_CAP and protocol['max_files']==FILE_CAP
         and protocol['automatic_retry'] is False,'Fixed arithmetic runner protocol')
    output=args.output.absolute()
    need(output.resolve()==output and not output.exists() and not output.is_symlink()
         and not output.is_relative_to(ROOT) and not ROOT.is_relative_to(output),'New canonical disjoint output')
    os.umask(0o077);output.mkdir(mode=0o700,parents=True)
    store=Store(output);started=time.monotonic_ns();failures=[];groups=[];row_counts=[];current_group=None
    modules=('_hia_integer_candidate_b5f856','_hia_integer_cases_once')
    def failure(error,stage):
        raw=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        record=dict(stage=stage,type=type(error).__name__,traceback_retained=False);failures.append(record)
        try:
            store.put(f'FAILURE_{len(failures):02d}.original.txt',raw);record['traceback_retained']=True
        except BaseException:
            sys.stderr.buffer.write(raw);traceback.print_exc()
    try:
        for name,word in words.items():
            store.put('source/'+name,word)
        store.json('SOURCE_IDENTITIES_BEFORE.json',before)
        store.json('REQUEST.json',dict(schema='integer-policy-arithmetic-request-v1',argv=sys.argv,
            candidate_manifest_sha256=OLD_SHA,runner_manifest_sha256=args.runner_manifest_sha256,
            model_or_kernel_inputs=False,native_HIA_executed=False,automatic_retry=False))
        candidate=load_module(modules[0],words['integer_policy.py'],ROOT/'integer_policy.py')
        cases=load_module(modules[1],words['quantization_cases.py'],ROOT/'quantization_cases.py')
        need(tuple(r['id'] for r in plan['cases'])==cases.CASE_IDS and len(cases.CASE_IDS)==12,'Original case order')
        laws={}
        for index,label in enumerate(cases.CASE_IDS):
            current_group=index;rows=[]
            def record(name,inputs,operation,verify):
                prefix=f'groups/{index:02d}/rows/{len(rows):02d}_{name}'
                store.json(prefix+'.input.json',inputs)
                observed=operation()
                item=store.json(prefix+'.observed.json',observed)
                need(verify(observed),'Fixed exact expected arithmetic: '+name)
                rows.append(dict(name=name,passed=True,observed=item))
                return observed
            def reject(name,inputs,operation):
                prefix=f'groups/{index:02d}/rows/{len(rows):02d}_{name}'
                store.json(prefix+'.input.json',inputs)
                try:
                    observed=operation()
                except ValueError as error:
                    raw=''.join(traceback.TracebackException.from_exception(error,capture_locals=False).format()).encode()
                    item=store.put(prefix+'.rejection.original.txt',raw)
                    rows.append(dict(name=name,passed=True,expected_exception='ValueError',original_trace=item))
                else:
                    store.json(prefix+'.unexpected.json',observed)
                    raise ValueError('Invalid exact-domain input was accepted: '+name)
            cases.run_group(index,candidate,record,reject,laws)
            row_counts.append(len(rows))
            need(len(rows)==protocol['rows_per_group'][index],'Fixed row count of each case group')
            result=dict(id=label,index=index,passed=True,rows=rows)
            store.json(f'groups/{index:02d}/RESULT.json',result);groups.append(result)
        need(row_counts==protocol['rows_per_group'] and len(groups)==12,'All twelve exact case groups')
    except BaseException as error:
        failure(error,'qualification-group-'+str(current_group))
    finally:
        for name in modules:
            sys.modules.pop(name,None)
        after={}
        for name,word in words.items():
            try:
                raw,row=read(ROOT/name);after[name]=row
                if raw!=word:
                    store.put('changed_source/'+name,raw)
                need(raw==word and row==before[name],'Every original source byte and stat unchanged')
            except BaseException as error:
                failure(error,'source-postcheck:'+name)
        try:
            store.json('SOURCE_IDENTITIES_AFTER.json',after)
        except BaseException as error:
            failure(error,'source-after-record')
    try:
        store.json('QUALIFICATION_CONTENT.json',dict(
            schema='integer-policy-arithmetic-content-v1',passed=False,finalization_pending=True,
            verification_passed=not failures and len(groups)==12,groups=groups,failures=failures,
            source_manifest_sha256=OLD_SHA,runner_manifest_sha256=args.runner_manifest_sha256,
            original_four_sources_unchanged=after==before,case_groups_completed=len(groups),
            row_counts_completed=row_counts,elapsed_nanoseconds_before_pack=time.monotonic_ns()-started,
            model_or_kernel_or_optimizer_or_RNG_or_HIA_executed=False,transcendental_bounds_evaluated=False))
        verified=not failures and len(groups)==12
        packed=finish(store,verified)
        need(not verified or packed['files']==protocol['successful_archive_members'],
             'Exact complete successful archive member count')
        terminal=dict(schema='integer-policy-arithmetic-terminal-v1',
            passed=not failures and len(groups)==12,finalization_complete=True,originals=packed,
            candidate_manifest_sha256=OLD_SHA,runner_manifest_sha256=args.runner_manifest_sha256,
            case_groups_completed=len(groups),failure_override='FINALIZATION_FAILURE.json',
            actual_native_exit0_and_full_native_stdout_stderr_required=True,
            self_archive_excludes_own_terminal_and_native_process_observations=True,
            no_automatic_retry=True)
        store.json('TERMINAL.json',terminal)
    except BaseException as error:
        failure(error,'complete-original-finalization')
        terminal=dict(passed=False,finalization_complete=False,failures=failures,
                      raw_and_partial_archive_retained=True,automatic_retry=False)
        try:
            store.json('FINALIZATION_FAILURE.json',terminal)
        except BaseException:
            traceback.print_exc()
    print(json.dumps(terminal,sort_keys=True))
    return 0 if terminal['passed'] and terminal['finalization_complete'] else 1


if __name__=='__main__':
    raise SystemExit(main())

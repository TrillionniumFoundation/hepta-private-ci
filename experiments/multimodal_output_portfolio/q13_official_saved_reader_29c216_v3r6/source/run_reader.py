"""One root-authorized complete saved-data audit. Never starts a service."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
import zipfile

FILE_CAP=8<<20
OUTPUT_CAP=512<<20
ARCHIVE_CAP=576<<20
COUNT_CAP=32768
WORK_SECONDS=300
CLOSE_SECONDS=60
TERMINAL_RESERVE_SECONDS=1


class ClosingBudget:
    """One absolute closing deadline; caught alarms cannot reopen heavy work."""
    def __init__(self,started):
        self.started=time.monotonic()
        self.deadline=min(started+WORK_SECONDS+CLOSE_SECONDS,self.started+CLOSE_SECONDS)
        self.bulk_deadline=self.deadline-TERMINAL_RESERVE_SECONDS
        self.expired=False;self.expired_phase=None;self.phase='closing-entry'
    def expire(self):
        if not self.expired:self.expired_phase=self.phase
        self.expired=True
    def bulk(self,phase):
        self.phase=phase
        if time.monotonic()>=self.deadline:os._exit(124)
        if self.expired or time.monotonic()>=self.bulk_deadline:
            self.expire()
            raise TimeoutError('absolute closing bulk deadline: '+phase)
    def arm_bulk(self,phase):
        self.bulk(phase);remaining=self.bulk_deadline-time.monotonic()
        if remaining<=0:
            self.expire()
            raise TimeoutError('absolute closing bulk deadline: '+phase)
        signal.setitimer(signal.ITIMER_REAL,remaining)
    def terminal(self):
        self.phase='terminal-receipt'
        if time.monotonic()>=self.deadline:
            self.expire();os._exit(124)
    def arm_terminal(self):
        self.terminal();remaining=self.deadline-time.monotonic()
        if remaining<=0:
            self.expire();os._exit(124)
        signal.setitimer(signal.ITIMER_REAL,remaining)
    def record(self):
        return {'started_monotonic':self.started,'deadline_monotonic':self.deadline,
                'heavy_deadline_monotonic':self.bulk_deadline,
                'terminal_reserve_seconds':TERMINAL_RESERVE_SECONDS,
                'expired_latched':self.expired,'first_expired_phase':self.expired_phase,
                'last_phase':self.phase,
                'deadline_extended':False}


def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(obj):return (json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def directory(path):
    if path.exists():
        if not path.is_dir() or path.is_symlink():raise ValueError('regular directory required')
        return
    directory(path.parent);path.mkdir();sync(path.parent)
def sync(path):
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_DIRECTORY',0))
    try:os.fsync(fd)
    finally:os.close(fd)
def raw_write(path,body):
    with path.open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    sync(path.parent)


def source_inventory(root,expected,closing=None):
    if closing is not None:closing.bulk('source-manifest')
    raw=(root/'SOURCE_MANIFEST.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('frozen reader manifest SHA')
    mf=json.loads(raw);files=mf['members'];result={}
    if not 0<len(files)<=64:raise ValueError('bounded reader source manifest')
    for row in files:
        if closing is not None:closing.bulk('source-member')
        name=row['path'];p=PurePosixPath(name)
        if p.is_absolute() or str(p)!=name or any(x in ('','.','..') for x in name.split('/')) or name in result:
            raise ValueError('safe unique source member')
        path=root/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size>FILE_CAP:raise ValueError('source type/cap')
        body=path.read_bytes();identity={'bytes':len(body),'sha256':sha(body)}
        if identity!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('source body identity')
        result[name]=identity
    if closing is not None:closing.bulk('source-inventory-complete')
    return {'manifest':{'bytes':len(raw),'sha256':sha(raw)},'members':result}


class Audit:
    def __init__(self,output):
        self.output=output;self.members={};self.raw_total=0;self.check_count=0
        self.artifact_paths={};self.inputs={};self.stage='admission'
        self.observation_unavailability_count=0
        self.closing=None
    def close_guard(self,phase):
        if self.closing is not None:self.closing.bulk(phase)
    def save(self,name,value):
        self.close_guard('save:'+name)
        p=PurePosixPath(name)
        if p.is_absolute() or str(p)!=name or any(x in ('','.','..') for x in name.split('/')):
            raise ValueError('safe audit output member')
        body=value if type(value)is bytes else encoded(value)
        if name in self.members or len(body)>FILE_CAP or len(self.members)>=COUNT_CAP or self.raw_total+len(body)>OUTPUT_CAP:
            raise ValueError('new bounded output namespace')
        path=self.output/name;directory(path.parent);raw_write(path,body)
        self.close_guard('save-readback:'+name)
        identity={'bytes':len(body),'sha256':sha(body)}
        if path.read_bytes()!=body:raise ValueError('full output byte readback')
        self.members[name]=identity;self.raw_total+=len(body);return identity
    def original(self,item,name):
        from q13_io import read,require
        require(type(item)is dict and set(item)=={'path','bytes','sha256'},'exact original path/bytes/SHA')
        body=read(item['path'],item);self.save(name,body)
        prior=self.inputs.get(item['path']);require(prior is None or prior==item,'same input path cannot change identity')
        self.inputs[item['path']]=item;return body
    def check(self,name,passed):
        if type(passed)is not bool:raise ValueError('exact check boolean')
        self.check_count+=1
        self.save('checks/%06d.json'%self.check_count,{'index':self.check_count,'name':name,'passed':passed})
        if not passed:raise ValueError(name)


def preserve(audit,path):
    audit.close_guard('archive-index')
    audit.save('OUTPUT_MANIFEST.json',{'files':audit.members,'raw_bytes_before_index':audit.raw_total})
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,identity in sorted(audit.members.items()):
            audit.close_guard('archive-member-write')
            p=audit.output/name;body=p.read_bytes()
            if {'bytes':len(body),'sha256':sha(body)}!=identity:raise ValueError('changed audit file')
            z.writestr(name,body)
            if z.fp.tell()>ARCHIVE_CAP:raise ValueError('archive cap')
    with path.open('rb')as f:os.fsync(f.fileno())
    audit.close_guard('archive-directory-sync')
    sync(path.parent);size=path.stat().st_size
    if size>ARCHIVE_CAP:raise ValueError('archive cap after central directory')
    with zipfile.ZipFile(path)as z:
        if z.comment or z.namelist()!=sorted(audit.members):raise ValueError('whole audit archive namespace')
        for info in z.infolist():
            audit.close_guard('archive-member-verify')
            h=hashlib.sha256();n=0
            with z.open(info)as f:
                while True:
                    audit.close_guard('archive-member-stream')
                    b=f.read(65536)
                    if not b:break
                    h.update(b);n+=len(b)
                if f.read(1):raise ValueError('archive EOF')
            if {'bytes':n,'sha256':h.hexdigest()}!=audit.members[info.filename]:raise ValueError('archive member identity')
    h=hashlib.sha256()
    with path.open('rb')as f:
        for block in iter(lambda:f.read(1<<20),b''):
            audit.close_guard('archive-whole-SHA');h.update(block)
    audit.close_guard('archive-complete')
    return {'path':str(path),'bytes':size,'sha256':h.hexdigest(),'members':len(audit.members),
            'all_members_SHA_CRC_EOF':True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-sha',required=True);p.add_argument('--binding',required=True)
    p.add_argument('--binding-sha',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();root=Path(__file__).resolve().parents[1];output=Path(a.output)
    if not output.is_absolute()or output.exists():raise ValueError('fresh absolute reader output required')
    output.mkdir();sync(output.parent);audit=Audit(output);started=time.monotonic();error=None;secondary=[];result=None
    resource.setrlimit(resource.RLIMIT_CPU,(200,240));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if hasattr(os,'sched_getaffinity'):
        cpus=os.sched_getaffinity(0)
        if cpus:os.sched_setaffinity(0,{min(cpus)})
    closing=None
    def expired(sig,frame):
        if closing is not None:
            closing.expire()
            # Bound exception unwinding (including ZipFile.close) by the same
            # original absolute deadline after the one-shot bulk alarm fired.
            remaining=closing.deadline-time.monotonic()
            if remaining<=0:os._exit(124)
            signal.setitimer(signal.ITIMER_REAL,remaining)
        raise TimeoutError('fixed saved-reader resource signal '+str(sig))
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(WORK_SECONDS)
    before=None;archive=None
    try:
        audit.save('REQUEST.json',vars(a));before=source_inventory(root,a.source_sha);audit.save('SOURCE_BEFORE.json',before)
        for name in ['SOURCE_MANIFEST.json']+list(before['members']):audit.save('frozen_source/'+name,(root/name).read_bytes())
        sys.path.insert(0,str(root/'source'))
        from q13_io import parse,require,read
        from q13_metadata import admit_metadata
        from q13_chain import stage_chain,full_artifacts
        from q13_values import batch_values,join_all
        raw=read(a.binding);require(sha(raw)==a.binding_sha,'actual root binding SHA');audit.save('ROOT_BINDING.original.json',raw)
        binding=parse(raw)
        require(binding['schema']=='q13.complete-official.saved-binding.recovery-v3r1' and
                binding['authorized_saved_data_readback'] is True and
                binding['new_service_native_model_execution_authorized'] is False and
                binding['source_manifest_sha256']==a.source_sha and binding['missing']==[] and
                binding['all_inputs_located'] is True,'complete explicit read-only binding')
        for i,item in enumerate(binding['history']):audit.original(item,'history/%03d.original'%i)
        audit.stage='metadata';mapping,workloads=admit_metadata(audit,binding['metadata'])
        candidates=[];baselines=[];chains=[];seen=set();request_kinds={};artifact_kinds={}
        require(type(binding['batches'])is list and len(binding['batches'])==24,'all24 actual batches required')
        for item in binding['batches']:
            b=item['batch'];require(type(b)is int and 0<=b<24 and b not in seen,'unique actual batch');seen.add(b)
            audit.stage='batch_%02d'%b
            for stage,originals in item['stages'].items():
                kind=originals.get('request_retention_kind','unspecified');request_kinds[kind]=request_kinds.get(kind,0)+1
            chain=stage_chain(audit,b,item['stages'],workloads[b][0]);raw,obj=full_artifacts(audit,chain,item['artifacts'])
            for original in item['artifacts'].values():
                kind=original.get('source_kind','paged_originals');artifact_kinds[kind]=artifact_kinds.get(kind,0)+1
            c,d=batch_values(audit,b,raw,obj,chain,workloads[b][1]);candidates.extend(c);baselines.extend(d);chains.append(chain)
        audit.stage='cross-batch-real-value-join';joined=join_all(audit,mapping,candidates,baselines,chains)
        result={**joined,'batch_count':24,'native_return_source':'official measurements observations native fields',
                'request_retention_kinds':request_kinds,'lost_original_wire_bytes_reconstructed':False,
                'artifact_custody_kinds':artifact_kinds,
                'metadata_container_kind':binding['metadata'].get('container_kind','original_full'),
                'intermediate_observation_unavailability_originals':audit.observation_unavailability_count,
                'all_artifact_historical_pages_reaudited':artifact_kinds.get('git_complete_original',0)==0,
                'history_original_files':len(binding['history']),'new_Core_SMT_model_H_calls':0}
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'stage':audit.stage,'traceback':traceback.format_exc()}
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        closing=ClosingBudget(started);audit.closing=closing
        try:
            closing.arm_bulk('source-after')
            after=source_inventory(root,a.source_sha,closing);audit.save('SOURCE_AFTER.json',after)
            if before is not None and after!=before:raise ValueError('reader source changed')
            closing.arm_bulk('all-inputs-after')
            for item in audit.inputs.values():
                closing.bulk('one-input-after')
                from q13_io import read
                read(item['path'],item)
            closing.bulk('all-inputs-after-complete')
            audit.save('ALL_INPUTS_UNCHANGED.json',{'inputs':list(audit.inputs.values()),'verified':True})
        except BaseException as exc:secondary.append({'phase':'after','error':repr(exc)})
    try:
        closing.arm_bulk('result-publication')
        process={'schema':'q13.official-saved-audit.recovery-v3r2',
                 'passed_before_archive':error is None and not secondary and not closing.expired,
                 'result':result,'error':error,'preservation_errors':list(secondary),'checks':audit.check_count,
                 'wall_seconds':time.monotonic()-started,'source_manifest_sha256':a.source_sha,
                 'closing':closing.record(),
                 'new_native_Core_SMT_model_service_calls':0,'performance_claim':False}
        audit.save('RESULT.json',process)
        closing.arm_bulk('archive')
        archive=preserve(audit,output.with_name(output.name+'.original.zip'))
    except BaseException as exc:secondary.append({'phase':'archive','error':repr(exc)})
    final_passed=False
    try:
        closing.arm_terminal()
        receipt={'schema':'q13.official-saved-audit.recovery-v3r2',
                 'passed':error is None and not secondary and not closing.expired and archive is not None,
                 'archive':archive,'error':error,'preservation_errors':secondary,
                 'source_manifest_sha256':a.source_sha,'closing':closing.record(),
                 'new_native_Core_SMT_model_service_calls':0,'performance_claim':False}
        raw_write(output.with_name(output.name+'.RECEIPT.json'),encoded(receipt))
        closing.terminal()
        print(encoded({'passed':receipt['passed'],'checks':audit.check_count,'archive':archive}).decode(),
              end='',flush=True)
        closing.terminal();final_passed=receipt['passed']
    except BaseException as exc:
        # No heavy work or new deadline after terminal publication failure.
        # Any partial prefix/ZIP/receipt remains; nonzero exit is mandatory.
        final_passed=False
        if time.monotonic()<closing.deadline:
            try:
                closing.arm_terminal()
                sys.stderr.write(encoded({'passed':False,'phase':'terminal-publication',
                                          'error':repr(exc)[:1024],
                                          'complete_receipt_not_established':True}).decode())
                sys.stderr.flush();closing.terminal()
            except BaseException:
                pass
    finally:
        # Keep the original absolute timer armed through the last guard and
        # OS exit; no interpreter finalizers or post-receipt Python cleanup.
        closing.terminal()
        os._exit(0 if final_passed else 1)

if __name__=='__main__':main()

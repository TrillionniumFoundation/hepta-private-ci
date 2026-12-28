"""Root-only bounded saved-byte verifier. No HIA/producer imports or calls."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from budget import Budget,WorkDeadline
from retention import Store,wire,need
from c3_origin import stable_read,pin,decode
from read_saved import verify
import replay_contract as C
import reader_contract as R


class ReadBudget(Budget):
    WORK=300
    def expired(self,_signum,_frame):
        if self.closing:os._exit(124)
        self.begin_closing()
        raise WorkDeadline('Fixed 300-second saved-byte work interval expired')


def source_image(root,check):
    raw=stable_read(root/'SOURCE_MANIFEST.json',2<<20,check)
    rows=decode(raw)['files'];result={}
    need(type(rows)is list and len(rows)<=96,'Finite complete fixed source')
    for row in rows:
        p=root/row['path'];need(not Path(row['path']).is_absolute()and '..'not in Path(row['path']).parts,
                              'Safe source member')
        b=stable_read(p,16<<20,check)
        need(pin(b)=={k:row[k]for k in('bytes','sha256')},'Whole saved-reader source byte identity')
        result[row['path']]=pin(b)
    need(len(result)==len(rows),'Unique complete source members')
    return raw,result


def main():
    p=argparse.ArgumentParser();p.add_argument('--source-sha',required=True)
    p.add_argument('--receipt-sha',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();budget=ReadBudget();root=Path(__file__).resolve().parents[1]
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(240,270));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    out=Path(args.output)
    need(root==R.SOURCE and out==R.OUTPUT and not out.exists(),
         'Fixed new source and create-only reader output')
    out.mkdir();Store.sync_dir(out.parent);store=Store(out/'retained',budget)
    report={'passed':False};error=None;before=None;checks=0
    try:
        store.obj('REQUEST.json',vars(args))
        source,before=source_image(root,store.check)
        need(pin(source)['sha256']==args.source_sha,'Expected frozen whole source manifest')
        store.raw('SOURCE_MANIFEST.original.json',source);store.obj('SOURCE_BEFORE.json',before)
        producer=stable_read(root/'provenance/PRODUCER_SOURCE_MANIFEST.original.json',2<<20,store.check)
        need(pin(producer)['sha256']==R.PRODUCER_SOURCE_SHA,'Exact original producer source, separate from reader')
        store.raw('PRODUCER_SOURCE_MANIFEST.original.json',producer)
        receipt=stable_read(C.OUTPUT/'RECEIPT.json',16<<20,store.check)
        store.raw('PRODUCER_RECEIPT.original.json',receipt)
        need(args.receipt_sha==R.PRODUCER_RECEIPT['sha256'] and pin(receipt)==R.PRODUCER_RECEIPT,
             'Exact actual successful producer receipt; no substituted future run')
        archive=stable_read(C.OUTPUT/'ACTUAL.original.zip',128<<20,store.check)
        need(pin(archive)==R.PRODUCER_ARCHIVE,'Exact original successful producer archive')
        store.obj('PRODUCER_ARCHIVE_IDENTITY.json',{'path':str(C.OUTPUT/'ACTUAL.original.zip'),**pin(archive),
            'whole_bytes_read':True,'input_archive_not_duplicated_in_reader_output':True})
        def check():
            nonlocal checks
            checks+=1;store.check()
        report=verify(archive,receipt,producer,check)
        report['checks']=checks
        report['reader_schema']=R.PROFILE
        report['reader_source_manifest_sha256']=pin(source)['sha256']
        report['producer_source_manifest_sha256']=R.PRODUCER_SOURCE_SHA
        report['previous_reader_failure_preserved']=True
        report['P01_relation']='original-PUBLIC-JSON-to-typed-EVENT-canonical-lease-metadata'
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        report={'passed':False,'error':error,'checks':checks,'new_science_calls':0}
    budget.begin_closing()
    try:
        source,after=source_image(root,store.check)
        store.obj('SOURCE_AFTER.json',after)
        need(before is not None and before==after,'Reader source unchanged')
    except BaseException as exc:
        report['passed']=False;report['closing_source_error']={'type':type(exc).__name__,'message':str(exc)}
    try:
        report['elapsed_seconds']=time.monotonic()-budget.started
        result=store.obj('RESULT.json',report);store.close();budget.check()
        members=[]
        for f in sorted(out.rglob('*')):
            budget.check()
            need(not f.is_symlink(),'No reader-output aliases')
            if f.is_file():members.append({'path':f.relative_to(out).as_posix(),**pin(f.read_bytes())})
        need(len(members)<=256 and sum(r['bytes']for r in members)<=32<<20,'Complete bounded reader output')
        archive=out/'ORIGINALS.zip'
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
            for row in members:
                budget.check();data=(out/row['path']).read_bytes()
                need(pin(data)=={k:row[k]for k in('bytes','sha256')},'Stable reader evidence')
                z.writestr(row['path'],data)
        with archive.open('rb')as f:os.fsync(f.fileno())
        Store.sync_dir(out)
        with zipfile.ZipFile(archive)as z:
            need(z.namelist()==[r['path']for r in members],'Complete reader ZIP')
            for row in members:
                budget.check();need(pin(z.read(row['path']))=={k:row[k]for k in('bytes','sha256')},'Reader EOF/CRC/SHA')
        receipt={'passed':report['passed'],'result':result,'archive':pin(archive.read_bytes()),
            'members':members,'new_science_calls':0,'closing_deadline_extension':False}
        raw=wire(receipt)+b'\n'
        with(out/'RECEIPT.json').open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
        Store.sync_dir(out);budget.check()
        sys.stdout.buffer.write(wire({'passed':report['passed'],'receipt_sha256':sha256(raw).hexdigest()})+b'\n')
        sys.stdout.buffer.flush();budget.check();os._exit(0 if report['passed']else 1)
    except BaseException as exc:
        try:
            budget.check()
            raw=wire({'passed':False,'type':type(exc).__name__,'message':str(exc),
                      'traceback':traceback.format_exc()})+b'\n'
            with(out/'CLOSING_ERROR.json').open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
            Store.sync_dir(out)
        except BaseException:pass
        budget.check();os._exit(1)


if __name__=='__main__':main()

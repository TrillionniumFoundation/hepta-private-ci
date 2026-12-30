"""Drive three SIGKILL boundaries and clean-process recoveries in private synthetic namespaces."""
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from booking_recovery_worker import BASE_PIN,BOOK,PENDING,INTENT,READY,ACTIVE,REMOVE,CLOSED,ABORT,offline


WORKER=Path(__file__).resolve().with_name('booking_recovery_worker.py')


def require(ok,why):
    if not ok:
        raise ValueError(why)


def files(folder):
    return {p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


def copy_case(source,name):
    path=source.parent/('case-'+name)
    shutil.copytree(source,path)
    path.chmod(0o700)
    return path


class Trial:
    def __init__(self):
        self.pids=set()
        self.trace=[]

    def launch(self,folder,op,result,kill=False,reason=None):
        initial=files(folder)
        with tempfile.TemporaryDirectory(prefix='worker-home-',dir=folder.parent) as tmp:
            p=subprocess.Popen([sys.executable,'-B',str(WORKER),op],cwd=folder,
                         env=dict(PATH='/usr/bin:/bin',LANG='C.UTF-8',HOME=tmp,TMPDIR=tmp),
                         stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                require(p.pid!=os.getpid() and p.pid not in self.pids,'process identity')
                self.pids.add(p.pid)
                if kill:
                    require(select.select([p.stdout],[],[],400)[0],'worker barrier timeout')
                    line=p.stdout.readline()
                    if not line:
                        raise ValueError('missing barrier '+repr(p.stderr.read()[-900:]))
                    record=json.loads(line)
                    require(record['pid']==p.pid and record['result']==result and p.poll() is None,'barrier')
                    at_barrier=files(folder)
                    p.kill()
                    extra,err=p.communicate(timeout=30)
                    require(not extra and p.returncode==-signal.SIGKILL and files(folder)==at_barrier,
                            'expected stable state after SIGKILL')
                else:
                    raw,err=p.communicate(timeout=400)
                    require(p.returncode==(73 if reason else 0),'worker failed '+repr(err[-900:]))
                    record=json.loads(raw)
                require(record.pop('pid')==p.pid and record['result']==result,'unexpected reply')
                current=files(folder)
                if reason:
                    require(record['reason']==reason and initial==current,'wrong fault handling')
                if not kill and op in ('replay','withdraw'):
                    require(initial==current,'repeat changed files')
                event=dict(worker=len(self.pids),case=folder.name[5:],op=op,exit=p.returncode,
                           before=sorted(initial),after=sorted(current),unchanged=initial==current,
                           same_book=(initial[BOOK]==current[BOOK] if BOOK in initial and BOOK in current else None),
                           **record)
                self.trace.append(event)
                print(event['worker'],folder.name,op,result,p.returncode,file=sys.stderr,flush=True)
                return event
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()

    def fault(self,folder,reason):
        self.launch(folder,'recover','rejected',reason=reason)

    def run(self,root):
        pre=root/'case-intent'
        live=root/'case-main'
        for folder in (pre,live):
            folder.mkdir(mode=0o700)
        self.launch(pre,'prepared','prepared',kill=True)
        require(list(files(pre))==[INTENT],'early effect')
        self.launch(pre,'recover','aborted_no_write')
        self.launch(pre,'replay','aborted')
        self.launch(pre,'recover','aborted')
        self.launch(live,'published','published',kill=True)
        before=files(live)
        require(set(before)=={BOOK,INTENT,READY},'publication shape')
        witness=(live/BOOK).read_bytes()
        adopted=self.launch(live,'recover','adopted_existing')
        require(adopted['same_book'] and adopted['publications']==0,'adoption rewrote draft')
        self.launch(live,'replay','already_active')
        self.launch(live,'recover','active')
        require((live/BOOK).read_bytes()==witness,'cold replay changed draft')
        active=copy_case(live,'copy-active')
        self.launch(live,'withdraw','removed',kill=True)
        require(set(files(live))=={INTENT,READY,ACTIVE,REMOVE},'withdrawal state')
        # Extra test of the preceding window by reconstructing it in a separate fixture.
        predelete=copy_case(live,'before-delete')
        (predelete/BOOK).write_bytes(witness)
        self.launch(live,'recover','finished_withdrawal')
        self.launch(live,'replay','revoked')
        self.launch(live,'withdraw','already_withdrawn')
        self.launch(live,'recover','withdrawn')
        require(BOOK not in files(live) and CLOSED in files(live),'revived')
        self.launch(predelete,'recover','finished_withdrawal')
        require(BOOK not in files(predelete),'withdraw left file')
        self.launch(predelete,'replay','revoked')
        # Private copies, never the original chain. Faults must leave every byte unchanged.
        f=copy_case(active,'changed-bytes')
        (f/BOOK).write_bytes(witness+b'!')
        self.fault(f,'workbook bytes')
        f=copy_case(active,'lost-workbook')
        (f/BOOK).unlink()
        self.fault(f,'missing active workbook')
        f=copy_case(active,'lost-intent')
        (f/INTENT).unlink()
        self.fault(f,'marker gap')
        f=copy_case(active,'changed-receipt')
        obj=json.loads((f/ACTIVE).read_bytes())
        obj['indices'].pop()
        (f/ACTIVE).write_text(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n')
        self.fault(f,'marker contents')
        f=copy_case(active,'changed-binding')
        obj=json.loads((f/INTENT).read_bytes())
        obj['permits']='0'*64
        (f/INTENT).write_text(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n')
        self.fault(f,'marker contents')
        f=copy_case(active,'missing-published')
        (f/ACTIVE).unlink()
        (f/BOOK).unlink()
        self.fault(f,'ambiguous publication')
        f=copy_case(active,'two-copies')
        (f/ACTIVE).unlink()
        (f/PENDING).write_bytes(witness)
        self.fault(f,'ambiguous publication')
        f=copy_case(active,'staged-only')
        (f/ACTIVE).unlink()
        (f/BOOK).rename(f/PENDING)
        self.fault(f,'staged only')
        f=copy_case(live,'revived')
        (f/BOOK).write_bytes(witness)
        self.fault(f,'orphan file')
        f=copy_case(live,'broken-tombstone')
        (f/CLOSED).write_bytes(b'{}')
        self.fault(f,'marker contents')
        f=copy_case(active,'wrong-cells')
        (f/ACTIVE).unlink()
        with ZipFile(f/BOOK) as z:
            contents=[(info,z.read(info)) for info in z.infolist()]
        with ZipFile(f/BOOK,'w') as z:
            for info,data in contents:
                if info.filename=='content.xml':
                    require(b'D000' in data,'marker cell')
                    data=data.replace(b'D000',b'D999')
                z.writestr(info,data)
        # Force agreement with the changed byte digest, so this probes logical cell comparison.
        obj=json.loads((f/READY).read_bytes())
        obj['workbook']=sha256((f/BOOK).read_bytes()).hexdigest()
        (f/READY).write_text(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n')
        self.fault(f,'workbook cells')
        f=copy_case(active,'unfinished-temp')
        (f/'active.writing').write_bytes(b'indeterminate')
        self.fault(f,'unexpected files')
        # A complete old, internally valid image is indistinguishable from a live one.
        # The withdrawn primary directory is left untouched.
        self.launch(active,'recover','active')
        self.launch(active,'replay','already_active')
        return dict(schema='booking.recovery.fixture.v1',baseline=BASE_PIN,synthetic=True,delivery=False,
                    workers=len(self.pids),events=self.trace)


if __name__=='__main__':
    os.umask(0o077)
    offline()
    with tempfile.TemporaryDirectory(prefix='booking-recover-') as path:
        out=Trial().run(Path(path))
    print(json.dumps(out,sort_keys=True,separators=(',',':')))

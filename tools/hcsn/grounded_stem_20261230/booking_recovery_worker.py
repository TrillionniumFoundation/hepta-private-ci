"""Private fault-injection worker. Only the fixed booking_desk synthetic fixture can be opened."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/'booking_desk.sha256').is_file() else HERE.parent/'booking_desk_lab'
BASE_PIN='c7cf599940fc49a034257394c695ede72822876586e5a0eb6170fa0289f964ee'
PINS={}
BOOK='drafts.ods'
READY='ready.json'
INTENT='intent.json'
ACTIVE='active.json'
REMOVE='removing.json'
CLOSED='withdrawn.json'
ABORT='aborted.json'
ORDER=(INTENT,READY,ACTIVE,REMOVE,CLOSED)
PENDING='unpublished.ods'


class Reject(Exception):
    pass


def must(ok,reason):
    if not ok:
        raise Reject(reason)


def sha(data):
    return sha256(data).hexdigest()


def wire(value):
    return (json.dumps(value,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode('utf-8')


def baseline():
    raw=(BASE/'booking_desk.sha256').read_bytes()
    must(sha(raw)==BASE_PIN,'baseline digest')
    for line in raw.decode('ascii').splitlines():
        pin,name=line.split('  ')
        must(Path(name).name==name and sha((BASE/name).read_bytes())==pin,'baseline file')
        PINS[name]=pin
    must(len(PINS)==11,'inventory')


baseline()
sys.path.insert(0,str(BASE))
from booking_desk_gate import decode,lines,grants,decide,canonical
from booking_desk_office import Calc,matrix,read_ods,offline


def subjects():
    p='booking_desk_permits.jsonl'
    q='booking_desk_proposals.jsonl'
    tickets=grants(lines(BASE/p,PINS[p]))
    items=lines(BASE/q,PINS[q])
    selected={}
    for k,item in enumerate(items):
        status,d=decide(k,item,tickets,{},0)
        if status=='save':
            selected[k]=d
    must(len(items)==28 and list(selected)==[0,1,2,3],'fixture mismatch')
    return selected,dict(schema='desk.recovery.v1',proposals=PINS[q],permits=PINS[p],epoch=1,
                         scope='draft_only',indices=list(selected),
                         cells=sha(canonical(matrix(selected)).encode('utf-8')))


def sync_folder(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def durable(path,raw):
    must(not path.exists() and not path.is_symlink(),'existing target')
    tmp=path.with_suffix('.writing')
    with tmp.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)
    sync_folder(path.parent)


class Batch:
    def __init__(self):
        self.root=Path.cwd()
        must(self.root.parent.name.startswith('booking-recover-') and self.root.name.startswith('case-')
             and self.root.stat().st_mode&0o777==0o700 and self.root.stat().st_uid==os.getuid(),
             'not private fixture')
        self.rows,self.binding=subjects()
        self.office=Calc(self.root)
        self.history=[]
        self.reads=0
        self.observed=None
        self.publications=0
        self.deletions=0
        self.source=None
        self.load()

    def model(self,name):
        return dict(self.binding,step=name,previous=sha(self.history[-1]) if self.history else None,
                    workbook=None if name in (ABORT,INTENT) else self.source)

    def load(self):
        files={x.name for x in self.root.iterdir()}
        must(files.issubset(set(ORDER)|{ABORT,BOOK,PENDING}),'unexpected files')
        for name in files:
            p=self.root/name
            must(not p.is_symlink() and p.is_file() and p.stat().st_nlink==1 and p.stat().st_size<=1048576,
                 'not private regular file')
        markers=files-{BOOK,PENDING}
        if ABORT in markers:
            must(markers=={INTENT,ABORT},'abort conflict')
            seq=(INTENT,ABORT)
        else:
            seq=ORDER[:len(markers)]
            must(set(seq)==markers,'marker gap')
        for name in seq:
            raw=(self.root/name).read_bytes()
            if name==READY:
                try:
                    obj=decode(raw)
                except (ValueError,UnicodeError):
                    raise Reject('invalid ready record')
                must(type(obj) is dict,'invalid ready record')
                self.source=obj.get('workbook')
                must(type(self.source) is str and len(self.source)==64 and
                     all(c in '0123456789abcdef' for c in self.source),'invalid digest')
            must(wire(self.model(name))==raw,'marker contents')
            self.history.append(raw)
        self.last=seq[-1] if seq else None
        present=BOOK in files
        staged=PENDING in files
        if self.last in (None,INTENT,CLOSED,ABORT):
            must(not present and not staged,'orphan file')
        if self.last==READY:
            must(present!=staged,'ambiguous publication')
        if self.last==ACTIVE:
            must(present and not staged,'missing active workbook')
        if self.last==REMOVE:
            must(not staged,'withdrawal conflict')
        if present or staged:
            path=self.root/(BOOK if present else PENDING)
            must(sha(path.read_bytes())==self.source,'workbook bytes')
            self.observe(read_ods(path),'workbook cells')

    def observe(self,actual,why):
        must(actual==matrix(self.rows),why)
        self.observed=sha(canonical(actual).encode('utf-8'))
        self.reads+=1

    def mark(self,name):
        raw=wire(self.model(name))
        durable(self.root/name,raw)
        self.history.append(raw)
        self.last=name

    def report(self,result):
        print(json.dumps(dict(result=result,pid=os.getpid(),office_calls=self.office.calls,
                publications=self.publications,deletions=self.deletions,reads=self.reads,
                phase=self.last,workbook=self.office.path.exists(),expected_cells=self.binding['cells'],
                observed_cells=self.observed),
                separators=(',',':'),sort_keys=True),flush=True)

    def barrier(self,label):
        self.report(label)
        sys.stdin.buffer.read(1)
        raise RuntimeError('expected external process termination')

    def start(self,stop):
        must(self.last is None,'occupied namespace')
        self.mark(INTENT)
        if stop=='prepared':
            self.barrier(stop)
        # Keep untrusted staging artifacts outside the published workspace. The previous
        # Calc fixture always writes a fixed filename, so stage it in its own directory.
        with tempfile.TemporaryDirectory(prefix='staging-',dir=self.root.parent) as stage:
            app=Calc(Path(stage))
            seen=app.save(self.rows)
            self.office.calls+=app.calls
            self.observe(seen,'staged readback')
            raw=app.path.read_bytes()
        self.source=sha(raw)
        pending=self.root/PENDING
        durable(pending,raw)
        self.mark(READY)
        must(not self.office.path.exists(),'cannot overwrite')
        os.replace(pending,self.office.path)
        sync_folder(self.root)
        self.publications+=1
        self.barrier('published')

    def remove(self):
        if self.office.path.exists():
            must(sha(self.office.path.read_bytes())==self.source,'changed before delete')
            self.office.path.unlink()
            sync_folder(self.root)
            self.deletions+=1

    def withdraw(self):
        if self.last==CLOSED:
            return 'already_withdrawn'
        must(self.last==ACTIVE,'not active')
        self.mark(REMOVE)
        self.remove()
        self.barrier('removed')

    def recover(self):
        if self.last==INTENT:
            self.mark(ABORT)
            return 'aborted_no_write'
        if self.last==READY:
            # A staged-only draft was never published. Do not infer authorization to publish it.
            must(self.office.path.exists(),'staged only')
            for attempt in range(3):
                try:
                    observed=self.office.reopen(self.rows)
                except ValueError as exc:
                    # A transient converter exit with no export cannot justify a new save.
                    # Only reopen this exact, unmodified input with another private profile.
                    if not str(exc).startswith('offline conversion failed') or attempt==2:
                        raise
                    must(sha(self.office.path.read_bytes())==self.source,'changed during reopen')
                else:
                    self.observe(observed,'cold read')
                    break
            self.mark(ACTIVE)
            return 'adopted_existing'
        if self.last==REMOVE:
            self.remove()
            self.mark(CLOSED)
            return 'finished_withdrawal'
        return {None:'nothing',ABORT:'aborted',ACTIVE:'active',CLOSED:'withdrawn'}[self.last]

    def replay(self):
        must(self.last in (ACTIVE,CLOSED,ABORT),'recovery required')
        return {ACTIVE:'already_active',CLOSED:'revoked',ABORT:'aborted'}[self.last]


def main(op):
    os.umask(0o077)
    offline()
    b=Batch()
    if op in ('prepared','published'):
        b.start(op)
    elif op in ('withdraw','recover','replay'):
        b.report(getattr(b,op)())
    else:
        raise Reject('unknown test operation')


if __name__=='__main__':
    try:
        main(sys.argv[1])
    except Reject as exc:
        print(json.dumps(dict(result='rejected',reason=str(exc),pid=os.getpid())),flush=True)
        raise SystemExit(73)

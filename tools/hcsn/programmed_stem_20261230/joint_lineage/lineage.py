"""One pending operation at the primary. A separate process retains one 32-byte head."""
from contextlib import contextmanager, closing
import fcntl
from hashlib import sha256
import multiprocessing as mp
import os
from pathlib import Path
import sqlite3
import sys

D = Path(__file__).resolve().parent
OLD = D.parent/'joint_epoch'
PINS = {
    "epoch.hepta": "feac3f18f3887da4eb3db228114017dd7d6f4a208c2f0069a444c0c47f471945",
    "runtime.py": "7ab572c19ba5100354d9abf8f63d8dfe97a176490fe15822bad92c193f6d2934",
    "book.py": "ec10478bb0a9227ccb32c5e91e3157584416e99a7ccfbe78e8adbd5668d3ac50"
}
for name,stamp in PINS.items():
    if sha256((OLD/name).read_bytes()).hexdigest()!=stamp:
        raise ValueError('changed upstream source: '+name)
sys.path.insert(0,str(OLD))
from runtime import Runtime, EVENT, TOKEN, CMD, request, live_token, check
from book import payload, SLOT, SEAL_BYTES, Record, floor_check

CTX = mp.get_context('fork')
PHASES = ('computed','stage_open','staged','tip_open','tip_sync','tip_swapped','voted',
          'publish_open','published')
DOMAIN = b'test-lineage-001'
PREFIX = b'HXPATH01'


def origin(runtime,scope):
    return payload(scope,0,runtime.engine(0).state,bytes(32))


def read_node(scope,data):
    check(type(data) is bytes and len(data)==SLOT.size+SEAL_BYTES,'record')
    check(sha256(data[:-SEAL_BYTES]).digest()==data[-SEAL_BYTES:],'storage checksum')
    domain,epoch,frame,last = SLOT.unpack_from(data)
    check(domain==scope,'stream identity')
    prior = live_token(domain,epoch,frame)
    # The ordinary token already covers the edition, full frame, domain and rollback cycle.
    # last is the digest of the previous lineage-bearing request, not only its label.
    head = sha256(PREFIX+prior+last).digest()
    return Record(prior[:-32]+head,frame,last)


def encode(token,action,rows=()):
    control,receipt,ordered = request(token,action,rows)
    items = b''.join(EVENT.pack(c,g,r,0,t) for c,g,r,t in ordered)
    return control[TOKEN.size:]+items,receipt


def consume(runtime,scope,data,op):
    node = read_node(scope,data)
    check(type(op) is bytes and CMD.size<=len(op)<=CMD.size+4096*EVENT.size,'command')
    action,n = CMD.unpack_from(op)
    check(len(op)==CMD.size+n*EVENT.size,'length')
    rows = []
    for c,g,r,pad,t in EVENT.iter_unpack(op[CMD.size:]):
        check(pad==0,'padding')
        rows.append((c,g,r,t))
    message,receipt,events = request(node.token,action,rows)
    check(receipt==sha256(node.token+op).digest(),'canonical bytes')
    epoch,frame,answer = runtime.apply(node.token,node.frame,message,events)
    return payload(scope,epoch,frame,receipt),b'' if answer is None else answer.tobytes()


@contextmanager
def lock(path):
    with path.open('rb') as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        yield


def stop(when,mode):
    if when==mode:
        os._exit(70+PHASES.index(when))


def swap(head,new,mode):
    temp = head.parent/'staging'
    with temp.open('xb') as f:
        f.write(new)
        stop('tip_open',mode)
        f.flush()
        os.fsync(f.fileno())
    stop('tip_sync',mode)
    os.replace(temp,head)
    directory = os.open(head.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    stop('tip_swapped',mode)


def binary_command(bit):
    check(bit in (0,1),'binary query')
    return CMD.pack(0,1)+EVENT.pack(bit,0,0,0,0)


def expand(code,runtime,scope):
    """All 255 positions of a tree of two zero-time queries to depth seven."""
    check(type(code) is bytes and len(code)==1 and code[0]<255,'one-byte code')
    state = origin(runtime,scope)
    for digit in bin(code[0]+1)[3:]:
        state,_ = consume(runtime,scope,state,binary_command(int(digit)))
    return state


def voter(folder,runtime,scope,action,params,pipe,mode,compact):
    """One isolated child for each call. It opens only its own local persistent state."""
    try:
        with lock(folder/'serialize'):
            head = folder/'head'
            # Never interpret a leftover temporary file as a vote.
            (folder/'staging').unlink(missing_ok=True)
            if action=='create':
                check(not head.exists(),'already initialized')
                tip = read_node(scope,origin(runtime,scope)).token[-32:]
                swap(head,bytes(1) if compact else tip,None)
            else:
                value = head.read_bytes()
                if compact:
                    state = expand(value,runtime,scope)
                    tip = read_node(scope,state).token[-32:]
                else:
                    tip = value
                check(len(tip)==32,'missing tip')
                if action=='advance':
                    old,op,claimed,reply = params
                    check(read_node(scope,old).token[-32:]==tip,'wrong parent')
                    child,expected = consume(runtime,scope,old,op)
                    check(child==claimed and expected==reply,'wrong proposed child or output')
                    tip = read_node(scope,child).token[-32:]
                    if compact:
                        check(old==state and value[0]<127,'not an extendible binary history')
                        bit = (binary_command(0),binary_command(1)).index(op)
                        value = bytes([2*value[0]+1+bit])
                    else:
                        value = tip
                    swap(head,value,mode)
                else:
                    check(action=='inspect','vote kind')
        pipe.send((True,tip))
    except (OSError,ValueError) as problem:
        pipe.send((False,type(problem).__name__))
    finally:
        pipe.close()


class VoteInterrupted(RuntimeError):
    pass


def witness(folder,runtime,scope,action='inspect',params=None,mode=None,compact=False):
    parent,child = CTX.Pipe(duplex=False)
    job = CTX.Process(target=voter,args=(folder,runtime,scope,action,params,child,mode,compact))
    job.start()
    child.close()
    job.join(30)
    with closing(parent):
        if job.exitcode!=0:
            if mode in PHASES and job.exitcode==70+PHASES.index(mode):
                raise VoteInterrupted(mode)
            raise RuntimeError('witness failed')
        ok,result = parent.recv()
    check(ok,'witness rejected')
    return result


class Stream:
    """One local stream, one staged command, one head. Never accepts a user database."""
    def __init__(self,folder,runtime,scope=DOMAIN,*,compact=False):
        self.root = Path(folder).resolve()
        check(self.root.parent.parent==D and self.root.parent.name.startswith('.lineage-'),
              'isolated laboratory only')
        self.primary,self.vote = self.root/'primary',self.root/'witness'
        self.main = self.primary/'active.sqlite'
        self.runtime,self.scope,self.compact = runtime,scope,compact
        check(type(scope) is bytes and len(scope)==16,'scope')

    def create(self):
        self.root.mkdir()
        for p in (self.primary,self.vote):
            p.mkdir()
            (p/'serialize').touch(exist_ok=False)
        old = origin(self.runtime,self.scope)
        self.main.touch(exist_ok=False)
        with self.db() as db:
            db.execute('CREATE TABLE stream (id INTEGER PRIMARY KEY CHECK(id=1), current BLOB NOT NULL, '
                       'proposal BLOB)')
            db.execute('INSERT INTO stream VALUES(1,?,NULL)',(old,))
        tip = witness(self.vote,self.runtime,self.scope,'create',compact=self.compact)
        check(read_node(self.scope,old).token[-32:]==tip,'different roots')
        return self

    @contextmanager
    def db(self):
        with closing(sqlite3.connect(self.main.as_uri()+'?mode=rw',uri=True,timeout=15,
                                     isolation_level=None)) as db:
            db.execute('PRAGMA synchronous=FULL')
            check(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete','journal')
            db.execute('BEGIN IMMEDIATE')
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _row(self):
        with self.db() as db:
            rows = db.execute('SELECT current,proposal FROM stream WHERE id=1').fetchall()
            check(len(rows)==1,'stream')
            return rows[0]

    def node(self,data):
        return read_node(self.scope,data)

    def _publish(self,base,pending,chosen,mode):
        with self.db() as db:
            changed = db.execute('UPDATE stream SET current=?,proposal=NULL '
                                 'WHERE id=1 AND current=? AND proposal=?',(chosen,base,pending)).rowcount
            check(changed==1,'stale primary')
            stop('publish_open',mode)
        stop('published',mode)

    def _check(self,recover=False,mode=None):
        old,op = self._row()
        node = self.node(old)
        self.runtime.validate(node.frame,node.rank[2])
        tip = witness(self.vote,self.runtime,self.scope,compact=self.compact)
        action = 'clean'
        if op is not None:
            check(recover,'unresolved proposal')
            # Never advance the witness during recovery. Only finish the exact
            # requested transition it has already validated, or discard it.
            if tip==node.token[-32:]:
                new,action = old,'discard'
            else:
                new,_ = consume(self.runtime,self.scope,old,op)
                check(self.node(new).token[-32:]==tip,'unrelated witness')
                action = 'complete'
            self._publish(old,op,new,mode)
            old = new
        check(tip==self.node(old).token[-32:],'history mismatch')
        return old,action

    def inspect(self):
        with lock(self.primary/'serialize'):
            old,_ = self._check()
            return self.node(old)

    def recover(self,mode=None):
        with lock(self.primary/'serialize'):
            raw,action = self._check(True,mode)
            return self.node(raw),action

    def apply(self,token,action,events=(),*,mode=None):
        op,receipt = encode(token,action,events)
        with lock(self.primary/'serialize'):
            old,_ = self._check()
            trusted = self.node(old)
            # Compare the caller token in the native HIA gate before computing a candidate.
            self.runtime.gate.invoke(trusted.token,token+op[:CMD.size])
            new,answer = consume(self.runtime,self.scope,old,op)
            candidate = self.node(new)
            check(receipt==candidate.last,'stale command')
            stop('computed',mode)
            with self.db() as db:
                changed = db.execute('UPDATE stream SET proposal=? '
                                     'WHERE id=1 AND current=? AND proposal IS NULL',(op,old)).rowcount
                check(changed==1,'stale prepare')
                stop('stage_open',mode)
            stop('staged',mode)
            tip = witness(self.vote,self.runtime,self.scope,'advance',(old,op,new,answer),mode,self.compact)
            check(tip==candidate.token[-32:],'independent execution differs')
            stop('voted',mode)
            self._publish(old,op,new,mode)
            return candidate,answer

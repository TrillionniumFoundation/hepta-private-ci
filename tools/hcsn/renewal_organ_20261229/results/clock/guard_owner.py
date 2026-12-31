"""Attach versioned terminal readers to the pinned owner without changing its checkpoint identity.
Single SQLite authority, local research only. Assumes a trusted database and a pinned code checkout.
"""
from pathlib import Path
import sqlite3
import numpy as np
from hcsn.clock_organ_owner_20261230.owner import ClockOwner
from hcsn.clock_organ_owner_20261230.codec import canonical,parse,sha
from hcsn.clock_organ_20261230.model import load_cells,weights,margin
from clock_guard import Stem,make,rule
from guard_check import SEAL2,integrate,MassLive
OWNER='221562eb2de129fc513cae91e96b9c840f1ee4aa'
ROOT='50e89500d0c1b33963646dd19b5f794614865ff4'
SCORE='abbb133eaa94b7e002d7f5db103b01cc42f52cb39ea64d7e06988a6622758432'
BLIND='29858291b5c8c81c3bb2baa77be884d9c4bbbed4c6c25b17625e0dfca301c783'
def check(ok,reason):
    if not ok:raise ValueError(reason)
def admission(score):
    check(type(score)is bytes and sha(score)==SCORE,'unregistered certificate')
    z=parse(score.decode())
    gate=z['gate']
    check(z['j']==2 and z['blind']==BLIND and z['proposal']==SEAL2 and gate['approved'] is True
          and gate['threshold']==240 and gate['prefix']==max(gate['gain'],gate['retain'])<=65536
          and gate['cost']['mode']=='full','gate failed')
def package(p,score):
    return tuple((p/name).read_bytes()for name in ('proposal2.json','guard_fast.npz','guard_slow.npz'))+(score,)
def decode(bundle):
    check(bundle is not None and len(bundle)==4,'missing bundle')
    raw,fast,slow,score=bundle
    admission(score)
    check(sha(raw)==SEAL2,'weight manifest')
    z=parse(raw.decode())
    check(z['contract']==rule()and z['j']==2,'contract')
    cells={}
    for (k,p),b in zip(load_cells().items(),[fast,slow]):
        check(sha(b)==z['models'][k]['sha256']and make(p).dumps()==b,'wrong weights')
        c=Stem.loads(b)
        check(c.core_id==p.core_id and c.parent==p.identity and c.identity==z['models'][k]['child'],'ancestry')
        cells[k]=c
    return cells,z['contract']
def runtime():
    import clock_guard,guard_check,mass_live,mass_asm
    return sha(canonical([sha(Path(p).read_bytes())for p in
         (__file__,clock_guard.__file__,guard_check.__file__,mass_live.__file__,mass_asm.__file__)]).encode())
def bound(reader,epoch,owner):
    return sha(canonical([reader,epoch,owner]).encode())
class GuardOwner(ClockOwner):
    """One instance per thread. Keep all session events on this API, including predictions."""
    def __init__(self,path,engine,create=False):
        super().__init__(path,create=create,protocol_commit=OWNER)
        self.engine=engine
        self.runtime_hash=runtime()
        self.tag=bound(self.runtime_hash,0,self._identity_sha)
        self.extra_cells=0
        self._target=None
        self._before=None
        try:
            with self.transaction():
                if create:self._setup()
                self._current()
        except BaseException:
            self.close()
            raise
    def _setup(self):
        for sql in (
          'CREATE TABLE policy_runtime(tag TEXT PRIMARY KEY)',
          'CREATE TABLE readers(id TEXT PRIMARY KEY, manifest BLOB, fast BLOB, slow BLOB, score BLOB)',
          'CREATE TABLE transitions(epoch INTEGER PRIMARY KEY,prev TEXT,reader TEXT REFERENCES readers(id),binding TEXT)',
          'CREATE TABLE active(id INTEGER PRIMARY KEY CHECK(id=1),epoch INTEGER REFERENCES transitions(epoch))',
          'CREATE TABLE pins(session TEXT PRIMARY KEY REFERENCES sessions(id),epoch INTEGER REFERENCES transitions(epoch))',
          'CREATE TABLE law(session TEXT PRIMARY KEY REFERENCES sessions(id),t INTEGER,raw BLOB,digest TEXT)',
          'CREATE TABLE results(session TEXT PRIMARY KEY REFERENCES sessions(id),body TEXT,digest TEXT)',
          "CREATE TRIGGER stable_epoch BEFORE UPDATE ON pins BEGIN SELECT RAISE(ABORT,'pinned version'); END",
          "CREATE TRIGGER stable_lease BEFORE DELETE ON pins BEGIN SELECT RAISE(ABORT,'pinned session'); END",
          'CREATE TRIGGER bind_reader AFTER INSERT ON sessions BEGIN INSERT INTO pins VALUES(NEW.id,(SELECT epoch FROM active WHERE id=1)); END'):
            self.db.execute(sql)
        self.db.execute('INSERT INTO policy_runtime VALUES(?)',(self.tag,))
        self.db.execute('INSERT INTO readers(id) VALUES(?)',(ROOT,))
        self.db.execute('INSERT INTO transitions VALUES(0,NULL,?,?)',(ROOT,bound(ROOT,0,self.tag)))
        self.db.execute('INSERT INTO active VALUES(1,0)')
    def _entry(self,epoch):
        row=self.db.execute('SELECT prev,reader,binding FROM transitions WHERE epoch=?',(epoch,)).fetchone()
        check(row is not None,'no epoch')
        prev,reader,binding=row
        check(reader in (ROOT,SEAL2) and binding==bound(reader,epoch,self.tag),'reader identity')
        if epoch:
            prev_row=self.db.execute('SELECT reader FROM transitions WHERE epoch=?',(epoch-1,)).fetchone()
            check(prev_row==(prev,)and prev!=reader,'transition history')
        else:check(reader==ROOT and prev is None,'origin')
        return reader
    def _current(self):
        check(self.db.execute('SELECT tag FROM policy_runtime').fetchall()==[(self.tag,)],'guard runtime')
        check(self.db.execute('SELECT identity_sha FROM metadata WHERE id=1').fetchone()==(self._identity_sha,),'core runtime')
        row=self.db.execute('SELECT epoch FROM active WHERE id=1').fetchone()
        check(row is not None and self.db.execute('SELECT count(*),max(epoch) FROM transitions').fetchone()==
              (row[0]+1,row[0]),'version frontier')
        return row[0],self._entry(row[0])
    def current(self):
        with self.transaction():
            epoch,reader=self._current()
            if reader!=ROOT:self._decode()
            return epoch,reader
    def _decode(self):
        return decode(self.db.execute('SELECT manifest,fast,slow,score FROM readers WHERE id=?',(SEAL2,)).fetchone())
    def _fault(self,phase):pass
    def switch(self,expected,bundle=None):
        """Exact generation compare-and-swap. None restores default for future sessions."""
        check(type(expected)is tuple and len(expected)==2 and type(expected[0])is int,'version pair')
        if bundle is not None:decode(bundle)
        reader=ROOT if bundle is None else SEAL2
        with self.transaction():
            old=self._current()
            check(expected==old and old[1]!=reader,'version conflict')
            if reader!=ROOT:
                self.db.execute('INSERT OR IGNORE INTO readers VALUES(?,?,?,?,?)',(reader,*bundle))
                self._decode()
            n=old[0]+1
            self.db.execute('INSERT INTO transitions VALUES(?,?,?,?)',(n,old[1],reader,bound(reader,n,self.tag)))
            check(self.db.execute('UPDATE active SET epoch=? WHERE id=1 AND epoch=?',(n,old[0])).rowcount==1,'conflict')
            self._fault('switch')
        return n,reader
    def create_session(self,name):
        from hcsn.clock_organ_20261230.model import ClockOrgan
        from hcsn.clock_organ_owner_20261230.codec import METHODS,snapshot,restore
        self._session_name(name)
        raw=canonical(snapshot(ClockOrgan(),self.identity,{k:0. for k in METHODS}))
        restore(parse(raw),self.identity)
        with self.transaction():
            now=self._current()
            if now[1]!=ROOT:self._decode()
            self.db.execute('INSERT INTO sessions VALUES(?,0,?,?)',(name,raw,sha(raw.encode())))
            check(now==self._pin(name),'pin unavailable')
        return self.snapshot(name)
    def pin(self,name):
        with self.transaction():return self._pin(name)
    def _pin(self,name):
        current=self._current()
        v=self.db.execute('SELECT epoch FROM pins WHERE session=?',(name,)).fetchone()
        check(v is not None and 0<=v[0]<=current[0],'missing pin')
        return v[0],self._entry(v[0])
    def _event(self,name,sequence,kind,inputs=None):
        check(self._target is None,'one request per connection')
        self._target=(name,sequence,kind)
        try:
            receipt=super()._event(name,sequence,kind,inputs)
            if kind=='terminal':receipt['action']=self.answer(name,receipt)
            return receipt
        finally:self._target=self._before=None
    def _load(self,name):
        info=super()._load(name)
        if self._target:
            rev,organ,_,_,digest=info
            epoch,reader=self._pin(name)
            if reader!=ROOT and self._target[1]==rev:
                check((organ.observations<96 or self._target[2]=='terminal'),'qualified range')
                if self._target[2]=='terminal':check(organ.observations in (32,96),'qualified horizon')
            self._before=(epoch,reader,organ.observations,dict(organ.states),
                          weights(organ.hcsn_gate.log_weights)[:2],digest)
        return info
    def _mass(self,name,n,epoch):
        q=self.db.execute('SELECT t,raw,digest FROM law WHERE session=?',(name,)).fetchone()
        if n==0:
            check(q is None,'mass exists')
            return MassLive(self.engine)
        check(q is not None and q[0]==n and q[1][0]==n and
              sha(canonical([name,epoch]).encode()+q[1])==q[2],'integer frontier')
        return MassLive.restore_trusted(q[1],self.engine)
    def _before_commit(self,kind,sequence):
        name,seq,event=self._target
        check((seq,event)==(sequence,kind),'event')
        epoch,reader,n,states,w,prev_hash=self._before
        raw,receipt=self.db.execute('SELECT input,receipt FROM events WHERE session=? AND seq=?',
                                    (name,sequence)).fetchone()
        payload=parse(receipt)['result']
        if reader!=ROOT:
            counter=self._mass(name,n,epoch)
            if kind=='observe':
                counter.feed(int(np.frombuffer(raw,dtype='<f8')[0]))
                data=counter.pack()
                self.db.execute('INSERT OR REPLACE INTO law VALUES(?,?,?,?)',
                     (name,n+1,data,sha(canonical([name,epoch]).encode()+data)))
        if kind=='terminal':
            old=float(payload['scores']['hcsn_mix']);y=1 if old>0 else -1
            body=dict(epoch=epoch,version=reader,session=name,previous=prev_hash,step=n,
                       parent=y,decision=y,event=sha(receipt.encode()),extra_forwards=0)
            if reader!=ROOT:
                cells,c=self._decode()
                act=[]
                for key,cell in cells.items():
                    out,state,_=cell.step(np.zeros(32),states[key])
                    self.extra_cells+=1
                    check(out[22]==margin(out) and state.cursor==n+1,'ACT')
                    actual=payload['complete_core_states'][key]
                    for field in ('boundary','ready','memory'):
                        check(np.array_equal(getattr(state,field),actual[field]),'state changed')
                    act.append(out[22:24])
                act=np.stack(act)
                check(float(w@act[:,0])==old,'mixture changed')
                body['mass']=sha(counter.pack())
                answer=integrate(old,act,counter,c)
                body.update(decision=answer['edited'],details=answer,extra_forwards=2)
            encoded=canonical(body)
            self.db.execute('INSERT INTO results VALUES(?,?,?)',(name,encoded,sha(encoded.encode())))
        self._fault(kind)
    def answer(self,name,receipt):
        with self.transaction():
            epoch,reader=self._pin(name)
            q=self.db.execute('SELECT body,digest FROM results WHERE session=?',(name,)).fetchone()
            check(q is not None and sha(q[0].encode())==q[1],'saved answer')
            z=parse(q[0])
            check((epoch,reader,name)==(z['epoch'],z['version'],z['session'])and
                  z['event']==sha(canonical(receipt).encode()),'receipt binding')
            return z

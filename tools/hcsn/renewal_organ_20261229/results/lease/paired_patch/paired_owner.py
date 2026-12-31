"""Atomic numerical-owner and patch transactions, isolated research database only."""
from contextlib import contextmanager
from hashlib import sha256
import os,json
import numpy as np
from tools.hcsn.leased_stem_20261230.owner import Owner
from lease_elapsed import canonical_elapsed
from paired_gate import BASE,canonical,changed,dump,key,sha,need,Rejected,learn,merge,decide
from async_native import coordinates

class _Joined(Owner):
    @contextmanager
    def transaction(self):
        # No inner operation catches exceptions. An exception aborts the outer write.
        if self.db.in_transaction:yield
        else:
            with super().transaction():yield

class Ledger:
    def __init__(self,path,h,port,cover,fault=None):
        self.base=_Joined(path,native=h)
        self.db=self.base.db;self.port=port;self.cover=cover;self.fault=fault
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS patch(id TEXT PRIMARY KEY,params TEXT NOT NULL,program TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS heads(cell TEXT,epoch INTEGER,head TEXT REFERENCES patch(id),
             record TEXT NOT NULL,proof TEXT NOT NULL,PRIMARY KEY(cell,epoch),
             FOREIGN KEY(cell,epoch) REFERENCES lineage(cell,epoch));
        CREATE TABLE IF NOT EXISTS locks(session TEXT PRIMARY KEY REFERENCES sessions(id),head TEXT REFERENCES patch(id),
             cursor INTEGER NOT NULL,payload INTEGER NOT NULL CHECK(payload BETWEEN 0 AND 3),stamp TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS paired(session TEXT,seq INTEGER,head TEXT REFERENCES patch(id),
             payload INTEGER NOT NULL,undo INTEGER NOT NULL,detected INTEGER NOT NULL,
             digest TEXT NOT NULL,PRIMARY KEY(session,seq),
             FOREIGN KEY(session,seq) REFERENCES events(session,seq));
        """)
    def close(self):self.base.close()
    def die(self,where):
        if self.fault==where:os._exit(72)
    def one(self,sql,*args):
        row=self.db.execute(sql,args).fetchone()
        if row is None:raise Rejected('record missing')
        return row
    def put(self,rows):
        sid=key(rows)
        self.port.get(rows)
        prog=self.port.stats[sid]['patchstep']['source']
        self.db.execute('INSERT OR IGNORE INTO patch VALUES(?,?,?)',(sid,dump(rows),prog))
        need(self.weights(sid)==rows,'put patch')
        return sid
    def weights(self,sid):
        raw,src=self.one('SELECT params,program FROM patch WHERE id=?',sid)
        a=canonical(json.loads(raw))
        need(key(a)==sid,'stored patch')
        self.port.get(a)
        need(src==self.port.stats[sid]['patchstep']['source'],'program')
        return a
    def head(self,cell,k):
        head,record,proof=self.one('SELECT head,record,proof FROM heads WHERE cell=? AND epoch=?',cell,k)
        need(sha([cell,k,head,record])==proof,'head record')
        return head
    def active(self,cell):
        a=self.base.active(cell)
        a['patch']=self.head(cell,a['epoch'])
        return a
    def note(self,cell,k,sid,body):
        r=dump(body)
        self.db.execute('INSERT INTO heads VALUES(?,?,?,?,?)',(cell,k,sid,r,sha([cell,k,sid,r])))
    def register(self,cell,m):
        with self.base.transaction():
            self.base.register(cell,'research',m)
            self.note(cell,0,self.put(BASE),dict(kind='rounded-Q8'))
    def lock(self,session,q):
        row,m,s=self.base._session(session)
        sid=self.head(row[0],row[1])
        stamp=sha([session,*row[:4],row[5],sid,q])
        self.db.execute('INSERT OR REPLACE INTO locks VALUES(?,?,?,?,?)',(session,sid,s.cursor,q,stamp))
    def load(self,session):
        row,m,s=self.base._session(session)
        sid,k,q,sig=self.one('SELECT head,cursor,payload,stamp FROM locks WHERE session=?',session)
        need(k==s.cursor and sid==self.head(row[0],row[1]) and
             sig==sha([session,*row[:4],row[5],sid,q]),'pair stamp')
        return row,s,self.weights(sid),q
    def snapshot(self,session):
        with self.base.transaction():
            row,s,w,q=self.load(session)
            return dict(model=row[2],sha=row[5],epoch=row[1],cursor=row[3],patch=key(w),q=q)
    def begin(self,cell,session):
        with self.base.transaction():
            self.base.begin(cell,session)
            self.lock(session,0)
    def divide(self,src,cell,child):
        with self.base.transaction():
            _,s,w,q=self.load(src)
            self.base.divide(src,cell,child,'branch')
            self.note(cell,0,key(w),dict(kind='split',source=src,at=s.cursor))
            self.lock(child,q)
    def pair(self,session,k):
        sid,q,token,i,h=self.one('SELECT head,payload,undo,detected,digest FROM paired WHERE session=? AND seq=?',session,k)
        x,r=self.one('SELECT input_sha,result FROM events WHERE session=? AND seq=?',session,k)
        need(h==sha([session,k,sid,x,r,q,token,i]),'event stamp')
        return sid,q,token,i
    def advance(self,session,k,x,elapsed=1.):
        # The retained inputs belong exclusively to the official Owner. The patch
        # sees only the committed model's provisional post-state and the old payload.
        dt=canonical_elapsed(elapsed)
        u=np.asarray(x)
        if u.shape!=(32,) or u.dtype.kind not in 'fiu' or u[1] not in (-1,0,1) or np.count_nonzero(u)!=int(u[1]!=0):
            raise Rejected('outside ternary profile')
        x=np.array(u,dtype='<f8',copy=True)
        with self.base.transaction():
            row,s,w,q=self.load(session);sid=key(w)
            result=self.base.step(session,k,x,elapsed=dt)
            self.die('core')
            if k==s.cursor:
                _,_,post=self.base._session(session)
                coords=coordinates(post)
                nxt,token,i=self.port.get(w)(coords,q)
                need(0<=nxt<=3 and (nxt,i)==decide(w,coords,q) and
                     self.port.get(w,'patchundo')(coords,nxt,token)==q,'native update')
                req,raw=self.one('SELECT input_sha,result FROM events WHERE session=? AND seq=?',session,k)
                digest=sha([session,k,sid,req,raw,nxt,token,i])
                self.db.execute('INSERT INTO paired VALUES(?,?,?,?,?,?,?)',(session,k,sid,nxt,token,i,digest))
                self.lock(session,nxt)
                self.die('patch')
            hs,nxt,_,i=self.pair(session,k)
            need(hs==sid,'pinned patch')
            receipt=dict(core=result,patch=sid,payload=nxt,detected=i)
        self.die('commit')
        return receipt
    def _install(self,cell,expected,proposal,reason,full):
        need(self.db.in_transaction,'paired transaction required')
        active=self.active(cell)
        if expected!=active:raise Rejected('stale base')
        if not full and active['role']!='branch':raise Rejected('sandbox only')
        prior=self.weights(active['patch'])
        if prior==proposal:raise Rejected('same version')
        checks=self.cover.require(prior,proposal,all_rows=full)
        sid=self.put(proposal)
        nxt=active['epoch']+1
        self.db.execute('UPDATE cells SET epoch=? WHERE id=?',(nxt,cell))
        self.db.execute('INSERT INTO lineage VALUES(?,?,?,?)',(cell,nxt,active['model'],'patch-only'))
        self.die('epoch')
        self.note(cell,nxt,sid,dict(kind='edit',parent=active['patch'],reason=reason,checks=checks))
        self.die('version')
        return self.active(cell),checks
    def feedback(self,session,epoch,seq,truth,ray):
        # Synthetic teacher arrives after a durable prediction. Never called from advance().
        with self.base.transaction():
            row,s,w,q=self.load(session)
            a=self.active(row[0])
            if seq+1!=s.cursor or row[1]!=epoch or a['epoch']!=epoch or a['patch']!=key(w):
                raise Rejected('delayed/stale feedback')
            if type(truth)!=int or truth not in (0,1,2):raise Rejected('feedback domain')
            sid,u,token,event=self.pair(session,seq)
            need(q==u and sid==key(w),'receipt')
            z=coordinates(s)
            prev=self.port.get(w,'patchundo')(z,q,token)
            fresh,report=learn(self.cover,w,z,prev,(q,event),truth,ray)
            y,_,hit=self.port.get(fresh)(z,prev)
            need([y,hit]==report['candidate'],'native correction')
            head,proof=self._install(row[0],a,fresh,dict(session=session,seq=seq,report=report),False)
        return head,report
    def join(self,dest,expected,sources,full=True):
        with self.base.transaction():
            base=self.head(dest,0)
            if self.active(dest)!=expected:raise Rejected('stale base')
            w=self.weights(expected['patch'])
            locks=[]
            for cell,pin in sources:
                if (self.active(cell)!=pin or pin['model']!=expected['model'] or self.head(cell,0)!=base):
                    raise Rejected('unmatched source')
                w=merge(self.weights(base),w,self.weights(pin['patch']))
                locks.append(pin)
            out=self._install(dest,expected,w,dict(kind='merge',pins=locks),full)
        self.die('version_commit')
        return out
    def reset(self,cell,expected,target_epoch):
        with self.base.transaction():
            if self.active(cell)!=expected:raise Rejected('stale rollback')
            sid=self.head(cell,target_epoch)
            self.weights(sid)
            # The same V2 model is paired to all header versions in this experiment.
            model,=self.one('SELECT model FROM lineage WHERE cell=? AND epoch=?',cell,target_epoch)
            k=self.base.rollback(cell,expected['epoch'],model)
            self.note(cell,k,sid,dict(kind='rollback',to_epoch=target_epoch))
            return self.active(cell)
    def replay(self,src,dst):
        with self.base.transaction():
            row,original,_,_=self.load(src)
            events=self.base._timeline(src,original.cursor)
            self.begin(row[0],dst)
            for k,x,dt,_ in events:self.advance(dst,k,x,dt)
            z=self.snapshot(dst)
            need(z['model']==row[2] and z['sha']==row[5],'replay exact core')
            return z

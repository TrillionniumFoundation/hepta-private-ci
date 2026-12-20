"""One durable process per replica. It cannot grant a service read by itself."""
from common import *
from fractions import Fraction
from collections import Counter
import sqlite3,os

def new():
    return dict(seq=0,base=0,key=ROOT,blocked=[],rows={},stats=[0]*7,conflict=False)

def delta(z,r,d):
    row_check(r)
    _,x,j=r
    n,s,t,*a=z['stats']
    a[2*j]+=d
    a[2*j+1]+=x*d
    z['stats']=[n+d,s+d*x,t+d*x*x,*a]

def head(z):
    # Integer sufficient statistics with one final nearest-even rounding.
    n,s,t,c0,z0,c1,z1=z['stats']
    need(n==len(z['rows'])==c0+c1,'mass')
    if not n:
        need(not any(z['stats']),'empty residual')
        return None
    u=t+2*Q*Q
    det=n*u-s*s
    csr=[(c0,z0),(c1,z1)]
    w=[round(Fraction(Q*Q*(n*v-s*c),det)) for c,v in csr]
    b=[round(Fraction(Q*(u*c-s*v),det)) for c,v in csr]
    h=dict(cell_id='cell:local-observation-qualification',input_width=1,action_width=2,
           weights_q24=w+[0,0],bias_q24=b+[0,0],abstain_threshold_q24=0)
    h['expected_head_digest']=identity.canonical_cell_head_digest_v1(h,EPOCH.encoder,EPOCH.generation)
    identity.verify_cell_head_identity(h,EPOCH.encoder,EPOCH.generation)
    return h

class Replica:
    def __init__(self,location):
        self.db=sqlite3.connect(location,isolation_level=None)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS journal(seq INTEGER PRIMARY KEY,frame TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS replica(id INTEGER PRIMARY KEY,epoch TEXT NOT NULL,state TEXT NOT NULL);
        ''')
        self.db.execute('INSERT OR IGNORE INTO replica VALUES(1,?,?)',(EPOCH_KEY,pack(new())))
        self.db.execute('BEGIN IMMEDIATE')
        self.status()
        self.db.commit()
    def load(self):
        epoch,state=self.db.execute('SELECT epoch,state FROM replica WHERE id=1').fetchone()
        need(epoch==EPOCH_KEY,'worker epoch')
        return json.loads(state)
    def put(self,z):
        self.db.execute('UPDATE replica SET state=? WHERE id=1',(pack(z),))
    def status(self):
        z=self.load()
        rebuilt=new()
        for r in z['rows'].values():
            need(r[0] not in z['blocked'],'withdrawn state')
            delta(rebuilt,r,1)
        need(rebuilt['stats']==z['stats'],'durable state differs from row rebuild')
        pending=self.db.execute('SELECT COUNT(*) FROM journal WHERE seq>?',(z['seq'],)).fetchone()[0]
        h=head(z)
        return dict(seq=z['seq'],base=z['base'],key=z['key'],n=len(z['rows']),
                    active=fingerprint(z['rows'],z['blocked']),denied=len(z['blocked']),
                    pending=pending,conflict=z['conflict'],head=h,outputs=outcomes(h),
                    journal=self.db.execute('SELECT COUNT(*) FROM journal').fetchone()[0])
    def stage(self,frames):
        self.db.execute('BEGIN IMMEDIATE')
        z=self.load()
        counts=Counter()
        for f in frames:
            i=f['seq']
            if z['conflict']:
                counts['quarantined']+=1
                continue
            if i<=z['base']:
                counts['superseded']+=1
                continue
            old=self.db.execute('SELECT frame FROM journal WHERE seq=?',(i,)).fetchone()
            if old:
                if old[0]!=pack(f):
                    counts['conflict']+=1
                    z['conflict']=True
                else:counts['duplicate']+=1
                continue
            self.db.execute('INSERT INTO journal VALUES(?,?)',(i,pack(f)))
            counts['new']+=1
        while not z['conflict']:
            raw=self.db.execute('SELECT frame FROM journal WHERE seq=?',(z['seq']+1,)).fetchone()
            if raw is None:break
            f=json.loads(raw[0])
            if f['prev']!=z['key'] or f['epoch']!=EPOCH_KEY:
                z['conflict']=True
                counts['conflict']+=1
                break
            if f['kind']=='add':
                key,r=f['key'],f['row']
                if key in z['rows'] or r[0] in z['blocked']:
                    z['conflict']=True
                    counts['conflict']+=1
                    break
                delta(z,r,1)
                z['rows'][key]=r
                counts['plus']+=1
            else:
                need(f['kind']=='revoke','event')
                key=f['grant']
                if key in z['blocked']:
                    z['conflict']=True
                    counts['conflict']+=1
                    break
                z['blocked'].append(key)
                for k,r in list(z['rows'].items()):
                    if r[0]==key:
                        delta(z,r,-1)
                        del z['rows'][k]
                        counts['minus']+=1
            z['seq']+=1
            z['key']=digest(f)
            counts['applied']+=1
        self.put(z)
        return dict(changes=dict(counts),next_seq=z['seq'])
    def rebuild(self,snap):
        # Snapshot is supplied over the one trusted local authority channel, not by a peer.
        self.db.execute('BEGIN IMMEDIATE')
        old=self.load()
        need(snap['epoch']==EPOCH_KEY and snap['seq']>=old['seq'],'rollback')
        need(set(old['blocked'])<=set(snap['blocked']),'lost tombstone')
        z=new()
        z.update(rows=snap['rows'],blocked=snap['blocked'],base=snap['seq'],seq=snap['seq'],key=snap['key'])
        for r in z['rows'].values():delta(z,r,1)
        need(fingerprint(z['rows'],z['blocked'])==snap['active'],'checkpoint content')
        self.db.execute('DELETE FROM journal')
        self.put(z)
        self.status()
        self.db.commit()
        return self.status()

def main(path):
    r=Replica(path)
    print(pack(dict(pid=os.getpid(),state=r.status())),flush=True)
    for line in sys.stdin:
        x=json.loads(line)
        op=x['op']
        if op=='prepare':result=r.stage(x['events'])
        elif op=='checkpoint':result=r.rebuild(x['snapshot'])
        elif op=='stop':
            need(not r.db.in_transaction,'missing commit')
            r.db.close()
            return
        elif op=='abort-before-commit':
            need(r.db.in_transaction,'expected outstanding transaction')
            os._exit(31)
        elif op in ('commit','lose-ack'):
            need(r.db.in_transaction,'expected outstanding transaction')
            r.db.commit()
            if op=='lose-ack':os._exit(32)
            result=r.status()
        elif op=='inspect':
            need(not r.db.in_transaction,'never release a prepared view')
            result=r.status()
        else:raise ValueError('command')
        print(pack(result),flush=True)

if __name__=='__main__':main(Path(sys.argv[1]))

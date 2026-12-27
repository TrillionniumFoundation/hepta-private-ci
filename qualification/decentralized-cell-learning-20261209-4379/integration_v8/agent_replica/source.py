"""Single writer. Only verified proposals become publications, only current cuts release."""
from common import *
from collections import Counter
from learning import Inadmissible
from run import Activity,FIRST,SECOND,Case,Permission
from engine import NETWORK,verify_source
import sqlite3

class Source:
    def __init__(self,folder):
        verify_source()
        self.host=Activity(folder/'capture.sqlite')
        self.rows={}
        self.ever=set()
        self.tombs=set()
        self.tip=ROOT
        self.seq=0
        self.frames=[]
        self.cut=self.host.store.current()
        self.cold=None
        self.events=Counter()
        self.db=sqlite3.connect(folder/'published.sqlite')
        self.db.executescript('''
          CREATE TABLE source(seq INTEGER PRIMARY KEY,frame TEXT NOT NULL);
          CREATE TABLE current(id INTEGER PRIMARY KEY,state TEXT NOT NULL);
        ''')
    def sync(self):
        rows={}
        with self.host.store.tx() as u:
            c=u.cut()
            for v in c.rows:
                if not v.verified:continue
                req=u._get('attempt',v.provider_attempt)['request']
                grant=u._get('input',req)['grant']
                key=digest(['scope',grant,EPOCH_KEY])
                r=[key,v.features[0],v.action_index]
                row_check(r)
                rows[v.decision]=r
            withdrawn={digest(['scope',key,EPOCH_KEY]) for key,rev in u._all('revoked') if rev}
        self.ever.update(v[0] for v in rows.values())
        tombs=withdrawn&self.ever
        need(self.tombs<=tombs,'lost withdrawal')
        changes=[dict(kind='revoke',grant=g) for g in sorted(tombs-self.tombs)]
        for k,r in self.rows.items():
            need((k in rows and rows[k]==r) or
                 (k not in rows and r[0] in tombs),'unexpected row mutation')
        for k,r in sorted(rows.items()):
            need(r[0] not in tombs,'inactive row')
            if k not in self.rows:changes.append(dict(kind='add',key=k,row=r))
        start=self.seq
        with self.db:
            for event in changes:
                self.seq+=1
                f=dict(seq=self.seq,prev=self.tip,epoch=EPOCH_KEY,**event)
                self.db.execute('INSERT INTO source VALUES(?,?)',(self.seq,pack(f)))
                self.tip=digest(f)
                self.frames.append(f)
            self.rows=rows
            self.tombs=tombs
            self.cut=c
            self.cold=fit(c,EPOCH,identity,verified=True)['head'] if rows else None
            need(self.host.cell.head==self.cold,'authority direct edit diverged')
            self.db.execute('INSERT OR REPLACE INTO current VALUES(1,?)',
                            (pack(dict(seq=self.seq,key=self.tip,frontier=c.frontier,
                                       active=fingerprint(rows,tombs))),))
        return self.frames[start:]
    async def batch(self,cases):
        result=await self.host.batch(cases)
        self.events.update(result['hooks'])
        return self.sync()
    def checkpoint(self):
        return self.host.store.apply_current(self.cut,lambda c:dict(
            seq=self.seq,key=self.tip,epoch=EPOCH_KEY,rows=self.rows,blocked=sorted(self.tombs),
            active=fingerprint(self.rows,self.tombs)))
    def check(self,candidate,connected=True):
        # Only this local gateway can authorize service. The check is serialized with
        # changes to the owner store. It does not export the model to an end user.
        if not connected:return 'offline'
        def issue(cut):
            mark=json.loads(self.db.execute('SELECT state FROM current WHERE id=1').fetchone()[0])
            if mark['frontier']!=cut.frontier:return 'unpublished'
            if candidate['conflict']:return 'quarantined'
            if candidate['pending']:return 'gap'
            if (candidate['seq'],candidate['key'])!=(mark['seq'],mark['key']):return 'behind'
            if candidate['active']!=mark['active']:return 'membership'
            if candidate['head']!=self.cold or candidate['outputs']!=outcomes(self.cold):return 'model'
            return 'ready' if self.cold else 'empty'
        try:return self.host.store.apply_current(self.cut,issue)
        except Inadmissible:return 'unpublished'
    def durable(self):
        values=[json.loads(z) for z, in self.db.execute('SELECT frame FROM source ORDER BY seq')]
        need(values==self.frames,'publication storage')
        return len(values)


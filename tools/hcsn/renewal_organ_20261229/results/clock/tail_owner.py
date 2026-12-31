"""Install a third terminal field on a trusted GuardOwner database. Single authority, no external actions."""
from pathlib import Path
from guard_owner import GuardOwner,ROOT,SEAL2,bound,check,parse,canonical,sha
from clock_tail import generate,count,terminal
SEAL3='34aa74876e4bc8ab6e509e35d8c91562c06621b14dd91294eaf993f6d8ea9a21'
SCORE3='3c8045b166af042898104c587faec5a2695a6d20a3f1e5387e40e93b3592db05'
BLIND3='409b29b5eccdfb2a83df3a64c81ca8f90deac5215ff50277e6e92983a92fa5c1'
def register(field,score):
    check(type(field)is bytes and type(score)is bytes and sha(field)==SEAL3 and sha(score)==SCORE3,'unregistered')
    z=parse(score.decode())
    gate=z['gate']
    check(z['j']==3 and z['proposal']==SEAL3 and z['blind']==BLIND3 and z['all']['guard2']['net']==0
          and z['all']['conditional']['net']==z['all']['conditional']['hit']-z['all']['guard2']['hit']
          and gate['approved']is True and gate['threshold']==480 and gate['prefix']==max(gate['gain'],gate['retain'])
          and gate['prefix']<=65536 and gate['cost']['mode']=='full','qualification')
    q=parse(field.decode())
    check(q['parent']==SEAL2 and q==generate(),'parent or threshold drift')
    return {int(k):tuple(v)for k,v in q['minority_thresholds'].items()}

class TailOwner(GuardOwner):
    """Old pinned sessions stay on v1/v2. No event or forecast is replayed during switch."""
    def __init__(self,path,engine,create=False):
        self.reader_code=sha(Path(__file__).read_bytes())
        self.cached=None
        super().__init__(path,engine,create=create)
        try:
            with self.transaction():
                self.db.execute('CREATE TABLE IF NOT EXISTS conditional_field(id TEXT PRIMARY KEY,field BLOB,score BLOB,code TEXT)')
                if self.db.execute('SELECT 1 FROM transitions WHERE reader=? LIMIT 1',(SEAL3,)).fetchone():
                    self._thresholds()
        except BaseException:
            self.close()
            raise
    def _thresholds(self):
        row=self.db.execute('SELECT field,score,code FROM conditional_field WHERE id=?',(SEAL3,)).fetchone()
        check(row is not None and row[2]==self.reader_code,'third reader')
        if self.cached is not None and row==self.cached[0]:return self.cached[1]
        bank=register(row[0],row[1])
        self.cached=(row,bank)
        return bank
    def _entry(self,epoch):
        row=self.db.execute('SELECT prev,reader,binding FROM transitions WHERE epoch=?',(epoch,)).fetchone()
        check(row is not None,'frontier missing')
        if row[1]!=SEAL3:
            check(row[0]!=SEAL3 or row[1]==SEAL2,'skipped guard')
            return super()._entry(epoch)
        check(row==(SEAL2,SEAL3,bound(SEAL3,epoch,self.tag)) and epoch>=2,'third generation')
        check(super()._entry(epoch-1)==SEAL2,'parent missing')
        self._thresholds()
        return SEAL3
    def switch(self,expected,bundle=None):
        check(type(expected)is tuple and len(expected)==2 and expected[1]!=SEAL3,'withdraw third field first')
        if bundle is not None:check(len(bundle)==4,'second version package')
        return super().switch(expected,bundle)
    def promote(self,expected,package=None):
        check(type(expected)is tuple and len(expected)==2 and type(expected[0])is int,'version')
        if package is None:previous,destination=SEAL3,SEAL2
        else:
            check(type(package)is tuple and len(package)==2,'bundle')
            register(*package)
            previous,destination=SEAL2,SEAL3
        with self.transaction():
            old=self._current()
            check(old==expected and old[1]==previous,'version conflict')
            self._decode()
            if package is not None:
                self.db.execute('INSERT OR IGNORE INTO readers(id) VALUES(?)',(SEAL3,))
                self.db.execute('INSERT OR IGNORE INTO conditional_field VALUES(?,?,?,?)',
                                (SEAL3,*package,self.reader_code))
                self._thresholds()
            n=old[0]+1
            self.db.execute('INSERT INTO transitions VALUES(?,?,?,?)',
                            (n,previous,destination,bound(destination,n,self.tag)))
            check(self.db.execute('UPDATE active SET epoch=? WHERE id=1 AND epoch=?',(n,old[0])).rowcount==1,'conflict')
            check(self._current()==(n,destination),'publish')
            self._fault('promote')
        return (n,destination)
    def _before_commit(self,kind,sequence):
        super()._before_commit(kind,sequence)
        epoch,reader,n,*_=self._before
        if kind!='terminal'or reader!=SEAL3:return
        name=self._target[0]
        z,h=self.db.execute('SELECT body,digest FROM results WHERE session=?',(name,)).fetchone()
        check(sha(z.encode())==h,'base response')
        a=parse(z)
        counter=self._mass(name,n,epoch)
        check(a['mass']==sha(counter.pack()) and a['version']==reader and a['epoch']==epoch,'pre-query identity')
        p,m=counter.weights()
        base=a['decision']
        check(base==a['details']['edited'],'intermediate')
        fee=int(a['details']['fee'])
        action=terminal(base,fee,p,m,n,self._thresholds(),self.engine)
        a.update(guard2=base,decision=action,count=count(n,p,m),gate=SEAL3,score=SCORE3)
        raw=canonical(a)
        check(self.db.execute('UPDATE results SET body=?,digest=? WHERE session=? AND digest=?',
            (raw,sha(raw.encode()),name,h)).rowcount==1,'third response')
        self._fault('overlay')

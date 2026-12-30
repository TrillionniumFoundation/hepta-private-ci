"""State service A. Preserve hia_recovery's operation and SQLite commit boundary."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time
from chain import Refusal,PRIOR,make,pack,require,sha,tip,verify


def checked(origin):
    manifest = (origin/'MANIFEST.json').read_bytes()
    require(sha(manifest)==PRIOR,'recovery_manifest')
    for name,pin in json.loads(manifest)['hashes'].items():
        require(sha((origin/name).read_bytes())==pin,'recovery_drift')


def stage(base,original):
    checked(original)
    local = base/'engine/hia_recovery'
    local.mkdir(parents=True)
    for name in ['MANIFEST.json']+list(json.loads((original/'MANIFEST.json').read_bytes())['hashes']):
        shutil.copyfile(original/name,local/name)
    checked(local)
    top = local/'private-schedule/engine'
    top.mkdir(parents=True)
    for name,pin in json.loads((local/'DEPENDENCIES.json').read_bytes()).items():
        raw = (original.parent/name).read_bytes()
        require(sha(raw)==pin,'source_drift')
        (top/name).parent.mkdir(parents=True,exist_ok=True)
        (top/name).write_bytes(raw)


@contextmanager
def transaction(journal,home,immediate):
    with journal.db(home) as c:
        c.execute('BEGIN IMMEDIATE' if immediate else 'BEGIN')
        try:
            yield c
            c.execute('COMMIT')
        except BaseException:
            if c.in_transaction:
                c.execute('ROLLBACK')
            raise


class State:
    def __init__(self,base):
        source = base/'engine/hia_recovery'
        checked(source)
        sys.path.insert(0,str(source))
        import journal,package,runtime
        for mod in (journal,package,runtime):
            require(Path(mod.__file__).resolve().parent==source,'origin')
        self.modules = package.load(source/'private-schedule')
        self.journal,self.package,self.Plan = journal,package,runtime.Plan
        self.home = base/'session'

    def history(self,c):
        chain = []
        for number,closed,raw in c.execute('SELECT i,closed,head FROM local ORDER BY i'):
            h = json.loads(raw)
            require(pack(h)==raw and number==len(chain) and closed in (0,1),'row')
            chain.append(make(chain[-1] if chain else None,h,bool(closed)))
        require(chain and self.journal.current(c)==chain[-1]['head'],'local_anchor')
        return chain

    def snapshot(self,p):
        head,data = self.journal.fetch(self.home,p)
        with transaction(self.journal,self.home,False) as c:
            chain = self.history(c)
        require(pack(head)==pack(chain[-1]['head']),'read_race')
        result = dict(chain=chain)
        if not chain[-1]['revoked'] and head['tick']==p.total:
            result['ids'] = p.output(data['reverse'])['ids']
        return result

    def enroll(self,p):
        p.create(self.home)
        with transaction(self.journal,self.home,True) as c:
            c.execute('CREATE TABLE local(i INTEGER PRIMARY KEY, closed INTEGER NOT NULL, '
                      'head BLOB NOT NULL)')
            c.execute('INSERT INTO local SELECT 0,0,anchor FROM latest')
            c.execute('''CREATE TRIGGER stop_closed BEFORE UPDATE OF anchor ON latest
                         WHEN EXISTS (SELECT 1 FROM local WHERE closed=1)
                         BEGIN SELECT RAISE(ABORT,'revoked'); END''')
            c.execute('''CREATE TRIGGER remember AFTER UPDATE OF anchor ON latest
                         BEGIN INSERT INTO local
                         VALUES((SELECT max(i)+1 FROM local),0,new.anchor); END''')
        return self.snapshot(p)

    @staticmethod
    def same(chain,ticket):
        require(pack(tip(chain))==pack(ticket),'stale_local')
        require(not chain[-1]['revoked'],'revoked')

    def hook(self,q,event):
        key = 'a_'+event
        if key in ('a_before_commit','a_after_commit') and q.get('cut')==key:
            os._exit(71 if event=='before_commit' else 72)
        if event=='candidate_ready' and 'barrier' in q:
            flag = q['barrier']
            require(flag in ('left','right'),'side')
            root = self.home.parent
            (root/flag).touch(exist_ok=False)
            until = time.monotonic()+20
            while not (root/('left' if flag=='right' else 'right')).exists():
                require(time.monotonic()<until,'race_timeout')
                time.sleep(0.01)

    def close(self,q):
        with transaction(self.journal,self.home,True) as c:
            chain = self.history(c)
            self.same(chain,q['expected'])
            c.execute('INSERT INTO local SELECT ?,1,anchor FROM latest',(len(chain),))
            self.hook(q,'before_commit')
        self.hook(q,'after_commit')

    def rebuild(self,p,q,old,record):
        # Compute in an isolated replica first. A witness supplies no scores or registers.
        with tempfile.TemporaryDirectory(dir=self.home.parent,prefix='replay-') as tmp:
            copy = Path(tmp)/'session'
            shutil.copytree(self.home,copy)
            end = record['head']['tick']
            out = p.advance(copy,self.journal.token(old),p.binding['plan'],old['tick'],end)
            recovered,data = self.journal.fetch(copy,p)
            require(pack(recovered)==pack(record['head']),'replay_digest')
            restored = self.journal.publish(self.home,p,old,end,data['registers'],data['reverse'],
                                              hook=lambda event:self.hook(q,event))
            require(pack(restored)==pack(recovered),'publish_digest')
        return out['calls']

    def work(self,q):
        p = self.Plan(self.modules,q['task'],q['text'],q['generation'])
        op = q['op']
        if op=='reference':
            b = p.engine.Batch()
            run, = b.run([(p.n,p.hits)])
            return dict(ids=list(run.ids()),n=p.n,total=p.total)
        if op=='enroll':
            return self.enroll(p)
        snapshot = self.snapshot(p)
        if op=='read':
            return snapshot
        chain = snapshot['chain']
        self.same(chain,q['expected'])
        old = chain[-1]['head']
        calls = [0,0]
        if op=='advance':
            out = p.advance(self.home,self.journal.token(old),p.binding['plan'],old['tick'],
                            q['stop'],q.get('budget'),hook=lambda event:self.hook(q,event))
            calls = out['calls']
        elif op=='revoke':
            self.close(q)
        elif op=='replay':
            record = q['record']
            verify(chain[-1],record)
            if record['revoked']:
                self.close(q)
            else:
                calls = self.rebuild(p,q,old,record)
        else:
            raise Refusal('unknown')
        updated = self.snapshot(p)['chain']
        require(len(updated)==len(chain)+1,'publication_race')
        return dict(record=updated[-1],calls=calls)

    def handle(self,q):
        try:
            return self.work(q)
        except self.package.Refused as exc:
            raise Refusal(exc.code) from None
        except sqlite3.IntegrityError as exc:
            if str(exc)=='revoked':
                raise Refusal('revoked') from None
            raise

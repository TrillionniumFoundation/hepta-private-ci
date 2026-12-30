"""Local SQL and protocol tests. No display, UI automation, accounts, or external applications."""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from calendar_form.contract import SCHEMA, canonical, decode, envelope, load, require,validate
from calendar_form.store import Port,Store,frame
from calendar_form.verify import audit,exercise

SOURCES = ('__init__.py','run.py','desktop.py','store.py','contract.py','verify.py','check.py','FIXTURE.json')


def packet(kind,operation,**kwargs):
    return envelope(task=kind+'_'+operation,status='draft',draft=dict(object=kind,action=operation,**kwargs))


def fixture():
    a = packet('alarm','set',title='叫醒测试',date='2027-02-01',time='07:00',start_utc='2027-01-31T23:00:00Z',timezone='UTC+08:00')
    def event(at,until):
        return packet('calendar','set',title='Fixture',timezone='UTC',date='2027-02-01',
                      time=at,end_time=until,start_utc='2027-02-01T'+at+':00Z',
                      end_utc='2027-02-01T'+until+':00Z',duration_minutes=60)
    return envelope(schema=SCHEMA,requests=[
        a,event('09:00','10:00'),event('09:30','10:30'),event('10:00','11:00'),
        packet('calendar','query',title='Fixture',timezone='UTC',date='2027-02-01'),
        packet('alarm','query',timezone='UTC',date='2027-01-31',time='23:00',start_utc='2027-01-31T23:00:00Z'),
        packet('calendar','remove',title='Fixture'),
        packet('calendar','remove',id='C2'),
        packet('alarm','remove',id='A1'),
        packet('calendar','query',id='C2'),
        packet('alarm','remove',id='A1'),
        packet('calendar','query',timezone='UTC+08:00',time='18:00')])


class ModelIO:
    """Headless port adapter. Never count this as a desktop measurement."""
    def __init__(self,db):
        self.port = Port(db)

    def submit(self,seq,rev,item,truncate=False,lose_ack=False):
        self.last = self.port.authorize(seq,rev,item)
        result = self.port.accept(self.last[:-1] if truncate else self.last)
        return None if lose_ack else result

    def filter(self,key):
        kind = dict(F5='all',F6='alarm',F7='calendar')[key]
        return kind,[r for r in self.port.store.current() if kind=='all' or r['object']==kind]

    def replay(self):
        return self.port.accept(self.last)


def run_items(items):
    with TemporaryDirectory(prefix='sql-test-') as folder:
        path = Path(folder)/'case.sqlite'
        db = Store(path)
        try:
            report = exercise(items,ModelIO(db),path)
            require(audit(path)==((report['revision'],0),[]))
            require(not db.history)
            return report
        finally:
            db.close()


def negative():
    root = fixture()
    malformed = [b'{"schema":1,"schema":1}',b'{"x":NaN}',b'\xff',b'{}',b'[]',b' '*65537]
    for patch in ({'schema':'bad'},{'authority':'invalid'},{'executed':True},{'extra':1},
                  {'requests':[]},{'requests':root['requests']*3},{'requests':root['requests'][4:]}):
        malformed.append(canonical(dict(root,**patch)))
    for patch in ({'task':'alarm_remove'},{'status':'review'},{'authority':'invalid'},
                  {'executed':0},{'extra':None},{'draft':None}):
        v = deepcopy(root)
        v['requests'][0].update(patch)
        malformed.append(canonical(v))
    for i,patch in ((0,dict(title='')), (0,dict(title='x\n')), (0,dict(title='星'*33)),
                    (0,dict(timezone='UTC+15:00')), (0,dict(timezone='../../outside')),
                    (0,dict(time='07:01')), (0,dict(time='25:61')), (0,dict(date='2027-02-29')),
                    (0,dict(delay_minutes=False)), (0,dict(command='untrusted')), (0,dict(id='A9')),
                    (0,dict(duration_minutes=30)), (1,dict(duration_minutes=True)), (1,dict(end_time='09:59')),
                    (1,dict(end_utc='2027-02-01T09:15:00Z')), (7,dict(id='A1')), (7,dict(id='C0001')),
                    (4,dict(end_time='14:30'))):
        v = deepcopy(root)
        v['requests'][i]['draft'].update(patch)
        malformed.append(canonical(v))
    malformed.append(canonical(dict(root,requests=[root['requests'][0],packet('alarm','remove')])))
    for b in malformed:
        try:
            load(b)
        except (ValueError,OverflowError,RecursionError):
            continue
        raise AssertionError('unexpected manifest acceptance')
    return len(malformed)


def failure_checks():
    with TemporaryDirectory(prefix='drift-test-') as folder:
        path = Path(folder)/'case.sqlite'
        try:
            audit(path)
        except sqlite3.OperationalError:
            require(not path.exists())
        else:
            raise AssertionError('read-only check created a database')
        store = Store(path)
        try:
            a,b = fixture()['requests'][:2]
            port = Port(store)
            # Valid content from a different request must not reuse the allowance.
            real = port.authorize(1,0,a)
            require(port.accept(frame(1,0,b))==('rejected',[]))
            require(port.accept(real)==('rejected',[]))
            require(audit(path)==((0,0),[]))
            frame2 = port.authorize(2,0,a)
            require(port.accept(frame2)[0]=='added')
            require(store.submit(b,0)[0]=='stale_revision')
            require(store.undo(0)[0]=='stale_revision')
            original = audit(path)
            with store.conn:
                store.conn.execute('UPDATE records SET title=?',('unrelated edit',))
            drift = audit(path)
            require(original!=drift and store.undo(1)[0]=='drift' and audit(path)==drift)
            with store.conn:
                store.conn.execute('UPDATE records SET title=?',(a['draft']['title'],))
            require(store.undo(1)==('undone',[]) and audit(path)==((2,0),[]))
        finally:
            store.close()
    return dict(no_file_creation=True,wrong_frame_rejected=True,spent_frame_rejected=True,
                stale_checks=2,unrelated_change_preserved=True)


def run():
    raw = (HERE/'FIXTURE.json').read_bytes()
    require(decode(raw)==fixture())
    items = load(raw)
    main = run_items(items)
    outcomes = [r['outcome'] for r in main['observations']]
    require(outcomes==['added','added','conflict','added','listed','listed','ambiguous','removed',
                       'removed','listed','not_found','listed'])
    require(main['observations'][4]['visible_ids']==['C2','C3'])
    require(main['observations'][5]['visible_ids']==['A1'])
    require(main['observations'][11]['visible_ids']==['C3'])
    n = 0
    for i,j,k in product((0,1,4,7,8),repeat=3):
        batch = [items[0],items[i],items[j],items[k]]
        result = run_items(batch)
        require(result['empty_at_end'] and result['verified_compensations']==1)
        n+=1
    return envelope(external_actions=0,desktop_measured=False,backend='local SQL and protocol only',
                    source_sha256={f:sha256((HERE/f).read_bytes()).hexdigest() for f in SOURCES},
                    invalid_manifests=negative(),failure_checks=failure_checks(),short_sequences=n,
                    fixture=main)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False))

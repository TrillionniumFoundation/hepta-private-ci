"""Portable CPU tests. Only synthetic inputs and expected numeric receipts."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from carry import Cell,initialize
from portable import Machine,base,digest,require,file_sha,LIVE,ASSETS

REFERENCE='48ee62c51f93bd9e1aa7bd17dfb58bd54364989ec29bfd7fc0dcfc19c2971a83'


def sequence():
    for i in range(4):
        for j in range(80):
            k=(j*37+i*11)%80
            for z in range(3):
                s=(z+j)%3
                v=(k*7+((k%4)*s)+(1+s if i==1 else 0))%16
                yield s,k,'delete' if i==2 else 'put',None if i==2 else v
    yield from [(0,0,'delete',None),(1,0,'put',5),(0,0,'undo',None),(1,0,'undo',None),
                (0,0,'put',11),(0,0,'undo',None),(0,0,'delete',None),(0,0,'put',10)]


def physical():
    reference=ROOT/'REFERENCE.json'
    require(file_sha(reference)==REFERENCE,'receipt')
    r=json.loads(reference.read_bytes())
    m=Machine()
    results=[]
    stages=r['stages']
    trace=sha256()
    def verify():
        ref=stages[str(m.version)]
        raw=m.prove().astype('u1')
        observed=dict(slot_values=digest(raw),weight=digest(m.drive),time=digest(m.time),
                      rows=digest(m.drive[LIVE]),integers=digest(m.rows))
        require(all(ref[k]==v for k,v in observed.items()),'Q40, F32 or slot mismatch')
        item=dict(revision=m.version,q40=observed['integers'],rows=observed['rows'])
        event,heads=m.events(base.DEMO)
        require(event['active']==ref['model'] and event['tensors']==208 and
                event['interior']==r['source'],'physical checkpoint')
        item['model']=event['active']
        if 'events' in ref:
            saved=ref['events']
            exact={k:event[k]==saved[k] for k in ('hidden','terminal','heads')}
            err=max(float(abs(v-np.asarray(saved['values'][k])).max()) for k,v in heads.items())
            require(err<=1.e-4,'seven-head event readout changed')
            out,report=m.intent(r['examples'])
            require(report['features']==ref['intent']['features'] and
                    report['choices']==ref['intent']['choices'],'intent decisions')
            item.update(event_identical=exact,event_peak=err,intent_identical=report==ref['intent'],
                        intent_choices=report['choices'],statuses=[z['status'] for z in out['results']])
        results.append(item)
    verify()
    for rev,(s,k,op,v) in enumerate(sequence(),1):
        transition=m.update(s,k,op,v,rev-1)
        values=m.read([k])[0]
        trace.update(np.array([rev,s,k,*transition,*values],dtype='<i8').tobytes())
        if str(rev) in stages:
            verify()
    require(m.version==968 and len(results)==8 and trace.hexdigest()==r['transitions'],'full transition trace')
    return dict(stages=results,operations=m.version,trace=trace.hexdigest(),original_core=r['hia'])


def refuse(fn):
    try:
        fn()
    except (OSError,ValueError,sqlite3.Error) as exc:
        return type(exc).__name__
    raise AssertionError('unexpected acceptance')


def sessions(tmp):
    a=tmp/'live.sqlite'
    other=tmp/'fork.sqlite'
    snap=tmp/'copy.bin'
    denied={}
    def cli(path,*args):
        ret=subprocess.run([sys.executable,'-I','-B',str(ROOT/'carry.py'),'--state',str(path),
                            *map(str,args)],cwd=tmp,text=True,capture_output=True,timeout=90)
        require(ret.returncode==0,ret.stderr)
        return json.loads(ret.stdout)
    require(cli(a,'init')['revision']==0,'new cell')
    require(cli(a,'put',0,21,5,'--expect',0)['value']==5,'first')
    with Cell(a) as one,Cell(a) as two:
        require(one.status()['revision']==two.status()['revision']==1,'shared state')
        require(one.put(1,21,7,1)['status']=='conflict','conflict')
        denied['stale']=refuse(lambda:two.put(2,21,5,1))
        require(two.undo(0,21,2)['value']==7,'independent undo')
        saved=one.backup(snap)
        denied['duplicate_backup']=refuse(lambda:one.backup(snap))
        denied['range']=refuse(lambda:one.put(3,21,4,3))
        denied['invalid_key']=refuse(lambda:one.get(-1))
        denied['invalid_symbol']=refuse(lambda:two.put(1,21,16,3))
        denied['bool']=refuse(lambda:one.put(True,21,2,3))
        denied['empty_delete']=refuse(lambda:one.delete(0,21,3))
        denied['unchanged']=refuse(lambda:two.put(1,21,7,3))
        denied['wrong_undo']=refuse(lambda:two.undo(1,20,3))
        original=one.machine.frame
        def failure():
            raise OSError('simulated snapshot creation failure')
        one.machine.frame=failure
        denied['failed_transaction']=refuse(lambda:one.put(2,21,4,3))
        one.machine.frame=original
        require(one.status()['revision']==two.status()['revision']==3 and
                one.get(21)['sources']==[None,7,None],'rollback')
    require(cli(a,'delete',1,21,'--expect',3)['status']=='empty','delete')
    require(cli(a,'undo',1,21,'--expect',4)['value']==7,'reopen before undo')
    require(cli(a,'put',2,21,7,'--expect',5)['value']==7,'agree')
    body=cli(a,'get',21)
    require(body['sources']==[None,7,7] and body['revision']==6,'live values')
    # Terminate the writer after UPDATE but before COMMIT in this private copy.
    crash=subprocess.run([sys.executable,'-I','-B','-c',
        'import os,sqlite3,sys; db=sqlite3.connect(sys.argv[1]);db.execute("BEGIN IMMEDIATE");'
        'db.execute("UPDATE cell SET rev=99 WHERE id=1");os._exit(31)',str(a)],cwd=tmp)
    require(crash.returncode==31 and cli(a,'get',21)==body,'aborted transaction recovery')
    denied['exists']=refuse(lambda:initialize(a))
    denied['incorrect_digest']=refuse(lambda:initialize(other,snap,'0'*64))
    damaged=tmp/'damaged.bin'
    raw=bytearray(snap.read_bytes())
    raw[510]^=1
    damaged.write_bytes(raw)
    denied['invalid_frame']=refuse(lambda:initialize(other,damaged,file_sha(damaged)))
    require(not other.exists(),'failed restore created target')
    restored=cli(other,'restore',snap,'--sha256',saved['sha256'])
    require(restored['revision']==3 and cli(other,'get',21)['sources']==[None,7,None],'restore')
    require(cli(other,'undo',1,21,'--expect',3)['status']=='empty','restored undo')
    require(cli(a,'get',21)==body,'fork isolation')
    with sqlite3.connect(other) as db:
        db.execute('UPDATE cell SET body=? WHERE id=1',(damaged.read_bytes(),))
    db.close()
    denied['corrupt_session']=refuse(lambda:Cell(other))
    return dict(backup=saved,final_revision=body['revision'],isolated_restore=restored['revision'],
                abrupt_exit_recovered=True,db_bytes=a.stat().st_size,negative=denied)


def main():
    t=perf_counter()
    with TemporaryDirectory() as tmp:
        evidence=sessions(Path(tmp))
    report=physical()
    return dict(assets=len(ASSETS),numpy=np.__version__,python=sys.version.split()[0],
                physical=report,sessions=evidence,elapsed=perf_counter()-t)


if __name__=='__main__':
    print(json.dumps(main(),indent=2,allow_nan=False))

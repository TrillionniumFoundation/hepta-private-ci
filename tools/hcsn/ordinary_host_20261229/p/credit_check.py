"""Independent six-link and witness reconstruction from actual test event digests."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import subprocess
import sys
import struct
from run import HERE,ACTOR
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location("int02_ordinary_pair",HERE.parent/'o/check.py')
previous=module_from_spec(spec)
spec.loader.exec_module(previous)
import ordinary_check as audit

def obj(k):return json.loads((HERE/k).read_bytes())

def chain(rows):
    def seal(raw):return raw+sha256(raw).digest()
    assert len(rows)==2
    frontier=bytes(32)
    witness=seal(b'HEPTLW01'+sha256(b'native-ledger-binding').digest())
    events=[row[k] for row in rows for k in ('decision','outcome')]+[row['credit'] for row in rows]
    assert len(set(events))==6
    for i,text in enumerate(events,1):
        if i>4:assert rows[i-5]['parent']==frontier.hex()
        seq=struct.pack('>Q',i)
        frontier=sha256(b'hepta.learning-ledger.chain.v1'+frontier+seq+bytes.fromhex(text)).digest()
        if i>4:assert rows[i-5]['head']==frontier.hex()
        witness+=seal(seq+b'\xff'*8+bytes(8)+frontier)
    assert len(witness)==600
    return frontier.hex(),sha256(witness).hexdigest()

def check_rows(r,targets,utility,support):
    t=r['trial']
    v=t['cold']
    assert set(v)=={'rows','frontier','ledger','witness'} and len(v['rows'])==2
    for k in ('frontier','ledger','witness'):audit.valid(v[k])
    for i,row in enumerate(v['rows']):
        keys=['decision','outcome','support','response','weights']
        digests=keys+['credit_support','credit','parent','head']
        assert set(row)==set(digests+['value_q32','allocated_q32','residual_q32'])
        for key in digests:audit.valid(row[key])
        expected=support(i)+b''.join(bytes.fromhex(row[k]) for k in keys)
        assert row['credit_support']==sha256(expected).hexdigest()
        assert row['response']==t['numerical']['events'][i]['response']
        assert row['weights']==targets[i]
        assert row['value_q32']==row['allocated_q32']==utility[i] and row['residual_q32']==0
    assert chain(v['rows'])==(v['frontier'],v['witness'])

def verify(k,r):
    with patch.object(previous,'ACTOR',ACTOR),patch.object(previous,'obj',lambda key:
            obj(key if key=='JOBS.json' else '../o/'+key)):
        measured=previous.verify(k,r)
    targets=[json.loads(row['record'])['weights'] for row in obj('../m/'+k+'.json')['rows']]
    check_rows(r,targets,[1<<32]*2,lambda i:b'fixture.numeric-match-only.v1\0')
    return dict(measured,checked_ledger_records=6,historical_receipts=4,credit_appends=2,
                replayed_credit=2,rejected_credit_attempts=16,readonly_child_views=1)

def extra():
    return [('trial.cold.'+k,'0'*64) for k in ('witness','frontier')]+[
        (f'trial.cold.rows.{i}.'+k,'1'*64) for i in (0,1) for k in
        ['credit','decision','outcome','support','credit_support','head','parent','weights','response']]+[
        (f'trial.cold.rows.{i}.'+k,-1) for i in (0,1) for k in ('allocated_q32','value_q32','residual_q32')]

def check_all(cases):
    if not __debug__:raise ValueError('enable assertions')
    assert set(cases)==set(audit.SIZES)
    assert len({r['test_sha256'] for r in cases.values()})==1
    assert len({r['build']['binary_sha256'] for r in cases.values()})==1
    assert len({r['trial']['cold']['frontier'] for r in cases.values()})==len(cases)
    results={k:verify(k,r) for k,r in cases.items()}
    attempts=sum(audit.mutations(r,lambda x:verify(k,x),extra()) for k,r in cases.items())
    return dict(models=results,mutations_rejected=attempts,unit='fixture.hcsn.full-frame-equality',
                test_signing_identities=True,production_authority=False,active_writer_credits=False,
                credit_after_host_released_ledger=True,independent_witness_reconstructions=3,
                live_feedback=False,automatic_adoption=False)

if __name__=='__main__':
    if len(sys.argv)>1:
        assert len(sys.argv)==10
        jobs={}
        for s in audit.SIZES:
            args=[sys.executable,'-B',str(HERE/'run.py'),*sys.argv[1:],s]
            jobs[s]=json.loads(subprocess.check_output(args))
        print(json.dumps(jobs,sort_keys=True,indent=2))
    else:print(json.dumps(check_all(obj('RUNS.json')),sort_keys=True,indent=2))

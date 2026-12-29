"""Check HIA row, typed frame, test identity and independently scanned references."""
from pathlib import Path
from hashlib import sha256
import json
import subprocess
import sys
from dual import HERE,ACTOR,LIB,ASM
import ordinary_check as audit

def obj(k):return json.loads((HERE/k).read_bytes())

def verify(k,r):
    meta=obj('JOBS.json')[k]
    measured=audit.measure(r,meta,k,2,ACTOR)
    numeric=r['trial']['numerical']
    spec=meta['details']
    source=obj('NATIVE.json')
    assert spec['hia']==numeric['hia_sha']==LIB==source['artifact']
    assert spec['assembly']==ASM==source['source']
    assert spec['patch']==numeric['applied']==source['sizes'][k]['patches'][3]
    assert len(set(source['sizes'][k]['patches']))==5 and source['sizes'][k]['rejected']==8
    earlier=obj('../m/RUNS.json')[k]['trial']['numerical']
    rows=obj('../m/'+k+'.json')['rows']
    for i,e in enumerate(numeric['events']):
        assert all(e[p]==earlier['events'][i][p] for p in ['generation','used','response','prompt'])
    a,b=[json.loads(row['record']) for row in rows]
    assert a['after']==b['before'] and a['weights']!=b['weights'] and a['heads']!=b['heads']
    prompt_bytes=[sha256(row['prompt'].encode()).digest() for row in rows]
    return dict(measured,hcsn_manifest=sha256(b'fixture.hcsn.pair.v1\0'+b''.join(prompt_bytes)).hexdigest(),
                second_edit_and_seal_us=numeric['events'][1]['seal_us'],native_calls=1)

def check_all(cases):
    if not __debug__:raise ValueError('enable assertions')
    assert set(cases)==set(audit.SIZES)
    assert len({r['test_sha256'] for r in cases.values()})==1
    assert len({r['build']['binary_sha256'] for r in cases.values()})==1
    assert len({r['physical']['peer'] for r in cases.values()})==3
    assert len({r['physical']['patch'] for r in cases.values()})==3
    measures={k:verify(k,r) for k,r in cases.items()}
    attempts=sum(audit.mutations(r,lambda x:verify(k,x),[
        ('trial.numerical.events.1.generation',1),('trial.numerical.events.1.response','0'*64),
        ('trial.numerical.events.1.used',0),('trial.numerical.events.1.peak',0),
        ('trial.numerical.hia_sha','0'*64),('trial.numerical.applied','0'*64),
        ('physical.hia','0'*64),('physical.patch','0'*64),('physical.assembly','0'*64),
    ]) for k,r in cases.items())
    return dict(models=measures,mutations_rejected=attempts,manual_admission=False,
                test_signing_identities=True,preset_successes=3,ordinary_admissions=6,
                committed_numeric_matches=6,automatic_adoption=False)

if __name__=='__main__':
    if len(sys.argv)>1:
        assert len(sys.argv)==10
        jobs={}
        for s in audit.SIZES:
            args=[sys.executable,'-B',str(HERE/'dual.py'),*sys.argv[1:],s]
            jobs[s]=json.loads(subprocess.check_output(args))
        print(json.dumps(jobs,sort_keys=True,indent=2))
    else:print(json.dumps(check_all(obj('RUNS.json')),sort_keys=True,indent=2))

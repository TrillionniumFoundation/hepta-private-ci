"""Run the packaged entry point from unrelated working directories, one process per call."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def require(ok):
    if not ok:
        raise ValueError('unexpected independent CLI response')


def inspect(root,temp):
    observed=[]
    def cmd(*args,fail=False):
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
        result=subprocess.run([sys.executable,'-B',str(root/'loop.py'),'--db',str(temp/'sample.db'),*args],
                              cwd=temp,env=env,capture_output=True)
        require(result.returncode==(2 if fail else 0))
        body=json.loads(result.stderr if fail else result.stdout)
        observed.append([args[0],result.returncode,body])
        return body
    initial=cmd('init','--file',str(root/'demo.json'))
    query=['query','north','Q1','P1','P2','P3','P4']
    south=['query','south',*query[2:]]
    require(cmd(*query)['answer']=='Q5')
    require(cmd(*south)['answer']=='Q99')
    cmd('replace','north','Q2','P2','Q6','--expect','0')
    changed=cmd(*query,'--drift-seed','290732','--physical')
    require(changed['answer']=='Q8' and changed['dense']['matched'])
    require(cmd(*south)['answer']=='Q99')
    cmd('delete','north','Q1','P1','--expect','0',fail=True)
    require(cmd('undo','--expect','1')['active_sha256']==initial['active_sha256'])
    cmd('delete','north','Q3','P3','--expect','2')
    short=cmd(*query)
    require(short['answer'] is None and short['trace']==['Q2','Q3'])
    cmd('add','north','Q3','P3','Q4','--expect','3')
    cmd('apply',str(root/'batch.json'),'--expect','4')
    require(cmd(*south)['answer']=='Q100')
    cmd(*query,'--offset','4.01',fail=True)
    cmd('undo','--expect','5')
    end=cmd('status')
    require(end['revision']==6 and end['active_sha256']==initial['active_sha256'])
    return dict(processes=len(observed),initial=initial['active_sha256'],restored=True,
                physical_after_edit=changed['dense']['physical_sha256'],
                stale_rejected=True,invalid_drift_rejected=True,namespace_preserved=True,
                response_sha256=sha256(json.dumps(observed,sort_keys=True).encode()).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    root=parser.parse_args().root.resolve()
    with TemporaryDirectory() as tmp:
        print(json.dumps(inspect(root,Path(tmp)),sort_keys=True,indent=2))

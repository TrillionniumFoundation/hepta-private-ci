"""Independent CLI smoke tests against an extracted bundle, with temporary state."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def require(value):
    if not value:
        raise ValueError('portable CLI mismatch')


def test(root,temp):
    state=temp/'cli.db'
    evidence=[]
    def run(*args,fail=False):
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
        result=subprocess.run([sys.executable,'-B',str(root/'mq.py'),'--state',str(state),*args],
                              cwd=temp,env=env,capture_output=True)
        require(result.returncode==(2 if fail else 0))
        out=json.loads(result.stderr if fail else result.stdout)
        if fail:
            require('error' in out)
        evidence.append([args[0],result.returncode,out])
        return out
    start=run('init','--facts',str(root/'demo.json'))
    q=['query','Q1','P50','P26','P27','P30']
    initial=run(*q)
    require(initial['answer']=='Q5')
    require(run('replace','Q2','P26','Q8','--expect','0')['revision']==1)
    require(run(*q)['answer']=='Q10')
    run('delete','Q2','P26','--expect','0',fail=True)
    require(run('undo','--expect','1')['model_sha256']==start['model_sha256'])
    require(run('delete','Q3','P27','--expect','2')['revision']==3)
    result=run(*q)
    require(result['answer'] is None and result['trace']==['Q2','Q3'])
    require(run('add','Q3','P27','Q4','--expect','3')['model_sha256']==start['model_sha256'])
    require(run('apply',str(root/'batch.json'),'--expect','4')['revision']==5)
    answer=run('ask','Which continent contains the country of citizenship of the spouse '
               'of the author of River Elm?','--labels',str(root/'labels.json'))
    require(answer['answer']=='Q10')
    require(run('undo','--expect','5')['model_sha256']==start['model_sha256'])
    require(run('status')['revision']==6)
    return dict(processes=len(evidence),restored=True,stale_rejected=True,
                physical_sha256=start['model_sha256'],
                command_results_sha256=sha256(json.dumps(evidence,sort_keys=True).encode()).hexdigest())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('extracted',type=Path)
    a=cli.parse_args()
    with TemporaryDirectory() as d:
        print(json.dumps(test(a.extracted.resolve(),Path(d)),indent=2,sort_keys=True))

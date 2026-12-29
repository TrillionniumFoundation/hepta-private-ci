"""Exercise the small model's unprivileged line interface locally, with no service."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess
import sys

from worker import construct

HERE=Path(__file__).resolve().parent

def check(repo,assets):
    if not __debug__:raise ValueError('requires assertions')
    source,ids=construct(repo,assets,'0.1B')
    frozen=json.loads((HERE/'0.1B.json').read_bytes())['rows']
    a,b=[item['prompt'] for item in frozen]
    x,y=[item['record'] for item in frozen]
    one='ACK '+'1'*64
    two='ACK '+'2'*64
    def change(**fields):
        return 'HCSN '+json.dumps(dict(json.loads(a[5:]),**fields),sort_keys=True,separators=(',',':'))
    baseline=[a,one,b,two,'CLOSE']
    wrong=[
        ('weight', [change(weights=ids[1][0])],'model binding',1),
        ('heads', [change(heads=ids[1][1])],'model binding',1),
        ('order',[b],'model binding',1),
        ('frame',[a+' '],'model binding',1),
        ('width',[change(input_q24=[0]*31)],'typed input',1),
        ('type',[change(input_q24=[False]*32)],'typed input',1),
        ('range',[change(input_q24=[(1<<24)+1]*32)],'typed input',1),
        ('missing_receipt',[a,b],'receipt token',2),
        ('zero_receipt',[a,'ACK '+'0'*64],'receipt token',2),
        ('repeat',[a,one,a],'model binding',3),
        ('duplicate_receipt',[a,one,b,one],'receipt token',4),
        ('trailing',[a,one,b,two,a],'end',5),
    ]
    assert x.encode() not in source and y.encode() not in source
    expected=['READY',x,'ADVANCED',y,'ADVANCED','DONE']
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'model.py').write_bytes(source)
        env=dict(HOME=tmp,TMPDIR=tmp,OPENBLAS_NUM_THREADS='1',
                 OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
        def run(records):
            return subprocess.run([sys.executable,'-I','-B','model.py'],cwd=tmp,env=env,
                text=True,input='\n'.join(records)+'\n',capture_output=True,timeout=120)
        for name,request,error,n in wrong:
            p=run(request)
            assert p.returncode>0 and p.stderr.rstrip().endswith('ValueError: '+error),name
            assert p.stdout.splitlines()==expected[:n] and not (root/'numerical.json').exists(),name
        done=run(baseline)
        assert done.returncode==0 and done.stdout.splitlines()==expected
        data=json.loads((root/'numerical.json').read_bytes())
        assert [e['response'] for e in data['events']]==[sha256(r.encode()).hexdigest() for r in [x,y]]
    return dict(worker=sha256(source).hexdigest(),size='0.1B',valid_events=2,
                host=False,real_receipt=False,rejected=[name for name,*_ in wrong])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.repo,a.assets),sort_keys=True,indent=2))

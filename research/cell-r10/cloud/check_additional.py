"""Run after python -B forecast/cloudcase.py. The NAB result is the original fixed-scale test only."""
from pathlib import Path
import hashlib,json
p=Path(__file__).resolve().parent
for log,folder,source,target,provider in [
        ('rrK','recursion','cloud','result','kaggle'),
        ('constC','recursion/next','constant_cloud','constant_target','colab'),
        ('watch20','forecast','nab_job','nab_target','colab')]:
    a=(p/(log+'.log')).read_text().splitlines()
    f=p.parent/folder
    j=[json.loads(x)for x in a if x.startswith('{')][-1]
    assert j['state']=='COLLECTED' and j['provider']==provider and j['outcome']['compute_succeeded']
    assert a[0]=='SOURCE '+hashlib.sha256((f/(source+'.py')).read_bytes()).hexdigest()
    b=(f/(target+'.json')).read_bytes()
    header=[s for s in a if s.startswith('HASH ')]
    assert header==['HASH '+hashlib.sha256(b).hexdigest()+' '+str(len(b))],(log,header,len(b))
    assert [s for s in a if s.startswith('ARTIFACT ')]==['ARTIFACT '+b.decode().rstrip('\n')]
    print(log,provider,len(b),'verified')

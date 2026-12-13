from pathlib import Path
import json,hashlib
p=Path(__file__).resolve().parent
for k,job,provider in [('windowC','sameI','colab'),('windowK','sameJ','kaggle'),('mixC','poolJ','colab'),('mixK','poolI','kaggle')]:
    rows=(p/(k+'.log')).read_text().splitlines()
    j=[json.loads(x)for x in rows if x.startswith('{')][-1]
    assert j['state']=='COLLECTED' and j['provider']==provider and j['outcome']['compute_succeeded']
    expected=(p.parent/'window'/(job+'.json')).read_bytes()
    assert rows[0]=='SOURCE '+hashlib.sha256((p/(job+'.py')).read_bytes()).hexdigest()
    assert rows[-2]=='HASH '+hashlib.sha256(expected).hexdigest()+' '+str(len(expected))
    assert rows[-1].encode()==b'ARTIFACT '+expected
    print(k,job,provider,'verified')

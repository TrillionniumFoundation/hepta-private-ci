from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parent
for provider,name in [('colab','hour49'),('kaggle','route')]:
    records=(root/(name+'.log')).read_text().splitlines()
    target=(root.parent/'circuit'/(name+'.target')).read_bytes()
    job=root/(name+'.job.py')
    assert records[0]=='SOURCE '+hashlib.sha256(job.read_bytes()).hexdigest()
    assert records[-2]=='HASH '+hashlib.sha256(target).hexdigest()+' '+str(len(target))
    assert records[-1].encode()==b'ARTIFACT '+target
    rows=[json.loads(r)for r in records[1:-2]]
    assert len({(r['provider_request_id'],r['request_id'])for r in rows})==1
    assert all(r['provider']==provider for r in rows)
    assert rows[-1]['state']=='COLLECTED' and rows[-1]['outcome']['compute_succeeded']
    print(name,provider,'OK',records[-2])

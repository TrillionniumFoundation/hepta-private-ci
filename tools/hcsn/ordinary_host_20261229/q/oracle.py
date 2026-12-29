"""Reference per-layer scan. Second request names the option set, not the selected child."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
from series import HERE,sha,canonical,score,read

def bank(repo,size):
    b=(repo/'research/hcsn_int01_20261229/BRIDGE.json').read_bytes()
    assert sha(b)=='0f125857a6a59050609fd560470d750df3fa08eaa2ca2081f0f6daa26fd3bdcf'
    result=next(r for r in json.loads(b)['results'] if r['size']==size)
    options=result['candidates']
    assert [c['successes'] for c in options]==list(range(5))
    bundle=[sha(canonical([r[k] for r in options])) for k in ('weights_sha256','seven_heads_sha256')]
    return [[result['base_sha256'],result['seven_heads_sha256']],bundle],options

def records(repo,assets,source,size):
    repo=repo.resolve()
    sys.path.insert(0,str(repo/'tools/hcsn/int01_wide_20261229'))
    sys.path.insert(0,str(repo))
    import long_local
    import tools.hcsn.physical_frames_20261229.run as scan
    labels=read(source)
    assert labels==json.loads((HERE/'SERIES.json').read_bytes())
    s=sum(labels['rows'][0]['bits'])
    ids,opts=bank(repo,size)
    selected=opts[s]
    physical=[ids[0],[selected['weights_sha256'],selected['seven_heads_sha256']]]
    xy=[row['input_q24'] for row in labels['rows']]
    other=[]
    def inspect(i,base,child,v,scores,readouts):
        now=[base,child][i]
        assert readouts(now,v)[0]==scores
        alt=readouts(base,v)[0]
        assert [k for k,(x,y) in enumerate(zip(scores,alt)) if x!=y]==([] if i==0 else [8])
        other.append(alt[8])
    original=scan.Track
    def tracks(root,size,**kw):
        return original(root,size,successes=s if kw else None)
    def build(repo,assets,size):
        long_build(repo,assets,size)
        return None,physical
    long_build=long_local.build
    with patch.object(long_local,'LENGTH',2),patch.object(long_local,'inputs',return_value=xy),\
         patch.object(long_local,'build',build),patch.object(scan,'Track',tracks):
        data=long_local.local(repo,assets,size,tile=32,observer=inspect)
    assert data['independent_layer_scan'] and data['owner'] is False
    rows=[]
    for i,(x,rec,alt) in enumerate(zip(xy,data['records'],other,strict=True)):
        assert (rec['index'],rec['generation'])==(1,i+1)
        prompt=canonical(dict(size=size,input_q24=x,weights=ids[i][0],heads=ids[i][1],generation=i+1))
        answer=canonical(dict(size=size,alternate_q24=alt,**rec))
        assert len({score(rec['scores_q24'][8],k) for k in range(5)})==5
        rows.append(dict(prompt='HCSN '+prompt.decode(),record=answer.decode()))
    return dict(size=size,inputs_sha256=sha(canonical(xy)),rows=rows,bank=opts)

if __name__=='__main__':
    print(json.dumps(records(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=2))

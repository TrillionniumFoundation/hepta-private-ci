"""Post-inference receipt checker. No label-driven model selection."""
from pathlib import Path
from hashlib import sha256
import base64,sys,json
def need(x):
    if not x:raise ValueError("freeze or measurement mismatch")
def sha(b):return sha256(b).hexdigest()
def read64(s):
    b=base64.b64decode(s,validate=True)
    need(len(b)==3498 and max(b)<10)
    return b
def calc(path,evaluation):
    frozen=json.loads((path/'frozen.json').read_bytes())
    expected='090a84ad6b9c971dcab04b7b9f6037128bf78cb8d16baf0eee036b81a54bb6c2'
    need(frozen['trace']==expected)
    classes={}
    for k,h in frozen['prediction_digests'].items():
        need(k.replace('_','').isalnum())
        b=(path/(k+'.u8')).read_bytes()
        need(sha(b)==h and len(b)==3498 and max(b)<10)
        classes[k]=b
    y=read64(evaluation['y'])
    need(sha(y)=='d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1')
    archived={}
    for k,v in evaluation['classes'].items():
        a=read64(v)
        archived[k]=dict(correct=sum(i==j for i,j in zip(a,y)),sha=sha(a),
           floating_different=sum(i!=j for i,j in zip(a,classes[k+'_float'])),
           fixed_different=sum(i!=j for i,j in zip(a,classes[k+'_fixed'])))
    def hit(a):
        conf=[[0]*10 for _ in range(10)]
        for i,j in zip(y,a):conf[i][j]+=1
        ok=sum(v[i]for i,v in enumerate(conf))
        return dict(right=ok,macro=sum(v[i]/sum(v)for i,v in enumerate(conf))/10,rate=ok/len(y),confusion=conf)
    scores={k:hit(v)for k,v in classes.items()}
    pairs={}
    for a,b in [('phase','silent'),('joint','joint_silent'),('joint','stroke'),
                ('stroke','position'),('phase','position'),('joint','phase')]:
        u=classes[a];v=classes[b]
        changed=sum(i!=j for i,j in zip(u,v))
        improve=sum(i==k and j!=k for i,j,k in zip(u,v,y))
        harm=sum(i!=k and j==k for i,j,k in zip(u,v,y))
        need(improve-harm==scores[a]['right']-scores[b]['right'])
        pairs[a+'_vs_'+b]=dict(changed=changed,improve=improve,harm=harm)
    return dict(frozen=frozen,archived=archived,scores=scores,pairs=pairs)
if __name__=='__main__':
    obj=json.loads(Path(sys.argv[2]).read_text())
    print(json.dumps(calc(Path(sys.argv[1]),obj),separators=(',',':')))

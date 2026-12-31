"""Post-unblinding implementation audit. No label-dependent edits or decision parameters."""
import json,os,sys,subprocess
from pathlib import Path
import numpy as np
from predict import verify,signature
from source import HERE,collect,digest,need
from summary import decisions,trio,compare
from replay import indices

OLD='const indices=seq(10,i=>i).sort((i,j)=>scores[j]-scores[i])'
FIXED='const indices=seq(scores.length,i=>i).sort((i,j)=>scores[j]-scores[i])'


def corrected():
    verify()
    raw=(HERE/'ink.html').read_text()
    need(raw.count(OLD)==1)
    return raw.replace(OLD,FIXED)


def consume(node,body,payload,tmp):
    code=(HERE/node).read_text()
    need(code.count("'ink.html'")==1)
    env=dict(PATH=os.defpath,TMPDIR=os.environ.get('TMPDIR','/tmp'),HOME=str(tmp))
    return subprocess.check_output(['node','--input-type=module','-e',code.replace("'ink.html'",repr(body))],
                 cwd=HERE,env=env,input=json.dumps(payload,separators=(',',':')).encode(),timeout=450)


def touch(archive,target):
    need((HERE/'checked.html').read_text()==corrected())
    paths,g,y,_=collect(archive,'tes',blind=True)
    need(not len(g) and not len(y))
    packet=dict(paths=[paths[i] for i in indices(len(paths))])
    document={}
    for key,x in [('recorded',packet),('synthetic',{})]:
        document[key]=json.loads(consume('touch.mjs','checked.html',x,target))
    with (target/'corrected.json').open('x') as f:
        json.dump(document,f,sort_keys=True)


def evaluate(archive,target):
    need((HERE/'checked.html').read_text()==corrected())
    raw=(target/'corrected.json').read_bytes()
    result=json.loads(raw)
    old=json.loads((target/'touch.json').read_bytes())
    ref=json.loads((HERE/'PREDICT.json').read_bytes())
    with np.load(target/'predictions.npz',allow_pickle=False) as f:
        scores=dict(f)
    need(signature(scores)==ref['predictions'])
    paths,g,y,_=collect(archive,'tes',blind=True)
    need(not len(g) and not len(y))
    seen={}
    for page in ('ink.html','checked.html'):
        data=consume('embedded.mjs',page,paths,target)
        seen[page]=np.frombuffer(data,'<f8').reshape(2,len(paths),12)
    _,_,y,_=collect(archive,'tes')
    report={'checked':digest(corrected().encode()),'touch_receipt':digest(raw)}
    for i,k in enumerate(['complete','prefix']):
        a,b=seen['ink.html'][i],seen['checked.html'][i]
        truth=scores[k+'_guard']
        frozen=decisions('guard',truth)
        short=decisions('guard',truth[:,:10])
        x,y2=a[:,0],b[:,0]
        need(np.array_equal(a[:,1:],truth) and np.array_equal(b[:,1:],truth))
        need(np.array_equal(x,short) and np.array_equal(y2,frozen))
        report[k]=dict(n=len(y),scores=truth.size,pin=digest(truth.tobytes()),changed=int((x!=y2).sum()),
                       old=trio(x,y),corrected=trio(y2,y),to_corrected=compare(x,y2,y),
                       original_matches_10=True,corrected_matches_11=True)
    idx=indices(len(y))
    for key,t in result.items():
        inject,estimate=np.array(t.pop('rows')).T
        if key=='recorded':
            gold=y[idx]
            original=np.array(old['rows'])[:,0]
            d=decisions('guard',scores['complete_guard'])[idx]
            t['changed_from_original_ui']=int(np.sum(original!=inject))
            t['different_from_offline_ui']=int(np.sum(inject!=d))
            t['different_from_offline_estimate']=int(np.sum(estimate!=d))
        else:
            gold=np.tile(np.arange(10),3)
        report[key]=dict(**t,n=len(gold),gate=trio(inject,gold),estimate=trio(estimate,gold),
                         ui_changes=int(np.sum(inject!=estimate)),withdrawn=int(np.sum(inject>=0)))
    return report


if __name__=='__main__':
    home,run=map(Path,sys.argv[1:3])
    touch(home,run)
    print(json.dumps(evaluate(home,run),indent=1,sort_keys=True))

"""Recompute every synthetic canvas through the original Python head. Never save handwriting."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys,os,subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'joint_coeff')]
from build import build,pack,need,PAGE
import codec


def series(d,mul):
    items=[d]
    for _ in range(4):
        items.append(items[-1]*2 if mul else items[-1]+2)
    return items


def validate(x):
    truth=x.get('label',-1)
    v=x['digit']
    if v<0:
        need(x['days']==['·']*5 and x['total']=='—')
        return 'rejected'
    planned=series(v,x['rule'])
    need(v==x['scores'][0]['digit'] and list(map(int,x['days']))==planned and
         int(x['total'])==sum(planned))
    return 'right' if v==truth else 'wrong'


def tally(rows,index=None):
    counts=Counter(right=0,wrong=0,rejected=0)
    for x in rows:
        if index is None:
            counts[validate(x)]+=1
        else:
            d=x['scores'][index]['digit']
            counts['rejected' if d<0 else 'right' if d==x['label'] else 'wrong']+=1
    return dict(counts)


def check(path,report,legacy=False):
    html=build(path,legacy)
    if not legacy:need(html==(HERE/'paper.html').read_text())
    bits=np.frombuffer(Path(path).read_bytes(),'u1').reshape(2560,28)
    reader=codec.open_layer(bits)
    hashes=reader.digest()
    tests=report['rows']
    need([a['axis'] for a in tests]==[[320,568,1],[390,844,2]])
    output=[]
    joint=[]
    for a in tests:
        need(a['hashes']==[hashes[k] for k in ['registered','raw','labels','signs']])
        need(a['cancel'] and a['reload'] and a['view']['offline'])
        valid,invalid=a['items'],a['bad']
        need(len(valid)==30 and len(invalid)==5)
        need([(v['set'],v['label']) for v in valid]==[(i,k) for i in range(3) for k in range(10)])
        complete=valid+invalid
        joint.extend(complete)
        for v in invalid:
            validate(v)
        gate=tally(valid)
        output.append(dict(axis=a['axis'],events=a['clicks'],chart_switch=a['change'],
                    trusted_cancel=a['cancel'],blank_reload=a['reload'],view=a['view'],
                    outcomes=gate,committed_and_withdrawn=sum(int(x['digit']>=0) for x in complete),
                    against_true_no_review=gate['wrong'],
                    true_cases=[dict(set=i,**tally(valid[10*i:10*i+10])) for i in range(3)],
                    controls={k:tally(valid,j) for j,k in enumerate(['full','plain','alone','rotated'])},
                    guesses=[x['digit'] for x in valid],
                    invalid={v['name']:v['digit'] for v in invalid}))
    pixels=np.array([r['visual'] for r in joint],'u1').reshape(-1,16,15)
    need(pixels.max()<=6)
    preds=reader.predict(pixels)
    original=reader.ids
    reader.ids=(original+1)%10
    preds['rotated']=reader.predict(pixels)['signed']
    reader.ids=original
    parity={}
    for j,k in enumerate(('signed','plain','alone','rotated')):
        error=[]
        mismatches=0
        for score,test in zip(preds[k],joint,strict=True):
            web=test['scores'][j]
            error.extend([abs(float(score.score)-web['score']),abs(float(score.lead)-web['margin'])])
            mismatches+=reader.decision(score)!=web['digit']
        parity[k]=dict(max_delta=max(error),mismatches=int(mismatches))
    return dict(page=PAGE,html=sha256(html.encode()).hexdigest(),keys=hashes,
                browser=report['engine'],pixel_digest=sha256(pixels.tobytes()).hexdigest(),
                rows=len(joint),parity=parity,panels=output)


def run(path,legacy=False,timer=False):
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True,mode=0o700)
    with TemporaryDirectory(dir=scratch) as tmp:
        env=dict(HOME=tmp,PATH=os.defpath,TMPDIR=os.environ.get('TMPDIR','/tmp'))
        old=scratch/'test_prior.html'
        if legacy:
            with old.open('x',encoding='utf8') as fp:
                fp.write(build(path,True))
            env['TEST_PRIOR']='1'
        try:
            script='cadence.mjs' if timer else 'walk.mjs'
            data=subprocess.check_output(['node',script],cwd=HERE,env=env,timeout=400)
            return json.loads(data) if timer else check(path,json.loads(data),legacy)
        finally:
            if legacy:old.unlink()


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),'--prior' in sys.argv,'--timer' in sys.argv),indent=1,sort_keys=True))

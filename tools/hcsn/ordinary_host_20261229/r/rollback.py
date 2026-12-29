"""Run R on the same isolated candidate, with three acknowledged requests and three credits."""
from pathlib import Path
from hashlib import sha256
import sys,json,inspect
from unittest.mock import patch
from horizon import HERE,THIRD,read,sha
import switch
from host import rust,labels,ACTOR,ett
from dual import subs,update,KEYS,driver

def bridge():
    code=inspect.getsource(driver.job)
    code=subs(code,("    p=HERE/(size+'.json')","    p=RDIR/(size+'.json')"),
        ("len(data['rows'])==2","len(data['rows'])==3"),
        ("        assert [req['weights'],req['heads']]==[ans['weights'],ans['heads']]==ids[index]",
         """        assert [req['weights'],req['heads']]==ids[index]
        if index in (0,2):assert [ans['weights'],ans['heads']]==ids[0]
        else:
            option=data['bank'][sum(LABELS['rows'][0]['bits'])]
            assert [ans['weights'],ans['heads']]==[option['weights_sha256'],option['seven_heads_sha256']]"""),
        ("        assert ans['alternate_q24']!=ans['scores_q24'][8]",
         "        assert (ans['alternate_q24']!=ans['scores_q24'][8])==(index>0)"))
    def job(*args,**kwargs):
        site=dict(vars(driver),RDIR=HERE,LABELS=labels)
        exec(compile(code,'rollback_job','exec'),site)
        return site['job'](*args,**kwargs)
    return job

def build(roots,repo,assets,size,library,so):
    with patch.multiple(ett,model=switch,ACTOR=ACTOR,rust=rust,labels=labels,HERE=HERE,bridge=bridge):
        raw,meta=ett.build(roots,repo,assets,size,library,so)
    updated=dict(meta,third_plan=THIRD)
    t=subs(raw.decode(),('MODEL_META='+repr(meta),'MODEL_META='+repr(updated)),
        ("'acknowledged','selected'","'acknowledged','selected','restored','trigger'"),
        ("len(v['rows'])==2,'credit rows'","len(v['rows'])==3,'credit rows'"),
        ("len(v['events'])==2,'records'","len(v['events'])==3,'records'"),
        ("a,b=v['rows']","a,b,c=v['rows']"),
        ("b['head']==v['frontier']","b['head']==c['parent'] and c['head']==v['frontier']"))
    compile(t,'wrapper','exec')
    return t.encode(),updated
if __name__=='__main__':
    p=update.arguments()
    for k in ('repo','assets','so','source'):p.add_argument(k,type=Path)
    p.add_argument('size',choices=['0.1B','0.5B','1B'])
    for k in ('library','rust','job'):p.add_argument('--'+k,type=Path)
    a=p.parse_args()
    assert read(a.source)==labels
    roots={k:getattr(a,k) for k in KEYS}
    if a.rust:
        with a.rust.open('xb') as out:out.write(rust(roots))
    source=a.library.read_text() if a.library else 'libs=[Path(os.environ["HCSN_NUMERIC_LIB"]).resolve(strict=True)]'
    raw,meta=build(roots,a.repo,a.assets,a.size,source,a.so.read_bytes())
    if a.job:
        with a.job.open('xb') as out:out.write(raw)
    print(json.dumps(dict(details=meta,job_sha256=sha256(raw).hexdigest(),bytes=len(raw)),sort_keys=True))

"""Instantiate the public scorer only after the chosen model fit has been sealed."""
from build import *
import subprocess
def pinned(p,d):
    raw=p.read_bytes()
    assert sha(raw)==d,p.name
    return raw.decode()
def stage(key,pin):
    assert __debug__ and key in TASKS
    dst=HERE/key
    public=HERE.parent/'public'
    fit=json.loads(pinned(dst/'fit-v1'/'seal.json',pin))
    assert set(fit['tasks'])==set(TASKS[key])
    for k,v in fit['tasks'].items():
        pinned(dst/'fit-v1'/(k+'.json'),v)
    entry,=[r for r in json.loads((HERE/'models.json').read_bytes()) if r['slug']==key]
    assert fit['model']['rev']==entry['rev']
    p=pinned(UP/'prepare.py','4540f4a54003c8a6ad83e3d4c8c2a77c7c55dc19c40e932d8c8161364af67ac6')
    put(dst/'prepare.py',change(p,'Qwen/Qwen2.5-0.5B-Instruct',entry['repo']))
    def run(*args):
        return subprocess.check_output([sys.executable,'-B',*args],cwd=dst).decode()
    note=run('prepare.py',public,public/'test.jsonl','score.z')
    data=sha((dst/'score.z').read_bytes())
    assert note.split()[-1]==data
    p=pinned(public/'check_public.py','ea1cc2d12a2c59375890f229475949a5de363effeed55d1c80f27f16d5f42ef7')
    old='cbbe3564078b46ff87936c011c25aa7b5d67d289ae0d752e2a02c8c9fbe13198'
    put(dst/'check_public.py',change(p,old,data))
    ref=run('check_public.py',public/'scoring/node/score_write.py','score.z')
    assert set(json.loads(ref))==set(TASKS[key])
    put(dst/'public-check.json',ref)
    v=change(get('evaluate.py'),old,data)
    v=change(v,'151e2af1c6ab0a192cb8a3b677c49ae2da1811b0b15324e811d2d501744ee7fc',pin)
    put(dst/'evaluate.py',v)
    info={k:sha((dst/k).read_bytes()) for k in ['check_public.py','public-check.json','prepare.py','evaluate.py','score.z']}
    info.update(driver=sha(Path(__file__).read_bytes()),plan=pin)
    put(dst/'scoring.json',json.dumps(info,sort_keys=True)+'\n')
    print(info,flush=True)
if __name__=='__main__':stage(*sys.argv[1:])

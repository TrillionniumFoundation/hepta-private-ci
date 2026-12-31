"""Replay an index-uniform subset under the mobile viewport, blind to target and group."""
from pathlib import Path
import subprocess,json,sys,os
from source import HERE,collect,digest,need
from predict import verify


def touch(payload,target):
    env=dict(HOME=str(target),PATH=os.defpath,TMPDIR=os.environ.get('TMPDIR','/tmp'))
    b=subprocess.check_output(['node','touch.mjs'],input=json.dumps(payload).encode(),env=env,
                              cwd=HERE,timeout=450)
    return json.loads(b)


def indices(n):
    return list(range(0,n,125))


def replay(archive,target):
    verify()
    tests,anon,blank,info=collect(archive,'tes',blind=True)
    need(not len(anon) and not len(blank))
    result=touch(dict(paths=[tests[k] for k in indices(len(tests))]),target)
    need(len(result['rows'])==len(indices(len(tests))))
    raw=json.dumps(result,sort_keys=True).encode()
    with (target/'touch.json').open('xb') as fp:fp.write(raw)
    print(digest(raw))


if __name__=='__main__':
    replay(*map(Path,sys.argv[1:3]))

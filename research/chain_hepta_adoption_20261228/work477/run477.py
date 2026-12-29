"""Rerun only the frozen eight input tests against ephemeral local Git projections."""
from pathlib import Path
import hashlib
import json
import re
import runpy
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'work446'
HEAD=HERE.parent/'local467'
FROZEN='cb916d583e2a9c4db70c56898c74b10e8feddea655f44b39a2e5fa04c0d0eb8e'
def read(path,digest):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError(path.name)
    return raw

def main():
    policy,=sys.argv[1:]
    if policy not in ('offline','file'):
        raise ValueError('specify offline or file')
    read(PREV/'run446.py','2eb9d9b231e7b4c7815f3d42a8de940cff59ed8b146195fd8150f9a616df57ed')
    p=runpy.run_path(str(PREV/'run446.py'))
    p['one'].__globals__['HERE']=HERE
    inputs,fixed=p['inventory']()
    test=p['TEST']
    current=read(HEAD/test,FROZEN)
    records=json.loads(read(HEAD/'index.json','96cba9e432f1e6690e2a675555a1a6f3b7c90d99750c5d843c1926ab5a2facf6'))
    if not [r for r in records if r['path']==test and r['sha']==p['blob'](current) and r['size']==len(current)]:
        raise ValueError('head index')
    old=json.loads(read(PREV/'inventory446.json','7c987c55514978065365c3c10b4819af50eec7d60f0ebc708a90d809ce29f88d'))
    if old!={path:p['blob'](raw) for path,raw in inputs.items()} or len(fixed)!=39:
        raise ValueError('fixture identity')
    checks=p['assertions'](current)
    if len(checks)!=8 or set(checks)!=set(p['assertions'](inputs[test])):
        raise ValueError('suite identity')
    inputs[test]=current
    native=subprocess.run
    details=[]
    def capture(cmd,**kw):
        suite=cmd[:4]==[sys.executable,'-B','-m','unittest']
        env=kw['env']
        if env['GIT_ALLOW_PROTOCOL']!='file' or env['GIT_CONFIG_GLOBAL']!='/dev/null':
            raise ValueError('local only')
        if suite and policy=='file':
            # Standalone secondary observation: a file-only partial clone may
            # materialize selected content from its own disposable donor.
            env.pop('GIT_NO_LAZY_FETCH')
        run=native(cmd,**kw)
        if suite:
            msg=run.stderr
            details.append(dict(
                source_lines=[int(n) for n in re.findall(r'renewal_inputs_tests\.py", line (\d+)',msg)],
                subcommands=[name for name in ('clone','sparse-checkout','checkout','rev-parse','config')
                             if "'git', '"+name+"'" in msg],
                status=[int(n) for n in re.findall(r'exit status (\d+)',msg)],
                git_no_lazy_fetch=env.get('GIT_NO_LAZY_FETCH')))
        return run
    runs=[]
    try:
        subprocess.run=capture
        for git in (Path('/usr/bin/git'),Path('/usr/local/bin/git')):
            for outside in (False,True):
                run=p['one'](git,inputs,checks,outside=outside)
                for row in run['rows']:
                    row.update(details.pop(0))
                runs.append(run)
    finally:
        subprocess.run=native
    print(json.dumps(dict(tests=runs,version=p['blob'](current),policy=policy,
                          python=sys.version.split()[0]),indent=2,sort_keys=True))
if __name__=='__main__':
    main()

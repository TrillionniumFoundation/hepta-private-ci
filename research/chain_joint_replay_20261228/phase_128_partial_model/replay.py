"""Offline multi-process replay from archived GET1 responses and a fresh content store."""
import tempfile,shutil,sys,json,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
def need(v):
    if not v:raise ValueError('replay mismatch')
def run():
    stages=[]
    with tempfile.TemporaryDirectory() as root:
        r=Path(root);d=r/'cache';d.mkdir()
        for f in ['active.py','client.py','peer.py','requests.json','s128h0.json','s128h1.json','s128m0.json','s128m1.json']:
            shutil.copyfile(D/f,r/f)
        def child(name,*a):
            out=subprocess.check_output([sys.executable,'-IBO',name,*a],cwd=r,timeout=60)
            return json.loads(out)
        prefix=child('client.py','prefix')
        need(prefix==json.loads((D/'prefix.json').read_bytes()))
        for j in [0,1]:shutil.copyfile(D/f's128l{j}.json',r/f's128l{j}.json')
        def op(verb,n):
            value=child('active.py','cache',verb,str(n))
            stages.append([verb,n,value])
            return value
        selected=None
        answers=json.loads((D/'verified.json').read_bytes())['choice_sha256']
        models=json.loads((D/'collected127.json').read_bytes())['models']
        for i in range(3):
            p=op('stage',i)
            need(p['previous']==selected and p['prefix']==prefix[i])
            if i:need(op('read',i-1)==selected)
            else:need(not(d/'CURRENT').exists())
            c=op('complete',i)
            need(c['previous']==selected and c['charge']==330)
            selected=c['accepted']
            need(selected['model']==models[i] and selected['decision']==answers[i])
            need(op('read',i)==selected)
        for j in [0,1]:
            (r/f's128l{j}.json').unlink()
            (r/f's128h{j}.json').unlink()
            (r/f's128m{j}.json').unlink()
        for i in [1,0,2]:
            c=op('rollback',i)
            need(c['previous']==selected)
            selected=c['accepted']
            need(selected['model']==models[i]and selected['decision']==answers[i] and op('read',i)==selected)
        need(len(list(d.iterdir()))==10)
    return dict(calls=len(stages),cold_prefix_processes=1,events=stages)
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))

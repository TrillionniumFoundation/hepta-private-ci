"""Offline evidence checks. Optionally rebuild using a locally installed Rust compiler."""
from pathlib import Path
import argparse, hashlib, json, re, subprocess, sys, tempfile
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import trace214

def need(x):
    if not x:raise ValueError('trace record mismatch')
def get(k):return json.loads((D/k).read_bytes())
def digest(k):return hashlib.sha256((D/k).read_bytes()).hexdigest()
def job(k,ok=True):
    state='succeeded' if ok else 'failed'
    r=get('rog-s214'+k+'-'+state+'.json')
    need(r['host']=='rog' and r['exit']==(0 if ok else 1) and r['state']==state)
    return r['output']
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--rust',action='store_true')
    args=parser.parse_args()
    remote=get('colab.json')
    local=get('trace214.json')
    t=job('trace')
    c=job('receipt')
    need('kaggle plan False NO_READY_ACCOUNT'in t and 'REMOTE_TERMINAL'in t and 'COLLECTED succeeded'in c)
    need(digest('trace214.py') in c and digest('colab.json')in c)
    check=trace214.bench()
    need(local['results']==remote['results']==check['results'])
    need(all(x['synthetic'] and not x['production']for x in [local,remote,check]))
    grid=check['results']
    need(sum(x['count']for x in grid)==8064)
    need(grid[2]['bits']==37 and grid[2]['wide']==260 and grid[2]['adjusted']==1236)
    before=job('rust',False)
    after=job('second')
    need('RuntimeError' in before and '101 'in before)
    need(digest('trace.rs') in before and digest('trace.rs') in after)
    for k in ['trace.rs','vectors.rs','tests.rs','oracle.py']:
        need(f'final {k} {(D/k).stat().st_size} {digest(k)}'in after)
    need(after.count('test result: ok. 5 passed; 0 failed;')==2)
    results=[json.loads(k)for k in after.splitlines()if k.startswith('{"corners":')]
    need(len(results)==2 and results[0]==results[1])
    q=results[0]
    need(q['steps']==7944 and q['paths']==2304 and q['corners']==2184 and q['digest_corners']==grid[2]['digest'])
    need(q['peak']<86400000001/(1<<37) and q['peak_public']<1+86400000001/(1<<37))
    if args.rust:
        with tempfile.TemporaryDirectory()as tmp:
            for opt in ['0','3']:
                for tool in ['tests','vectors']:
                    cmd=['rustc','--edition','2024','-C','overflow-checks=on','-C','opt-level='+opt]
                    exe=str(Path(tmp)/(tool+opt))
                    subprocess.run(cmd+(['--test']if tool=='tests'else[])+[str(D/(tool+'.rs')),'-o',exe],cwd=tmp,check=True)
                    if tool=='tests':subprocess.run([exe,'--test-threads=1'],check=True)
                    else:need(json.loads(subprocess.check_output([sys.executable,'-IBO',str(D/'oracle.py'),exe]))==q)
    print(json.dumps(dict(corners=8064,native_trajectories=q['paths'],steps=q['steps'],recompiled=args.rust,production=False)))
if __name__=='__main__':main()

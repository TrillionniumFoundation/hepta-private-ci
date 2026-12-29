"""Portable readback of the isolated positive PoN test and related records."""
from pathlib import Path
import sys,json,subprocess,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from pair import need,sha,CASE,meta
from verify_pair import get
def verify():
    rows=(D/'SHA256SUMS').read_text().splitlines()
    files={}
    for row in rows:
        oid,name=row.split('  ',1)
        p=D/name
        need(name not in files and p.resolve().is_relative_to(D)and p.is_file()and not p.is_symlink(),'file '+name)
        need(sha(p.read_bytes())==oid,'SHA-256 '+name)
        files[name]=oid
    q=get('clock131-published.json');t=get('joint/report.json')
    need(q['idx']==0 and q['branch']=='feature/chain-cell-transition-evidence-20261227-ce49','branch')
    need(q['parent']==t['parent']and q['ancestor']==t['before']and q['tree']==t['candidate'],'lineage')
    need(q['files']==[[CASE,meta((D/'candidate.rs').read_bytes())['blob']]],'file')
    need(q['after']==q['dest']=='c748098f20b77034b734a8acddc3f4526d9d8030','readback')
    s=get('clock131-review.json')
    need(s['exit']==0 and s['state']=='succeeded','preflight')
    lines=[z.strip()for z in s['output'].splitlines()if z.strip()]
    need(len(lines)==4 and lines[1]==' '.join(q['files'][0])and lines[3]==' '.join(['verified',q['dest'],q['tree']]),'review')
    for raw,mode in zip(lines[::2],['--dev','--push'],strict=True):
        pf=json.loads(raw)
        need(pf['result']=='PASS' and pf['mode']==mode and pf['packages']==26 and pf['remote_policy_mutated']is False and pf['branch']==q['branch'],'verified branch')
    tests=[['verify.py','complete','report.json'],['compare.py'],['joint/verify_joint.py','complete','report.json'],['crossing.py','crossings.json']]
    for flag in ('-IB','-IBO'):
        for args in tests:
            r=subprocess.run([sys.executable,flag,*args],cwd=D,capture_output=True)
            need(r.returncode==0,args[0]+' '+r.stderr.decode()[-640:])
    z=subprocess.check_output([sys.executable,'-IBO','test_timing.py'],cwd=D).decode().strip()
    need(z=='finite arithmetic 111110 constant 19298 varying 91812','enumeration')
    return dict(readback=q['after'],tree=q['tree'],files=len(files),regression=t['regression'],
            paired=t['paired'],clock_windows=get('crossings.json')['total'],qualification=get('register.json')['qualification'])
if __name__=='__main__':print(json.dumps(verify(),sort_keys=True,indent=2))

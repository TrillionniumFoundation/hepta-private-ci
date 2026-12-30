"""Replay the independent layout seeds without touching any Android device."""
from pathlib import Path
import hashlib, json, shutil, subprocess, sys, tempfile
ROOT=Path(__file__).resolve().parent
LOCK='b4c9558d359043055796e35ff4e247c8ae9efdf17dab3c65542e3e9c018da726'
FIELDS=('strict','wrong','stores','taps','clears','reversed_store','row_edits','observations','empty','controller_done','reversed_head')
MODES=('known','new','repeat','misleading','blocked')
ARMS=('flow','no_edit','dictionary','last','majority','attention','script')

def load(n):return json.loads((ROOT/n).read_bytes())
def digest(n):return hashlib.sha256((ROOT/n).read_bytes()).hexdigest()
def need(ok):
    if not ok:raise ValueError('record mismatch')

def totals(matrix):
    rows=matrix['trials']
    need(len({tuple(r[:3]) for r in rows})==len(rows))
    need(all(len(r)==15 for r in rows))
    need(matrix['total']==[sum(r[3+i] for r in rows) for i in range(len(FIELDS))])

def run():
    need(digest('LOCK.json')==LOCK)
    lock=load('LOCK.json')
    for k,v in lock['files'].items():need(digest(k)==v)
    report=load('BUILD.json')
    for k,v in report['source'].items():need(v==lock['files'][k])
    f=load('FIELD.json')
    targets=['00:00','01:59','08:16','12:34','15:27','19:08','22:11','23:59',None,None]
    need([p['target'] for p in f['requests']]==targets)
    need(f['native_calls']==96 and f['parent_preserved'])
    margin=min(abs(2*s[-1]-f['threshold2']) for s in f['states'])
    need(margin>0)
    for i,s in enumerate(f['states']):
        need(s[-1]==sum(s[:4]) and (2*s[-1]>=f['threshold2'])==(i.bit_count()>=2))
    hold=load('HOLD.json')
    need(set(map(int,hold))==set(lock['heldout']))
    for record in hold.values():totals(record)
    apk=load('NATIVE.json')
    need(apk['apk_sha256']==report['apk_sha256'] and apk['pre_absent'] and apk['post_absent'])
    need(not report['permissions'] and report['test_only'] and apk['code']==-1)
    need(apk['hepta']['ok'] and not apk['hepta']['system_input'] and apk['hepta']['authority']=='DENY_ALL')
    native=apk['hepta']['matrix']
    totals(native)
    common=hold[str(lock['android'])]['trials']
    need([r for r in common if r[2] in (0,1,2,6)]==native['trials'])
    with tempfile.TemporaryDirectory() as d:
        javac=['javac'] if shutil.which('javac') else ['java','-m','jdk.compiler/com.sun.tools.javac.Main']
        subprocess.run(javac+['-source','8','-target','8','-Xlint:-options','-g:none','-encoding','US-ASCII',
                        '-d',d,'Lens.java','Eye.java','Lab.java','Desktop.java'],cwd=ROOT,check=True)
        def test(seed,size):
            cmd=['java','-Xmx192m','-Djava.awt.headless=true','-cp',d,'lab.hepta.eye.Desktop',str(seed),size]
            return json.loads(subprocess.check_output(cmd,timeout=80))
        need(test(lock['development'],'all')==load('DEV.json'))
        need(test(lock['android'],'small')==native)
        for k in lock['heldout']:need(test(k,'all')==hold[str(k)])
    rows=[row for v in hold.values() for row in v['trials']]
    def collect(group):
        return dict(n=8*len(group),**{k:sum(r[i+3] for r in group) for i,k in enumerate(FIELDS)})
    summary={mode:{arm:collect([r for r in rows if r[0]==i and r[2]==j])
             for j,arm in enumerate(ARMS) if i<2 or j==0} for i,mode in enumerate(MODES)}
    for key in ('known','new'):
        m=summary[key]
        need(m['flow']==m['dictionary']==m['majority']==m['attention'])
        need(m['flow']['strict']==64 and m['flow']['wrong']==0)
    need(summary['new']['no_edit']['strict']==0)
    need(summary['misleading']['flow']['wrong']==32)
    return dict(held=summary,src_lock=LOCK,observed=collect(rows),min_double_margin=margin,
                android_archived=collect(native['trials']),android_rerun=False,
                same_android_groups_and_click_checksums=len(native['trials']))

if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))

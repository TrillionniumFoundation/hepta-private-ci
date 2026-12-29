"""Cross-check individual byte commitments against the previous impulse-only pass."""
import hashlib,json,sys,math
from pathlib import Path
root=Path(__file__).resolve().parent
src=root.with_name('causal_motion_factorial_b_20261229')
def need(x):
    if not x:raise ValueError('unexpected release')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())
need(sha(src/'SHA256SUMS')=='07de83fcddcfee14ffcd6dbd4e760a509c0631ea373381c0d4d163c32807d8c4')
for row in (src/'SHA256SUMS').read_text().splitlines():
    h,f=row.split('  ')
    need(sha(src/f)==h)
table=read(src/'IMPULSES.json')
datasets=set()
parents=set()
programs=set()
banks=set()
total=0
for arm in ['00','11','01','10']:
    p=root/arm
    d=read(p/'development.json')
    j=read(p/'program.json')
    t=read(root/('timing_'+arm+'.json'))
    s=['0.1B','0.5B'][int(arm[0])]
    need(j['preset']==d['preset']==s and j['arm']==d['arm']==t['arm']==arm)
    need(t['operation']=='build' and 0<t['elapsed']<=900 and t['exit']==0 and not t['timeout'])
    need(sha(p/'program.json')==d['program_sha256'] and j['parent']==d['parent'])
    need(j['proposer_version']==sha(src/'family.py') and j['selector']==sha(src/'choice.hepta'))
    need(j['tree']==d['program']['tree'] and j['reset_tree']==[0,0,2,2])
    need(j['tree']==([1,1970579,3,0] if arm[1]=='1' else j['reset_tree']))
    need(d['training_steps']==d['optimizer_steps']==0 and d['training_windows']==102)
    need(j['original']==table[s]['10']['fp32'])
    need(len(d['candidates'])==16)
    for i in map(str,range(16)):
        need(d['candidates'][i]['sha256']==table[s][i]['fp32'] and table[s][i]['norm']<=256)
    for i in set(j['tree'][2:]):
        f='motion_%02d.f32'%i
        need(sha(p/f)==j['weights'][f]==table[s][str(i)]['fp32'])
        need((p/f).stat().st_size==128*(1+[1024,2048][int(arm[0])]))
        total+=(p/f).stat().st_size
    need(len(j['weights'])==len(set(j['tree'][2:])))
    datasets.add(d['data_sha256'])
    parents.add(j['parent'])
    programs.add(d['program_sha256'])
    print(arm,j['tree'],d['selection_counts'],round(d['selection_cost'],9),
          d['retain']['capture_mse'],d['dense_mac'])
need((len(datasets),len(parents),len(programs))==(1,2,4))
print('bytes',total)

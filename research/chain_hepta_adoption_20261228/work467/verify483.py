"""Check the actual cloud artifact against the CPU rerun. No remote requests."""
from pathlib import Path
import json,hashlib,zlib,base64,math
P=Path(__file__).resolve().parent
def need(ok,name):
    if not ok:raise ValueError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return (P/p).read_bytes()
def decode(p):return json.loads(zlib.decompress(base64.b64decode(read(p),validate=True)))
def report():
    route=json.loads(read('route483.json'))
    need(sha(read('control467.py'))==route['program']=='fba272876e03225e2da129e629b27d165a42a638addeaaec018edfa420ab64e5','control')
    need(sha(read('PLAN467.md'))=='e3ce718d2e9538346142971f0b3a210b0bc43cfdeb52f2e4f9175d7742476fda','protocol')
    p=route['phases']
    old=route['prior']
    for checks in (route['first'],route['recheck']):
        need([j['provider']for j in checks]==['kaggle','colab'] and all(j['rc']==0 for j in checks),'resource evaluation')
        for i,j in enumerate(checks):
            flags=[v for k,v in j['flags']if k=='ready']
            need(bool(flags) and all(b is bool(i)for b in flags),'ready')
    need(old[0]['code']=='COLAB_PROFILE_WALL_LIMIT_EXCEEDED' and old[-1]['code']=='COLAB_RUNTIME_NOT_TASK_OWNED' and old[-1]['success'] is False,'prior attempts')
    need([j['command']for j in p]==['plan','execute','collect','inspect'] and
         [j['state']for j in p]==['PLANNED','REMOTE_TERMINAL','COLLECTED','COLLECTED'],'stages')
    need(len({j['digest'] for j in p+old[1:]})==1 and all(j['provider']=='colab' and j['exit']==0 for j in p),'plan and program')
    need([j['utc']for j in old+p]==sorted(j['utc']for j in old+p),'order')
    receipt=read('control467.b64')
    h=sha(receipt)
    need(h=='d3356e94403f75285a5bd294485ee9544451ee289e239931a1afce9553344cf7','controller readback')
    need(all(j['artifact']==dict(sha256=h,size=len(receipt))and j['success'] is True for j in p[1:]) and
         all(j['outputs']==[h]for j in p[2:]),'remote result')
    c=decode('control467.b64')
    machines={s:decode('../work471/host%d.b64'%s)for s in [2963,2965,2967]}
    need(c['schema']=='P467-cloud-v1' and c['phase']=='complete' and len(c['runs'])==10 and c['source_bytes']==174311,'run')
    need(c['source']==machines[2963]['book'] and len(c['chapters'])==12,'corpus')
    w=json.loads(read('../work470/witness470.json'))
    need(w['book']==c['source']and w['chapters']==sha(b''.join(bytes.fromhex(z)for z in c['chapters'])),'input')
    wt={r['seed']:r for r in w['rows']}
    grid=[(2963,'gru29','A')]+[(s,'gru32',m)for s,group in zip(machines,['ABC','BCA','CAB'])for m in group]
    def key(q):return tuple(q[k]for k in ('seed','name','mode'))
    need([key(q)for q in c['runs']]==grid,'ordered arms')
    fields='seed mode name parameters initial starts_prefixes validation train_log selected final calls updates targets canonical_xy raw_xy starts locations test'.split()
    paired={key(q):q for m in machines.values()for q in m['runs']}
    for q in c['runs']:
        seed,name,m=key(q)
        same=paired[key(q)]
        need(set(q)==set(fields)|{'cpu_ns','wall_ns'}and all(q[f]==same[f] for f in fields),'independent reproduction')
        need(all(q[f]==wt[seed][f]for f in ['starts','starts_prefixes','canonical_xy','locations']),'positions')
        need(q['raw_xy']==wt[seed]['raw_c' if m=='C'else 'canonical_xy'],'layout')
        need(q['targets']==204800 and q['calls']==q['updates']==(400 if m=='C'else 100),'budget')
        need(len(q['validation'])==5 and [i for i,n in q['validation']]==[0,25,50,75,100] and
             min(q['validation'],key=lambda v:v[1])[0]==q['selected']==100,'validation')
        need(q['parameters']==(25544 if name=='gru29'else 29312)and q['initial']!=q['final'],'parameters')
        need(q['cpu_ns']>0 and q['wall_ns']>0 and math.isfinite(q['test']),'metrics')
    return dict(artifact=h,records=len(grid),non_time_fields=fields,validation_points=50,
        selected_updates=[a['updates']for a in c['runs']],training_records_by_unique_stream=len(wt),
        cpu_ns_sum=sum(a['cpu_ns']for a in c['runs']),wall_ns_sum=sum(a['wall_ns']for a in c['runs']),
        cloud={f:c[f]for f in ('python','torch','numpy','threads','retrieval')},
        local={f:machines[2963][f]for f in ('python','torch','numpy','threads')},
        direct_cloud_hcsn=False,cloud_evaluation='PG11 only',whole_book_12_cloud=False,
        prior_outcomes=[old[0]['code'],old[-1]['code']])
if __name__=='__main__':print(json.dumps(report(),indent=2,sort_keys=True))

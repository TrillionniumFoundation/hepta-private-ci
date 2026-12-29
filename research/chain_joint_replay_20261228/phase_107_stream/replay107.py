"""Run fresh offline clients, reusing only captured frames. Cross-check with full integer matrices."""
from pathlib import Path
import collections,hashlib,json,os,runpy,struct,subprocess,sys,tempfile
D=Path(__file__).resolve().parent
def need(v,m):
    if not v:raise ValueError(m)
def h(b):return hashlib.sha256(b).hexdigest()
def data(s):return json.loads((D/s).read_bytes())
def go():
    ref=runpy.run_path(str(D/'whole107.py'))
    recorded=data('whole107.json')
    need(ref['run']()==recorded,'all 45 splits')
    w=data('window.json');entries=recorded['models'][1:]
    need(w['cases']==[list(z)for z in ref['inputs']()],'historic examples')
    need(w['roots']==[m['stages'][6]['manifest'] for m in entries],'fixed root order')
    results=[];ids=set()
    with tempfile.TemporaryDirectory()as tmp:
        cwd=Path(tmp);d=cwd/'state'
        def receive(i,t):
            q='s107'+t+str(i)+'.json'
            frame=data(q);ids.add(frame['job_id'])
            (cwd/q).write_bytes((D/q).read_bytes())
            return sum(len(bytes.fromhex(t))for t in frame['frames'][0])
        def call(op,i):
            run=subprocess.run([sys.executable,'-IBO','client.py','state',op,str(i)],cwd=cwd,capture_output=True)
            need(run.returncode==0,'client '+op+' '+run.stderr.decode()[-115:])
            return json.loads(run.stdout)
        for f in ('client.py','window.json','peer.py'):(cwd/f).write_bytes((D/f).read_bytes())
        for i,m in enumerate(entries):
            target=m['stages'][6]
            size=receive(i,'m')+receive(i,'h')
            a=call('prefix',i)
            need(a==data(f'start{i}.json') and size==a['framed']==863,'prefix')
            need(a['prefix_decisions']==target['decisions']and a['resolved']==target['early']==243,'decision')
            need(a['next_request']=='47455431'+target['second']and a['unresolved']==28,'request')
            need(not(d/target['second']).exists(),'ordered')
        for i,m in enumerate(entries):
            target=m['stages'][6]
            size=receive(i,'l')
            out=call('finish',i)
            need(size==out['supplement']==908,'supplement')
            full=call('reopen',i)
            results.extend((out,full))
            need(out['before']==(None if not i else results[1]),'state old')
            need(out['after']==full=={'root':w['roots'][i],'weight':m['weight'],'decision':m['labels']},'state new')
            need(target['cached']==863+size and target['framed']==863*271+size*28,'bytes')
        results.extend([call('rollback',0),call('reopen',0)])
        need(results[-1]==results[-2]==results[1]and results[1]!=results[3],'rollback')
    journal=[json.loads(l)for l in (D/'journal.jsonl').read_bytes().splitlines()]
    need(results==journal and len(ids)==6,'six real calls')
    def choices(w):
        W=struct.unpack('<771h',w)
        return [max(range(3),key=lambda c:sum(v*x for v,x in zip(W[c::3],u)))for u in ref['inputs']()]
    a,b=map(choices,[ref['raw'][1542:3084],ref['load']()])
    need([h(bytes(a)),h(bytes(b))]==[m['labels']for m in entries],'direct')
    diff=[i for i,(p,q) in enumerate(zip(a,b))if p!=q]
    return dict(sets=2,requests=len(ids),actual_frame_bytes=2*(863+908),whole_version_bytes=1542,first_needed_zero_based=4,
        per_version=dict(prefix=863,more=908,cold_271=259297,whole_cold_271=428722,single_cached=1771,whole_cached=1582),
        changed_rows=diff,labels_used=False,real_independent_operators=0,production=False)
if __name__=='__main__':
    raw=(json.dumps(go(),indent=2,sort_keys=True)+'\n').encode()
    if '--check'in sys.argv:
        need((D/'verified107.json').read_bytes()==raw,'summary');print('PASS',h(raw))
    else:print(raw.decode(),end='')

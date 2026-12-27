"""World generation, plan seal and evaluation are separate invocations."""
from matched import *
import sys
SEED=7753196260127
N=2048
TRAIN='db2f956847b5ba6f5c5180b84c4c20e1e19d603bdee4cb46a7bfa20baa18704e'
PINS={"e6_schedule/task.py":"2a2e8e0d8d6b4ef9a691e7b4aab9da129c527c925c7841d5fdb38274fc1071bd","e6_schedule/schedule_scoring.py":"c787b0f0ee71d5e95510c124a0df9f55e7cf2795f5fc94cfd33d4a77e9a37d0c","actuation_e6/policy.py":"ed817a7733eee5dd6d3584686a824d29b9b568d54034e73c6476f8e42d39b88d","innovation_e6/edits.py":"a93bd83674023619045579efc9b3ad493badcb046b5ab3ccd4bd12be67a56978"}
def setup(b,root,s,src):
    assert __debug__ and sys.dont_write_bytecode and np.__version__=='2.3.5'
    doc=json.loads(bind(s/'train.json',TRAIN))
    assert sha(Path('TRANSFER.zh.md').read_bytes())==doc['protocol']
    for k,h in doc['inputs'].items():bind(s/(k+'.json'),h)
    assert doc['code']==sha(Path('matched.py').read_bytes())
    f=Frozen(b)
    models,_=artifact(f,root,s)
    assert doc['digests']=={k:sha(pack(v)) for k,v in models.items()}
    for n,h in PINS.items():bind(src/n,h)
    sys.path.insert(0,str(src/'e6_schedule'))
    import task as api
    assert sha(Path(api.worlds.__file__).read_bytes())=='12f219fd3ede5261756eb2fac4ab3b9601362e5000c7bd0ae2aa1425dfc9203d'
    assert api.E6==f.e.PARENT_PIN[1] and 'nominal_raw' not in api.MODEL
    assert pack(api.MODEL)==pack({k:v for k,v in f.parent.items() if k!='nominal_raw'})
    w=WorldBank(f)
    actors={k:w.Policy({i:a for i,a in obj.items() if i!='nominal_raw'}) for k,obj in models.items()}
    return api,w,actors
def runs(api,w):
    obs=api.worlds.sample(SEED,N,'independent-gain')
    shifted=[next(api.orbit(p,True)) for p in obs]
    def key(p):return sha(pack({k:p[k] for k in api.worlds.DOMAIN}))
    orig=set(key(o['public']) for g,o,pre in w.entries.values())
    for k,panel in [('iid',obs),('stress',shifted)]:
        signs=list(map(key,panel))
        info=dict(n=len(panel),unique=len(set(signs)),overlap=sum(v in orig for v in signs),hash=sha(pack(signs)))
        yield k,panel,info
def collect(api,w,actors,s,trial=False):
    n=N if not trial else 4
    meta=dict(training=TRAIN,source=sha(Path(__file__).read_bytes()),seed=SEED,panels={},active=False)
    for name,panel,info in runs(api,w):
        start=time.process_time()
        cnt=Counter()
        states=Counter()
        relative=Counter()
        path=s/(name+'.jsonl.gz')
        if trial:stream=io.BytesIO()
        else:stream=path.open('xb')
        with stream, gzip.GzipFile(fileobj=stream,mode='wb',mtime=0,compresslevel=3) as out:
            for j,p in enumerate(panel[:n]):
                rows={}
                for key,actor in actors.items():
                    t=api.present(p,actor)
                    st,dec,term=api.check(p,t)
                    states[key]+=len(st)
                    if key=='E6':
                        assert t==api.present(p)
                        base=t
                    cnt[key]+=int(t!=base)
                    if key=='sparse':ref=t
                    rows[key]=api.trace_dump(t)
                for key,r in rows.items():relative[key]+=int(r!=rows['sparse'])
                out.write(pack(rows))
                if (j+1)%256==0:print(name,j+1,flush=True)
        if trial:continue
        info.update(actions=sha(path.read_bytes()),states=dict(states),vs_E6=dict(cnt),vs_sparse=dict(relative),
                    cpu_s=time.process_time()-start)
        meta['panels'][name]=info
    if not trial:print(dump(s/'plans.json',meta))
    else:print('development pass')
def main():
    b,root,s,src=map(Path,sys.argv[1:5])
    api,w,actors=setup(b,root,s,src)
    assert sys.argv[5]=='run'
    collect(api,w,actors,s)
if __name__=='__main__':main()

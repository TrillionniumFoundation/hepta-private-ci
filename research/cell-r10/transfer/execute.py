from learn import *
from data import load,Tool,key,check
from training import extra
from native import build,make
import tempfile,time
def flow(pk):
    class Ask(pk.Node):
        def post(self,s,*rest):
            x,docs=s['tool'].cheap(s['q'],s['pool']);s['docs']=docs
            if s['policy'](x):return 'rerank'
            s['result']=docs[0];return 'done'
    class Run(pk.Node):
        def post(self,s,*rest):s['result']=s['paid'](s['q'],s['docs'])
    start=Ask()
    start-'rerank' >> Run()
    start-'done' >> pk.Node()
    return pk.Flow(start)
def execute(d,k,part,stage,pk,h,f,writer):
    weights=train(d,k);m,tree,border,fixed=weights
    u=get(d,k+part);predict=make(h,f,m)
    raw=predict(u['docs'])
    error=np.max(np.abs(m.decision_function(u['docs'])-raw))
    assert error<1e-10
    cut=set(get(d,k+'train')['h'])|set(get(d,k+'test')['h'])
    docs,tasks,stat=load(d,k,part,True);engine=Tool(docs)
    assert len(tasks)==len(u['h'])
    tests=[i for i,t in enumerate(tasks) if key(t[1])not in cut]
    pay=[0]
    def rerank(q,pool):
        pay[0]+=1
        return pool[np.argmax(predict(extra(engine,q,pool)))]
    def route(x):
        y=f['buy'](int(x[0]),int(border)+1);assert y in (0,1);return y
    dispatch=flow(pk)
    # Crossover order. Independent training of the full-call control is unnecessary.
    outputs={};order=['hia','pocket_fit','pocket_full','pocket_gap','pocket_tree']
    for rep in range(2):
        for mode in (order if rep==0 else list(reversed(order))):
            policy={'hia':route,'pocket_fit':lambda x:int(x[0]<=border),'pocket_full':lambda x:1,'pocket_gap':lambda x:int(x[0]<=52698),'pocket_tree':lambda x:int(tree.predict(np.array([x]))[0]>.02)}[mode]
            times=[];pay[0]=0;pred=[];wins=0
            for i in tests:
                _,q,_,pool,correct=tasks[i]
                start=time.perf_counter_ns()
                if mode=='hia':
                    x,ids=engine.cheap(q,pool);ans=rerank(q,ids)if policy(x)else ids[0]
                else:
                    s=dict(q=q,pool=pool,tool=engine,policy=policy,paid=rerank)
                    dispatch.run(s);ans=s['result']
                times.append(time.perf_counter_ns()-start)
                wins+=int(ans in {engine.idx[a]for a in correct});pred.append(ans)
            if mode in outputs:assert outputs[mode]==pred
            outputs[mode]=pred
            ref={'hia':'newfit','pocket_fit':'newfit','pocket_full':'newall','pocket_gap':'newgap','pocket_tree':'tree'}[mode]
            row=next(x for x in csv.DictReader((p/(k+part+'-metrics.csv')).open())if x['mode']==ref)
            assert (len(tests),pay[0],wins)==tuple(int(row[j])for j in ['n','calls','hits'])
            entry=[k,mode,rep,len(tests),pay[0],wins,len(tests)-wins,round(wins-.02*pay[0],2),border,len(raw),error,*np.percentile(times,[50,95,99]).astype(int),sum(times),hashlib.sha256(np.array(pred,dtype='<u4').tobytes()).hexdigest()]
            writer.writerow(entry);stage.flush();print(*entry[:9],flush=True)
        assert outputs['hia']==outputs['pocket_fit']
if __name__=='__main__':
    d=Path(sys.argv[1]).resolve();check(d)
    b=(d/'pocketflow.py').read_bytes();assert hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()=='0b71858bfb9c0d8d02c5eb0b692d8b788af342e3'
    import types
    pk=types.ModuleType('pocket');exec(compile(b,'pocketflow.py','exec'),pk.__dict__)
    with tempfile.TemporaryDirectory()as tmp,(p/'lazy.csv').open('w')as stage:
        h,f=build(Path(tmp));w=csv.writer(stage,lineterminator='\n')
        w.writerow('task method rep n calls hits errors net threshold candidates max_logit_error median_ns p95_ns p99_ns sum_ns output_sha'.split())
        for name,part in [('wiki','dev'),('ins','valid')]:execute(d,name,part,stage,pk,h,f,w)

"""Matched-budget evolution and fresh held-out deployment, with independent public and owner processes."""
import collections,contextlib,gzip,hashlib,json,math,os,random,subprocess,sys,time
from fractions import Fraction
from pathlib import Path
from game import N_FEATURES,TEST,digest,encoded,open_value,proposed,save,seed_from
from prepare import prepare
S=Path(__file__).resolve().parent
W=Path(sys.argv[2]).resolve()
REG=open_value(S/'REGISTRATION.json')
for name,pin in REG['sources'].items():assert digest((S/name).read_bytes())==pin

def stable_random(*names):
    return seed_from(bytes.fromhex(REG['design_randomness']),*names)
def initial(kind):return stable_random('initial',kind).sample(range(N_FEATURES),N_FEATURES)
def scores(a,b):
    wins=sum(x>y for x,y in zip(a,b,strict=True));losses=sum(x<y for x,y in zip(a,b,strict=True))
    n=wins+losses
    return dict(wins=wins,losses=losses,ties=len(a)-n,sign_one_sided=str(Fraction(sum(math.comb(n,t) for t in range(wins,n+1)),2**n)))
class Study:
    def __init__(self,where,phase,pins):
        self.where=where;self.phase=phase;self.calls=collections.Counter();self.timing=collections.Counter()
        self.raw=(where/'ACTUAL.jsonl.gz').open('xb');self.log=gzip.GzipFile(fileobj=self.raw,mode='wb',mtime=0)
        self.workers={}
        for role,folder,fn,pin in [('public','public','WORLDS.json',pins['public']),('owner','owner','WORLD-OWNERS.json',pins['private'])]:
            cmd=['/usr/bin/bwrap','--clearenv','--die-with-parent','--unshare-user','--unshare-pid','--unshare-ipc',
                 '--unshare-uts','--ro-bind','/usr','/usr','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--dev','/dev',
                 '--tmpfs','/tmp','--dir','/source','--ro-bind',str(where/folder),'/data']
            for file in ['actors.py','game.py','functions.py']:cmd.extend(['--ro-bind',str(S/file),'/source/'+file])
            cmd+=['--chdir','/source','/usr/bin/python3','-I','-B','/source/actors.py',role,'/data/'+fn,pin]
            self.workers[role]=subprocess.Popen(cmd,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=1)
    def get(self,role,op,items,case,**kw):
        p=self.workers[role];data=dict(op=op,items=items,**kw)
        p.stdin.write(encoded(data).decode()+'\n');p.stdin.flush();line=p.stdout.readline()
        if not line:raise RuntimeError(str(p.stderr.read()))
        out=json.loads(line);assert len(out['values'])==len(items) and out['op']==op
        self.calls[op]+=len(items);self.timing[op]+=out['cpu_ns']
        self.log.write(encoded(dict(case=case,role=role,request=data,response=out))+b'\n')
        return out['values']
    def evaluate(self,order,ids,case):
        which=self.get('public','plan',[[i] for i in ids],case,order=order)
        raw=self.get('owner','acquire',list(zip(ids,which)),case)
        posterior=self.get('public','select',list(zip(ids,which,raw)),case)
        named=self.get('public','selected_run',[(i,res[0]) for i,res in zip(ids,posterior)],case)
        truth=self.get('owner','adjudicate',[[i] for i in ids],case)
        return sum(x==y for x,y in zip(named,truth,strict=True))
    def inner(self,theta,panel,case):
        pol=initial('fresh-task-policy');points=[];history=[]
        for j in range(2):
            options=[pol]+proposed(theta,pol,2*j,2)
            observed=[self.evaluate(opt,panel['cal'+str(j)],case+f'/update{j}/candidate{k}') for k,opt in enumerate(options)]
            best=max(range(3),key=lambda k:observed[k]);pol=options[best]
            points.append(self.evaluate(pol,panel['eval'],case+f'/deployed{j}'))
            history.append(dict(options=options,calibration=observed,choice=best))
        return dict(area=sum(points),final=points[-1],after_updates=points,history=history)
    def finish(self):
        for w in self.workers.values():w.stdin.close()
        for name,w in self.workers.items():
            if w.wait(timeout=15)!=0:raise RuntimeError((name,w.stderr.read()))
            w.stdout.close();w.stderr.close()
        self.log.close();self.raw.flush();os.fsync(self.raw.fileno());self.raw.close()

def one_phase(name):
    w=W/name;pin=prepare(w,name);assert pin['seed_commitment']==REG['seeds'][name]
    save(w/'PREPARED.json',pin);return w,pin,open_value(w/'PANELS.json',pin['panels'])
def develop():
    W.mkdir();elite=initial('root-operator');line=[elite];gens=[]
    for g,phase in enumerate(['dev1','dev2']):
        w,pin,panels=one_phase(phase);work=Study(w,phase,pin)
        offset=stable_random('outer',g).randrange(N_FEATURES)
        candidates=[elite]+proposed(elite,elite,offset,4);assert len({tuple(u) for u in candidates})==5
        profiles=[]
        for k,theta in enumerate(candidates):
            episodes=[work.inner(theta,panel,'g'+str(g)+'/'+str(k)+'/'+panel['family']) for panel in panels]
            profiles.append(dict(episodes=episodes,area=sum(t['area'] for t in episodes),final=sum(t['final'] for t in episodes)))
        chosen=max(range(len(candidates)),key=lambda k:(profiles[k]['area'],profiles[k]['final']))
        elite=candidates[chosen];line.append(elite);work.finish()
        ix=dict(generation=g+1,parent=line[-2],children=candidates[1:],offset=offset,profiles=profiles,chosen=chosen,elite=elite,
                counters=work.calls,timing=work.timing,log=digest((w/'ACTUAL.jsonl.gz').read_bytes()),reference=pin)
        gens.append(save(w/'GENERATION.json',ix))
    print('ELITES',save(W/'FROZEN-ELITES.json',dict(generations=gens,orders=line,initial_task_policy=initial('fresh-task-policy'),heldout_worlds_observed=0)),line,flush=True)
def deploy():
    frozen=open_value(W/'FROZEN-ELITES.json',sys.argv[3]);assert frozen['heldout_worlds_observed']==0
    w,pin,panels=one_phase('heldout');work=Study(w,'heldout',pin);results=[];rollup=collections.defaultdict(list)
    for panel in panels:
        key=panel['family']+'/'+str(panel['episode']);arms={};base=work.evaluate(initial('fresh-task-policy'),panel['eval'],key+'/initial')
        theta0=stable_random('ordinary',key).sample(range(N_FEATURES),N_FEATURES)
        for name,order in zip(['G0','G1','G2','ordinary_random'],frozen['orders']+[theta0],strict=True):
            arms[name]=work.inner(order,panel,key+'/'+name)
        bayes=[7]+[i for i in range(N_FEATURES) if i!=7]
        best=work.evaluate(bayes,panel['eval'],key+'/ordinary-direct')
        for name,v in arms.items():rollup[name].append(v['area']-2*base)
        results.append(dict(family=panel['family'],index=panel['episode'],initial=base,ordinary_direct=best,arms=arms))
    work.finish()
    compare={}
    for a,b in [('G1','G0'),('G2','G1'),('G2','G0'),('G2','ordinary_random')]:
        delta={f:sum(r['arms'][a]['area']-r['arms'][b]['area'] for r in results if r['family']==f) for f in TEST}
        v=scores(rollup[a],rollup[b]);v['family_deltas']=delta
        v['passed']=min(delta.values())>=0 and sum(x>0 for x in delta.values())>=2 and Fraction(v['sign_one_sided'])<=Fraction(1,40)
        compare[a+'__'+b]=v
    unique=len(set(tuple(x) for x in frozen['orders']))==3
    gate=unique and compare['G1__G0']['passed'] and compare['G2__G1']['passed']
    digest_rows=save(w/'DEPLOYED.json',results);summary=dict(registered_source=REG['protocol'],frozen=sys.argv[3],profiles=digest_rows,
       equal_budget_update_areas={name:sum(x['arms'][name]['area'] for x in results) for name in rollup},
       ordinary_direct_one_pass=sum(x['ordinary_direct'] for x in results),initial_one_pass=sum(x['initial'] for x in results),
       comparisons=compare,distinct_elites=unique,gate=gate,counters=work.calls,timing=work.timing,reference=pin,log=digest((w/'ACTUAL.jsonl.gz').read_bytes()))
    print('RESULT',save(W/'RESULT.json',summary),summary['equal_budget_update_areas'],gate,flush=True)
if __name__=='__main__':{'develop':develop,'deploy':deploy}[sys.argv[1]]()

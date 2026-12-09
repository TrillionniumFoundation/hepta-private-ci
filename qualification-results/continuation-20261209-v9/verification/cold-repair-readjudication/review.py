"""Separate real cold choices from two new independent owner batteries for retained software menus."""
import ast, collections, hashlib, json, math, os, random, re, shutil, subprocess, sys, time
from fractions import Fraction
from pathlib import Path
S=Path(__file__).resolve().parent
W=Path(sys.argv[2]).resolve()
REPO=S.parents[2]/"hepta-system-benefit-controls-20261209-v1/external"
sys.path.insert(0,str(REPO))
from experiments.verification_cell_verify1 import software_tasks as tasks
from public_witness import public_witness

def sha(x):return hashlib.sha256(x).hexdigest()
def read(p,expect=None):
    b=p.read_bytes()
    if expect:assert sha(b)==expect
    return json.loads(b)
def write(p,obj):
    b=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    return sha(b)
def load():
    return (read(S.parent/'QWEN-WITNESS-REPAIR-PUBLIC.json','515e884efb06e9da33bde36c8381d56c69770c31b07e94c4f596a858b6adbd52'),read(S.parent/'QWEN-WITNESS-REPAIR-SEALED.json','d2eb994501b68b2d6ef91e1c4802eb39d31ff2b9964bacaf9f01c6f978eba87e'))
def run(source,xx):
    p=json.dumps(dict(source=source,inputs=xx),separators=(',',':'));start=time.monotonic_ns()
    z=subprocess.run([sys.executable,'-I','-S','-c',tasks.CHILD],input=p,text=True,capture_output=True,timeout=8)
    return dict(returncode=z.returncode,stderr=z.stderr,stdout=json.loads(z.stdout) if z.returncode==0 else z.stdout,wall_ns=time.monotonic_ns()-start,source=sha(source.encode()),input=sha(json.dumps(xx,separators=(',',':')).encode()))
def seal():
    W.mkdir();menus,scores=load();agent={d['task']:d for d in scores['decisions']}
    assert scores['labels_observed']==0 and sha((S/'public_witness.py').read_bytes())==read(S/'ORIGINAL-ADOPTED.json')['witness_sha256']
    records=[];out=[]
    for m in menus:
        t=m['request_id'];d=agent[t];v={c['candidate_id']:c['view'] for c in m['candidates']};spec=v['program.left']['specification'];w=public_witness(spec)
        assert v['program.right']['specification']==spec
        src={k:x['source'] for k,x in v.items()};src['compiler']=w.canonical_source
        srcids={c['evidence']:c['side'] for c in d['candidates']};chosen={k:srcids[d['selection'][k]] for k in ['frozen','ordinary']}
        passed={}
        for a,k in chosen.items():
            obs=run(src[k],[w.arguments]);passed[a]=obs['stdout']==[{'value':w.expected}]
            records.append(dict(task=t,arm=a,selected=k,arguments=w.arguments,expected=w.expected,returned=obs,passed=passed[a]))
        k=chosen['frozen'];other=next(n for n in v if n!=k)
        arms={'frozen':k,'swap':k if passed['frozen'] else other,'repair':k if passed['frozen'] else 'compiler',
              'ordinary_repair':chosen['ordinary'] if passed['ordinary'] else 'compiler','compiler':'compiler'}
        out.append(dict(task=t,arms=arms,chosen=chosen,specification=spec,implementations=src))
    print('SEALED',write(W/'CHOICES.json',out),write(W/'PROBES.json',records),len(records),flush=True)

def parse(spec):
    nums=list(map(int,re.findall(r'-?\d+',spec)))
    if spec.startswith('Compute'):return 'affine_clip',dict(zip(['a','b','lo','hi'],nums,strict=True))
    if spec.startswith('Count'):return 'interval_count',dict(zip(['lo','hi'],nums,strict=True))
    if spec.startswith('Return the first'):return 'stable_unique',{'limit':nums[0]}
    if spec.startswith('Return the sums'):return 'window_sum',{'width':nums[0]}
    tok=ast.literal_eval(re.search(r"'[^']*'",spec).group())
    return ('split_clean',{'sep':tok}) if spec.startswith('Split') else ('remove_prefix',{'prefix':tok})
def battery(f,p,r,b):
    if f=='affine_clip':
        a,v,lo,hi=[p[k] for k in ('a','b','lo','hi')]
        xs=[(edge-v+delta)/a for edge in (lo,hi,0) for delta in (0,-1,1)]+[-1,0,1]
        xs += [r.randrange(-150,151)/4 for _ in range(9+2*b)]
    elif f=='interval_count':
        lo,hi=p['lo'],p['hi'];pool=list(range(lo-2,hi+3))
        xs=[[],[lo],[hi],pool,[lo,lo,hi,hi],[(lo+hi)//2],pool[::-1]]+[r.choices(pool,k=r.randrange(1,20)) for _ in range(8+b)]
    elif f=='stable_unique':
        n=p['limit'];rg=list(range(n+3));r.shuffle(rg);v=r.randint(2,8)
        xs=[[],[v],[v,v],[v,v,v],rg,rg[:n-1],rg[:n],rg+rg,[3,1,1,2],[1,1,2,2],list(reversed(rg))]+[r.choices(range(-6,7),k=r.randrange(1,25)) for _ in range(5+b)]
    elif f=='window_sum':
        n=p['width'];v=r.choices(range(-9,10),k=n+5)
        xs=[[],[1],v[:n-1],v[:n],v[:n+1],v[:n+2],v,[0]*n,[1]*n]+[r.choices(range(-6,7),k=n+r.randrange(-2,4)) for _ in range(3+b)]
    elif f=='split_clean':
        sep=p['sep'];words=[' aB ','C','  ','','a','ABC','Delta','X','ZY']
        xs=['',sep,sep*3,sep.join(['a','a']),sep.join(['a','b','c','d']),sep.join(words),sep.join(words[::-1])]+[sep.join(r.choices(words,k=r.randrange(1,11))) for _ in range(7+b)]
    else:
        pre=p['prefix'];words=['',pre,pre*2,'X'+pre,pre+'X',pre[0]+'Y',pre.swapcase(),pre*2+'Q','A']
        xs=[[],[''],[pre],['',pre],words,words[::-1]]+[r.choices(words,k=r.randrange(1,11)) for _ in range(7+b)]
    return [[x] for x in xs]
def signed(x,y):
    w=sum(a>b for a,b in zip(x,y,strict=True));l=sum(a<b for a,b in zip(x,y,strict=True));n=w+l
    return [w,l,len(x)-n,str(Fraction(sum(math.comb(n,j) for j in range(w,n+1)),2**n))]
def adjudicate():
    rows=read(W/'CHOICES.json',sys.argv[3]);seed=(S/'OWNER-SEED.bin').read_bytes();r=random.Random(seed);out=[];bats=[];aggreg={}
    for i in range(2):
        tall=collections.defaultdict(list);families=collections.defaultdict(collections.Counter)
        for d in rows:
            f,p=parse(d['specification']);xx=battery(f,p,r,i);exp=[{'value':tasks.reference(f,p,a)} for a in xx]
            bats.append(dict(task=d['task'],battery=i,family=f,inputs=xx,parameters=p,expected=exp))
            for arm,k in {**d['arms'],'census_left':'program.left','census_right':'program.right'}.items():
                obs=run(d['implementations'][k],xx);ok=obs['stdout']==exp
                tall[arm].append(ok);families[f][arm]+=int(ok);out.append(dict(task=d['task'],battery=i,arm=arm,selected=k,observed=obs,ok=ok))
        aggreg[str(i)]=dict(success={k:sum(v) for k,v in tall.items()},families=families,repair_comparisons={k:signed(tall['repair'],tall[k]) for k in ['swap','ordinary_repair','compiler']})
    q=write(W/'OWNER-BATTERIES.json',bats);o=write(W/'OWNER-RETURNS.json',out)
    res={'seen_original_menus':24,'old_physical_qwen_forwards':96,'new_model_forwards':0,'actual_probe_children':len(read(W/'PROBES.json')),'actual_selected_children':240,'actual_census_children':96,'program_input_evaluations':sum(len(x['inputs']) for x in bats)*7,'observer_batteries':q,'returns':o,'choices':sys.argv[3],'seed_sha':sha(seed),'aggregate':aggreg}
    print('RESULT',write(W/'RESULT.json',res),{k:v['success'] for k,v in aggreg.items()},flush=True)
if __name__=='__main__':{'seal':seal,'score':adjudicate}[sys.argv[1]]()

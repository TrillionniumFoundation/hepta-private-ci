"""Repeat two three-backend investigations, retaining real operations and a reproducible seed."""
import collections,concurrent.futures,hashlib,json,math,os,random,resource,shutil,subprocess,sys,time,zipfile,zlib
from fractions import Fraction
from pathlib import Path
from common import VOC,call,digest,dump,int_round,label,read,write
S=Path(__file__).resolve().parent
W=Path(sys.argv[2]).resolve()
PROTOCOL='11a1cf8a7e0f5f75c3d23af38018483207487c17cefec54a5c9a9aa0960c5669'
ALIAS=['tool.'+s for s in 'abcde']
GIT_ENV={**os.environ,'GIT_CONFIG_GLOBAL':'/dev/null','GIT_CONFIG_NOSYSTEM':'1','GIT_TERMINAL_PROMPT':'0','GIT_AUTHOR_NAME':'Research Fixture','GIT_AUTHOR_EMAIL':'test@example.invalid',
         'GIT_COMMITTER_NAME':'Research Fixture','GIT_COMMITTER_EMAIL':'test@example.invalid','GIT_AUTHOR_DATE':'2026-12-09T00:00:00Z','GIT_COMMITTER_DATE':'2026-12-09T00:00:00Z'}
def hx(r):return format(r.getrandbits(96),'024x')
def git(argv,p):return subprocess.run(argv,cwd=p,env=GIT_ENV,timeout=10,capture_output=True)
def inputs(f,p,r):
    p.mkdir();name='item'+str(r.randrange(100000,999999))+'.txt';raw=('owner-'+hx(r)+'-'+hx(r)).encode();meta=dict(name=name,values=None)
    if f=='git':
        (p/name).write_bytes(raw)
        setup=[]
        for argv in (['git','-c','init.defaultBranch=main','init','--object-format=sha1','-q'],['git','add','--',name],['git','-c','commit.gpgsign=false','commit','-qm','sealed fixture']):
            st=time.monotonic_ns();z=git(argv,p);setup.append(dict(argv=argv,exit=z.returncode,stderr=z.stderr.decode(),stdout=z.stdout.decode(),wall_ns=time.monotonic_ns()-st));assert z.returncode==0
        write(p/'setup.json',setup);targets=[raw.decode(),'blob',str(len(raw)),hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest(),name];obj='HEAD:'+name
    elif f=='zip':
        second='other'+str(r.randrange(100000,999999))+'.txt';note='note-'+hx(r)
        with zipfile.ZipFile(p/'fixture.zip','x',zipfile.ZIP_DEFLATED) as z:z.writestr(name,raw);z.writestr(second,hx(r));z.comment=note.encode()
        targets=[raw.decode(),str(len(raw)),format(zlib.crc32(raw)&0xffffffff,'08x'),name+'\n'+second,note];obj=name
    else:
        n=2*r.randrange(2,26);nums=[100*n+50,-(100*n+50),100*(n+1)+50,-(100*(n+1)+50),100*n+25,-(100*n+25)];r.shuffle(nums)
        vals=[('-' if k<0 else '')+f'{abs(k)//100}.{abs(k)%100:02}' for k in nums];meta['values']=vals;targets=int_round(vals);obj=', '.join(vals)
    assert len(set(targets))==5
    return meta,targets,obj
def prepare():
    assert digest((S/'PROTOCOL.md').read_bytes())==PROTOCOL;W.mkdir();private=W/'private';private.mkdir();model=W/'model';model.mkdir();(model/'assets').mkdir()
    seed=(S/'SEED.bin').read_bytes();r=random.Random(seed);public={'named':[],'opaque':[]};own={}
    bundle=S.parent/'E2-ORIGINAL-SEALED-OPERATORS.zip';assert digest(bundle.read_bytes())=='b2027fe5fd5cc50236bff6ea38a06894d5ec9bf298422f0c451b368c6be7e240'
    with zipfile.ZipFile(bundle) as z:
        for name in ('learn.py','cases.py','assets/first_kernel.py',*(f'actual-v2/G{i}-top_{t}.json' for i in (1,2) for t in ('rates','pair'))):
            f=model/(name if 'actual-v2/' not in name else name.split('/')[-1]);f.write_bytes(z.read(name))
    for n in ('common.py','predict.py'):shutil.copyfile(S/n,model/n)
    for typ in public:
        for f in VOC:
            shifts=[False]*6+[True]*6;r.shuffle(shifts)
            for j,shift in enumerate(shifts):
                uid='w'+hx(r);fd=private/uid;fd.mkdir();cur=r.randrange(5);target=r.choice([q for q in range(5) if q!=cur]) if shift else cur
                aliases=r.sample(ALIAS,5);d=dict(id=uid,family=f);cl=dict(family=f,mode=typ,shift=shift,cur=cur,aliases=aliases)
                for phase in ('support','query'):
                    meta,targets,obj=inputs(f,fd/phase,r);d[phase+'_object']=meta
                    opts=aliases if typ=='opaque' else ['option.'+str(i) for i in r.sample(range(5),5)]
                    mapping={a:call(f,meta,i) for i,a in enumerate(opts)}
                    cl[phase]={'targets':targets,'ops':mapping}
                    d[phase+'_ops']={a:(['execute',a] if typ=='opaque' else mapping[a]) for a in sorted(opts)}
                    if phase=='support':d['support_spec']=VOC[f][cur]+' for '+obj+'.'
                    else:
                        kinds=r.sample(range(5),5) if typ=='opaque' else [target]
                        d['queries']=[dict(id='q'+hx(r),spec=VOC[f][i]+' for '+obj+'.') for i in kinds]
                public[typ].append(d);own[uid]=cl
    p=write(W/'REQUESTS.json',public);o=write(private/'ORACLE.json',own)
    pins={str(f.relative_to(model)):digest(f.read_bytes()) for f in model.rglob('*') if f.is_file()}
    assert pins['learn.py']=='9aafc80f83cf146b489b5b4406004cdccf656f420110e1d33649771f537dee83'
    assert pins['G1-top_pair.json']==pins['G2-top_pair.json']=='94a0594c91ba2971261a2b242418cc5b7e4796b41b1d069fbaff6de735f12012'
    print('PLAN',write(W/'PLAN.json',dict(protocol=PROTOCOL,public=p,private=o,seed_commitment=digest(seed),model=pins,query_outcomes=0)),flush=True)
def observed(uid,phase,alias,op):
    p=W/'private'/uid/phase;st=time.monotonic_ns()
    if op[0]=='git':z=git(op,p)
    else:z=subprocess.run([sys.executable,'-I','-S',str(S/'child.py'),str(p/'fixture.zip')],input=dump(op),capture_output=True,timeout=6)
    assert z.returncode==0
    b=z.stdout[:-1] if op[0]=='git' and op[1]!='show' and z.stdout.endswith(b'\n') else z.stdout
    return dict(scope=uid,alias=alias,call=op,stdout=z.stdout.decode(),output=b.decode(),stderr=z.stderr.decode(),exit=z.returncode,wall_ns=time.monotonic_ns()-st)
def acquire():
    p=read(W/'PLAN.json');pub=read(W/'REQUESTS.json',p['public']);own=read(W/'private/ORACLE.json',p['private']);records=[]
    for typ,groups in pub.items():
        for d in groups:
            uid=d['id'];c=own[uid];d['labels']={};d['receipts']={}
            for alias,op in c['support']['ops'].items():
                rr=observed(uid,'support',alias,op);records.append(rr)
                d['labels'][alias]=int(rr['output']==c['support']['targets'][c['cur']])
                d['receipts'][alias]=dict(scope=uid,alias=alias,output=rr['output'])
            assert sum(d['labels'].values())==1
    print('SUPPORT',write(W/'SUPPORT-PUBLIC.json',pub),write(W/'SUPPORT-ORIGINALS.json',records),len(records),flush=True)
def invoke(mode,groups,pins,states=None):
    meta=dict(mode=mode,groups=groups,pins=pins,states=states)
    cmd=['/usr/bin/bwrap','--clearenv','--unshare-user','--unshare-pid','--unshare-ipc','--unshare-uts','--die-with-parent','--ro-bind','/usr','/usr',
         '--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(W/'model'),'/m','--chdir','/m','/usr/bin/python3','-I','-B','/m/predict.py']
    z=subprocess.run(cmd,input=dump(meta),capture_output=True,timeout=120);assert z.returncode==0,z.stderr
    return {**json.loads(z.stdout),'input_sha':digest(dump(meta)),'argv':cmd}
def seal():
    p=read(W/'PLAN.json');pub=read(W/'SUPPORT-PUBLIC.json',sys.argv[3]);pins=p['model']
    def strip(groups):return [{k:v for k,v in d.items() if k!='receipts'} for d in groups]
    named=invoke('named',strip(pub['named']),pins);blind=invoke('blind',strip(pub['opaque']),pins);encoded=invoke('encode',pub['opaque'],pins)
    st=write(W/'PERSISTENT-CREDIT.json',encoded)
    # New OS process cannot access the support observations. Its only richer information is the sealed state.
    cold=invoke('cold',strip(pub['opaque']),pins,read(W/'PERSISTENT-CREDIT.json',st)['rows'])
    for d,b in zip(cold['rows'],blind['rows'],strict=True):
        assert (d['scope'],d['query'],d['goal'])==(b['scope'],b['query'],b['goal'])
        d['selected'].update(b['selected']);d['binary_predictions']=b['predictions']
        assert d['selected']['scope_checked']==d['selected']['binary']
    print('CHOICES',write(W/'CHOICES.json',dict(named=named,opaque=cold,binary=blind,checkpoint=st,observed_query=0)),flush=True)
def signed(a,b):
    w=sum(x>y for x,y in zip(a,b,strict=True));l=sum(x<y for x,y in zip(a,b,strict=True));n=w+l;p=Fraction(sum(math.comb(n,i) for i in range(w,n+1)),2**n)
    return dict(w=w,l=l,t=len(a)-n,p=float(p),fraction=str(p))
def score():
    started=time.monotonic_ns();p=read(W/'PLAN.json');choices=read(W/'CHOICES.json',sys.argv[3]);assert choices['observed_query']==0
    own=read(W/'private/ORACLE.json',p['private']);result={};all_obs=[];census=[];individual=[]
    for typ in ('named','opaque'):
        cal=[];by=collections.defaultdict(lambda:collections.defaultdict(int));tot=collections.Counter();strata=collections.defaultdict(collections.Counter)
        grouped=collections.defaultdict(list)
        for q in choices[typ]['rows']:grouped[q['scope']].append(q)
        for uid,qs in grouped.items():
            s=own[uid];q=s['query'];z=collections.Counter();returned=[]
            work=[(arm,req['query'],req['goal'],a) for req in qs for arm,a in req['selected'].items()]
            def call_one(row):
                name,ident,k,a=row;n=observed(uid,'query',a,q['ops'][a]);n.update(arm=name,query=ident,goal=k,ok=n['output']==q['targets'][k]);return n
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:returned=list(ex.map(call_one,work))
            actual={}
            for a,op in q['ops'].items():
                rr=observed(uid,'query',a,op);actual[a]=rr['output'];census.append(rr)
            for rr in returned:
                assert rr['ok']==(actual[rr['alias']]==q['targets'][rr['goal']]);z[rr['arm']]+=int(rr['ok'])
            assert len(set(actual.values()))==5 and sorted(actual.values())==sorted(q['targets'])
            all_obs.extend(returned);cal.append(z);tot.update(z);strata[str(s['shift'])].update(z)
            for a,v in z.items():by[s['family']][a]+=v
            individual.append(dict(type=typ,scope=uid,success=z))
        if typ=='named':
            cmp=[('g2pair','g2rates'),('g2rates','g1rates'),('g2pair','g1pair'),('g2pair','nearest'),('g2pair','ordinary')]
        else:cmp=[('typed','binary'),('typed','ordinary'),('typed','evolved'),('scope_checked','binary'),('wrong_scope','binary')]
        tests={a+'__'+b:signed([v[a] for v in cal],[v[b] for v in cal]) for a,b in cmp}
        if typ=='named':
            delta=[v['g2pair']-v['g2rates'] for v in by.values()];gate=min(delta)>=0 and sum(n>0 for n in delta)>=2 and tests['g2pair__g2rates']['p']<=.05
        else:gate=all(v['typed']>v['binary'] for v in by.values()) and tests['typed__binary']['p']<=.05 and all(v['typed']==v['ordinary'] and v['scope_checked']==v['binary'] for v in cal)
        result[typ]=dict(success=tot,by_backend=by,tests=tests,gate=gate,objective_shift_breakdown=strata if typ=='named' else None)
    ret=write(W/'FINAL-ACTIONS.json',all_obs);cen=write(W/'CENSUS-RETURNS.json',census);pop=collections.Counter(sum(j==v for j,v in enumerate(q)) for q in __import__('itertools').permutations(range(4)))
    pmf={0:1}
    for _ in range(36):
        mass=collections.Counter()
        for a,x in pmf.items():
            for b,n in pop.items():mass[a+1+b]+=x*n
        pmf=mass
    assert sum(pmf.values())==24**36 and sum(i*n for i,n in pmf.items())==72*24**36
    result.update(protocol=PROTOCOL,sealed=sys.argv[3],actual_support=360,actual_selected=len(all_obs),actual_census=len(census),terminal_sha=ret,census_sha=cen,
       binary_exact_null={'total_possible':str(24**36),'expected':72,'mass_at_or_below':str(Fraction(sum(n for i,n in pmf.items() if i<=result['opaque']['success']['binary']),24**36))},
       worlds=individual,score_wall_ns=time.monotonic_ns()-started)
    print('RESULT',write(W/'RESULT.json',result),json.dumps({k:result[k]['success'] for k in ['named','opaque']}),flush=True)
if __name__=='__main__':{'prepare':prepare,'acquire':acquire,'seal':seal,'score':score}[sys.argv[1]]()

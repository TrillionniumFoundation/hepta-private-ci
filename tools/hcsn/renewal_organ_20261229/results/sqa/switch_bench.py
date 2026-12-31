"""Run all lanes on actual decisions without reference feedback. No gold inputs."""
import sys,subprocess,json,tempfile,importlib.util,shutil,itertools
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from switch_native import need,build,digest,NAMES,EDITS,COMPILER
PINS={
'row_native.py':'69ab764ca44944157d0cacfd7018a34cbe5025b58e5590d4dce865bfa4eed16e',
'row_clock.cjs':'1e983a73d09cb3b277fb8ff9a118052e165923d686018ccf2dec378141616aa1',
'row_clock_test.cjs':'9d62d54ba8d56ee03ec748f0f42fa7a8603191ffb4a8e7f3a4af4c85346a8c09',
'sheet_drive.cjs':'180c02238816584860c74dd5bb10689cb7ccc8db1448fc85614a83d6a0e4e662',
'sheet_parse.cjs':'40aaa8fcae19df3a9de9024fdc591450d5fce420b216b27e02577a76e291737b',
'sheet_terms.cjs':'e26c7fe40159a9e765a1fa4c6a4295e6479ecce8b3c7ebb53ca2dcb8a04c8093',
'sheet_model.cjs':'1d9f5dddfeff7beba8b5d788b18ce478b7ce97cc8a247d98b125b190bf5f447a',
'row_regen.py':'52852a6b4d99ec89791c82c6199de47f86eeb522e9e8e2d5cd412f90ebe2b29a',
'row_regen_native.py':'0a98e1a2a7087d1ddc565be56578f868aea65ebaa5e985df8f3e07e1abbc8918'}
INPUT='79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2'
G6='cc7c07ee7ac3f15797204011edfb7b73906341527b15dff197ea129d94f14baf'
EXPECT={'initial':'b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc',
        'g6':'650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'}
METHODS=('A','J','S','full','recent','minimal')
TAG=('A','J','S')
INITIAL={'A':(131071,147031),'J':(63,69),'S':(2213,),'minimal':(0,)}
def pinned(p,h):
    data=Path(p).read_bytes();need(digest(data)==h,'identity '+Path(p).name);return data
def module(path):
    spec=importlib.util.spec_from_file_location(path.stem,path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m
def call(src,*args):
    return subprocess.check_output(['node','-e',src,*map(str,args)])
def prepare(td,root,regen,deps,weights):
    for k,h in PINS.items():
        source=regen if k.startswith('row_regen')else root
        buf=pinned(source/k,h)
        if k=='sheet_drive.cjs':
            # Only use mask coding and arithmetic verification. No unrelated weights.
            line=b"const {materialize}=require('../openpi/child_openpi.cjs')"
            need(buf.count(line)==1,'import')
            buf=buf.replace(line,b"const materialize=()=>{throw Error('unused')}")
        (td/k).write_bytes(buf)
    data=call('console.log(JSON.stringify(require(process.argv[1]).test()))',td/'row_clock_test.cjs')
    (td/'row_clock.json').write_bytes(data)
    prior=json.loads(call('console.log(JSON.stringify(require(process.argv[1]).weights))',td/'sheet_drive.cjs'))
    child=json.loads(pinned(weights,G6))['weights']
    check={k:v.copy()for k,v in prior.items()}
    for k,i,d in EDITS:check[k][i]+=d
    need(check==child and tuple(prior)==NAMES,'edits')
    rc=module(td/'row_native.py');joint=module(td/'row_regen_native.py')
    (td/'row_clock.hepta').write_text(rc.assemble())
    p,_=rc.target()
    api={};builds={}
    fn,builds['rowclock']=rc.build(deps,td)
    api['rowclock']=lambda *v:rc.invoke(fn,v)
    for n in ('rowpulse','rowpeek','rowregen'):api[n],builds[n]=joint.build(deps,n,td)
    for name,n,ctx in [('scorebank',1,(prior,child)),('sparsehistory',3,None),
             ('pulse12',4,None),('regen12',1,None),('peek12',1,None),('convert7',1,None),
             ('convert12',1,None),('convert18',2,p),('peek18',2,p)]:
        api[name],builds[name]=build(deps,name,n,td,ctx)
    scores={name:{k:[]for k in NAMES}for name in ('initial','g6')}
    for m in range(4096):
        out=api['scorebank'](m);need(not out[-1],'score status')
        for tag,v in zip(scores,(out[:7],out[7:-1]),strict=True):
            for k,r in zip(NAMES,v,strict=True):scores[tag][k].append(r)
    scores['weights']=child
    (td/'scores.json').write_text(json.dumps(scores))
    return api,builds,rc,p
def val(api,name,*args):
    out=api[name](*args)
    if out[-1]:raise ValueError('rejected '+name)
    return out[:-1]
def convert(api,t,h,age):
    if t=='A':return val(api,'convert18',h,min(age,8))
    if t=='J':return val(api,'convert7',h)
    return val(api,'convert12',h)
def advance(api,t,x,s,e):
    if t=='A':
        b,a,w=val(api,'rowclock',*x,s,*e)
        return b,a
    if t=='J':
        y=val(api,'rowpulse',*x,s,*e)
        return val(api,'rowregen',*y)[:2]
    y=val(api,'pulse12',*x,s,e[1],e[3])
    return val(api,'regen12',*y)[:1]
def peek(api,t,x):
    return val(api,{'J':'rowpeek','A':'peek18','S':'peek12'}[t],*x)[0]
def verify(api,rc,p):
    tests=Counter()
    for age in range(9):
        for code in range(1<<age):
            h=code<<(8-age)
            y=INITIAL['A']
            for b in range(age):
                y=rc.reference(p,p['Q'],*y,(code>>b)&1,0,0,0,0)
            for src in TAG:
                x=convert(api,src,h,age)
                if src=='A':need(x==y,'noiseless warmup')
                need(peek(api,src,x)==h,'readable')
                for dst in TAG:
                    if src==dst:continue
                    target=convert(api,dst,peek(api,src,x),age)
                    back=convert(api,src,peek(api,dst,target),age)
                    need(x==back,'round trip')
                    tests['representative_roundtrips']+=1
            tests['prefixes']+=1
    labels={a:k for k,(l,r)in enumerate(p['rows'])for a in range(l,r+1)}
    for a in range(p['Q']+1):
        out=api['peek18'](0,a)
        need(out==((labels[a],0)if a in labels else(0,1)),'A18 decoder')
        tests['A18_checked']+=1
    labels={}
    for h in range(256):
        old=convert(api,'S',h,8)
        for bit in range(2):
            for a,b in itertools.product((-1,0,1),repeat=2):
                new=val(api,'pulse12',*old,bit,a,b)[0]
                m=h//2+128*bit
                need(labels.setdefault(new,m)==m,'A12 overlap')
                tests['A12_transitions']+=1
    for a in range(4096):
        expected=(0,0,1)if a not in labels else(*convert(api,'S',labels[a],8),labels[a],0)
        need(api['regen12'](a)==expected,'A12 domain')
        tests['A12_checked']+=1
    for isrow in (0,1):
        for i in range(2+2*isrow):
            for s in range(2):
                need(val(api,'sparsehistory',i,s,isrow)[0]==(s if not isrow else i//2+2*s),'sparse')
                tests['minimal_transitions']+=1
    # Numeric witnesses, independent of any table or prediction.
    x=INITIAL['A'];xa=advance(api,'A',x,0,(-1,)*4);xb=advance(api,'A',x,0,(1,)*4)
    need(xa!=xb and peek(api,'A',xa)==peek(api,'A',xb)==0,'uncertainty')
    x8=convert(api,'A',0,8)
    need(x8!=x,'padding alias')
    return dict(counts=tests,zero_initial=x,zero_after_eight=x8,
                zero_after_one_min=xa,zero_after_one_max=xb)

class Lane:
    def __init__(self,api,mode,session,n,width,logs):
        self.api=api;self.mode=mode;self.move=mode in ('full','recent')
        self.phase=session%3
        self.dir=1 if session%2==0 else -1
        self.tag=TAG[self.phase]if self.move else mode
        self.data=[INITIAL[self.tag]]*(n+width)
        self.n=n;self.logs=logs;self.counts=logs['native'];self.age=0
    def read(self):
        if self.tag=='minimal':
            return bytes(s[0]<<(6 if i<self.n else 7)for i,s in enumerate(self.data))
        self.counts['read_'+self.tag]+=len(self.data)
        return bytes(peek(self.api,self.tag,x)for x in self.data)
    def push(self,incoming):
        api=self.api;tag=self.tag
        self.age+=1
        need(len(incoming)==len(self.data),'dimension')
        if tag=='minimal':
            self.data=[val(api,'sparsehistory',v[0],s,int(i<self.n))for i,(v,s)in enumerate(zip(self.data,incoming))]
            self.counts['sparsehistory']+=len(self.data)
            return self.read()
        # Deterministic independent coordinates chosen without access to the table.
        errors=((-1,0,1,-1),(1,-1,0,1),(0,1,-1,0),(1,1,-1,-1),(-1,-1,1,1))
        cells=[advance(api,tag,x,s,errors[(i+3*self.age)%5])for i,(x,s)in enumerate(zip(self.data,incoming))]
        self.data=cells
        self.counts['write_'+tag]+=len(cells)
        if tag!='A':self.counts['regen_'+tag]+=len(cells)
        words=self.read()
        if not self.move:return words
        self.phase=(self.phase+self.dir)%3
        dst=TAG[self.phase]
        # Conversion consumes a fresh source read. It is never supplied old decisions.
        if self.mode=='recent':words=bytes(w&(192 if i<self.n else 128)for i,w in enumerate(words))
        self.data=[convert(api,dst,w,self.age)for w in words]
        self.tag=dst
        self.counts['convert_'+dst]+=len(words)
        self.logs['directions'][tag+'_'+dst]+=len(words)
        after=self.read()
        need(words==after,'transfer')
        return after

def actor(td,api,visible):
    cmd=['node',str(HERE/'switch_decide.cjs'),str(td),str(visible),str(td/'scores.json')]
    logs={t:{m:dict(native=Counter(),directions=Counter(),audit=Counter())for m in METHODS}for t in EXPECT}
    rec={t:Counter()for t in EXPECT}
    def dump(p,obj):
        p.stdin.write(json.dumps(obj,separators=(',',':'))+'\n')
        p.stdin.flush()
    result=None
    with subprocess.Popen(cmd,stdout=subprocess.PIPE,stdin=subprocess.PIPE,text=True,encoding='utf8',
                         stderr=subprocess.DEVNULL)as p:
        try:
            for line in p.stdout:
                op,*data=json.loads(line)
                if op=='start':
                    tag,ix,n,width=data
                    count=rec[tag]
                    lanes=[Lane(api,m,ix,n,width,logs[tag][m])for m in METHODS]
                    reads=[l.read()for l in lanes]
                    reference=bytes(n+width)
                    need(all(r==reference for r in reads),'reset')
                    count['sessions']+=1;count['reset_slots']+=n+width
                    dump(p,[r.hex()for r in reads])
                elif op=='step':
                    count['turns']+=1;count['rows']+=n;count['columns']+=width
                    need(len(data)==len(lanes)and len(set(data))==1,'online disagreement')
                    # Evaluation-only shadow history, never passed to the acting lanes.
                    for l,r in zip(lanes,reads):
                        log=l.logs['audit']
                        log['pre_reads']+=len(r)
                        log['pre_old_bits_lost']+=sum(x!=y for x,y in zip(r,reference))
                    selections=[bytes(ord(u)-48 for u in b)for b in data]
                    reads=[l.push(bits)for l,bits in zip(lanes,selections,strict=True)]
                    reference=bytes((w>>1)+(s<<7)for w,s in zip(reference,selections[0]))
                    for l,r in zip(lanes,reads):
                        log=l.logs['audit']
                        log['post_reads']+=len(r)
                        log['row_suffix_differences']+=sum(x!=y for x,y in zip(r[:n],reference[:n]))
                        log['column_suffix_differences']+=sum(x!=y for x,y in zip(r[n:],reference[n:]))
                        if l.mode in ('recent','minimal'):
                            need(all(not ((x^y)&(192 if i<n else 128))for i,(x,y)in enumerate(zip(r,reference))),'mask')
                        else:need(r==reference,'full history')
                    # Microstate diagnostics are detached after the active reads.
                    if lanes[3].tag=='A':
                        count['A18_same_history_compared']+=n+width
                        count['A18_physical_different']+=sum(x!=y for x,y in zip(lanes[3].data,lanes[0].data))
                        count['A18_A_different']+=sum(x[1]!=y[1]for x,y in zip(lanes[3].data,lanes[0].data))
                    count['age_'+str(lanes[0].age)]+=n+width
                    count['distinct_slot_bits']+=sum(selections[0])
                    dump(p,[r.hex()for r in reads])
                elif op=='finish':
                    count['length_'+str(lanes[0].age)]+=1
                    dump(p,True)
                elif op=='done':result=data[0]
                else:raise ValueError('protocol')
        except Exception:
            p.kill();raise
        need(p.wait()==0 and result is not None,'engine process')
    for t,expected in EXPECT.items():
        for mode in METHODS:
            d=result['stats'][t][mode]
            need(d['sha']==expected and d['turns']==12276 and d['changed']==0,'frozen decision identity')
            d=logs[t][mode]
            d['native_invocations']=sum(d['native'].values())
            weight={'A':36,'J':14,'S':12}
            d['canonical_state_bits_per_slot']=weight.get(mode)
        need(rec[t]['rows']==166132 and rec[t]['columns']==74309 and rec[t]['sessions']==4257,'coverage')
    return dict(input=INPUT,output=EXPECT,edited=G6,groups=rec,kernels=logs,decisions=result)
def main(deps,root,regen,input_path,g6,initial,edited):
    visible=Path(input_path).resolve()
    pinned(visible,INPUT)
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        td=Path(tmp)
        api,builds,rc,p=prepare(td,Path(root),Path(regen),Path(deps),g6)
        checks=verify(api,rc,p)
        results=actor(td,api,visible)
        # Open frozen choices only after all action sequences have been produced.
        for path,tag in [(initial,'initial'),(edited,'g6')]:
            pinned(path,EXPECT[tag])
    return dict(compiler=COMPILER,code=PINS,builds=builds,checks=checks,experiment=results)
if __name__=='__main__':print(json.dumps(main(*sys.argv[1:]),sort_keys=True,separators=(',',':')))

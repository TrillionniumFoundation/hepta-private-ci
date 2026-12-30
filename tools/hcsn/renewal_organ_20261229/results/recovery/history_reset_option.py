"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["initial",9504,9527],["followup",9528,9551]]
ROWS=json.loads('''[["P9504",16899,"bf7349e38116d44113836b5d9505b4cd8d008c2b362f7675abcb6f5cd1c5631f"],["P9505",15915,"32de8dea799dfce45dc9704203eecbf11c801378244deefddf3aea594c9dc5c0"],["P9506",16742,"11e687d2bceaee30ec66ae29796437a158b9361421b36438efa250f0e501f0e4"],["P9507",16495,"d47364ef60e1aa75d7b7b614fad1c1a61e936b9f833af010a805630384ac7d63"],["P9508",16523,"503d3c471f9b49663fee2ef934d1008187aeab6f32c74ba0861065a8853c4604"],["P9509",16351,"596663e5fbc6be91b2122cc6ae5e297377ae9af54ef9c9e03104b507842f900c"],["P9510",16741,"1cebb1ef8a0b6e15b458c4df3a596a9a8da11f64178d04fd1167e3bf8ac7791a"],["P9511",16917,"1a2de0d24262142e470d5da32da466d8c0ba322f843a125b838cfdd3d41c9f6a"],["P9512",16899,"dfde9a5acac620d05200227ecbc1b17c1c28204513cf5904cb2ff487d4cf8c66"],["P9513",15753,"e0b46b6505d9b0bddd88fde04e3abfe836e149f3bd335be8279c783540d4d977"],["P9514",16487,"36d901d7f8ab3cc7a3ff9efdbf94e9d5ae4af0dbd8b2f92aafb8af5146a971c5"],["P9515",16932,"58c835a73c7d8f65238b9a730aaa01ce1b40f8d61018afd16e6f93627fc7d7ee"],["P9516",16175,"aabfaa0fa898f4336e35d476c13686897faa0b14bc3e6f10907af9648e978961"],["P9517",16568,"8f8c772f86a47b0d7aceb2f58f00c8f61adfe5c17482c0793b5e8fdd111571d2"],["P9518",16317,"deaa56ce40eab959693804eb7d8b0d783a43a1ceb8d35040d220991b5b56a14d"],["P9519",16298,"de7b0e168d56b016494fde514b553e9427287057f8b0af1a1ae3977afe79f4ab"],["P9520",17940,"e5b00dfead2c95f52b40af46d2100fb5fd82247f3c712b966cf3e32538cdb950"],["P9521",18272,"0f3519d4d6cb44dff08f9d09926388472d2bdf20f5bc9ad462fcd5c3d91e5dc8"],["P9522",17999,"e9b0e8e0639f85505762c6f6591b2256568a15641d10d94eb8e9912583fad347"],["P9523",18290,"08d7a3b3ef34040d90eafcd3cc3d848d40aa0b895bc9d52a1974e106c892749d"],["P9524",18866,"3bafc5140f3e8697f832e2e2cbb13ff60471a7b85490eef9b7c745bf6c052b9e"],["P9525",18583,"d33c33321209e5caa9f7c01580564423c7ee9aef8f5ae38dc57dfe62fb9547bb"],["P9526",18346,"2e52d49389e8b20e36cff83ccfdaeae5594be7b3b1768818edafa67d86eb7808"],["P9527",17686,"1380a96dddea98616134412763dbbd6d2c207552f6d212475939cdd4b57a54f3"],["P9528",18356,"0dcad41a950cf26937fd034dc164e0dca545ccd7bf5b090e3a2401e3e7cd579c"],["P9529",18090,"ffbc807a6a7c141131db7e22ed0c4b4fead46a9fc3c582c1765ee814b05ca6f8"],["P9530",17065,"f3b05b0f42da949d572fd3a351535bd621b405fa905c42ebccf9d4545bebd25e"],["P9531",17296,"b44d9d2b5378d9f0a52b7cc8bc31c85d548f2499326999008433702339e504f4"],["P9532",18086,"507a80db29a4a96f3d6e5827db0cf7287b1906f7731d79056cc40be5361a6e0c"],["P9533",17593,"e6492fa1c97459ac0074d3b65955df53887e2ed09d9fac0273084b9e68d52018"],["P9534",17606,"89c1d8f58fa9cc5aadec47c46e460e6b9eaefe3083f2dc8cba36ef0176906203"],["P9535",17538,"540e16737415ba25aa5c468f18f02b2c8ca28588f29ffbf47ac3e054503d0e8f"],["P9536",19771,"537dc4b9e7367b7cee9988d9ccb29e26bf2e737e262ffee67b8e14d08cadc4db"],["P9537",18835,"68d4110551dfc3d5edd7a7c9f0bc77d7c76aaaaa65bb4e57d1c95e012979931c"],["P9538",19175,"c86086cf9ddd39ce317093a6b98b0370a010d582818e463065fe5bd3b0906554"],["P9539",18627,"c38b5ba9c5d00b9a1fa1802d4675fad1f1f28c0b2e2b116e7edd6908c1861581"],["P9540",18451,"bbe8308d12e7f436faede394759d37f129e391a0af3a29788afef1e6075d8b17"],["P9541",19190,"31f6e34a2f9f90aa920374f556a58cf0347ef0728c53fddb3c25474059123dc4"],["P9542",18718,"2399c778423ae1b1593a2a24922f1e27682f377cbde444891d2abce28f6b9102"],["P9543",18641,"ce93b75ba35dd7086d24d6ff19b229323921cc28c0a602e3e6b8f268625b851f"],["P9544",20786,"565357c37894ef9764250c94caa5ccb514af66eaa8cac05cde27b6b307e37395"],["P9545",20430,"d2fa306b5df23e8bc1f29ea10da8564f87e5f4fdb89e0d6d150f0131467425c3"],["P9546",20458,"c4bead88fffba5bfdaadcbfcb5290c6f836aadb35c4335e0338cc3952a05007f"],["P9547",20065,"638d0fe44e97bcf7f51c933500531c756816ba9ec1e9a422c1a8f12ee0f22768"],["P9548",20224,"fed0509ca80883bddd2bc8312aba0fa2dbc8283b99eab5496be1e2cfee2f11d5"],["P9549",20567,"1cc11a93c9d2f59fe222b3c5034e4f41af67d054c3e49243e87c8214cd1f14e9"],["P9550",19667,"148126fa211304f6727bcbb42eda8662f0382f4f54370b4973557e9272881912"],["P9551",19893,"2627b329e651a730578b33859b6c0669b66893ccf5b5d05d29c4c27d7bece90f"]]''')
FINGERPRINT='ca18ba7bc5b2842380c83091ea1cbf1f0c1bdd394933baec99c4d0ed1c73a4e1'
def check(value):
    if not value:raise ValueError('integrity or coverage')
def replay(ids,root,recorded):
    h=hashlib.sha256(json.dumps(ROWS,separators=(',',':')).encode())
    check(h.hexdigest()==FINGERPRINT)
    check(len(ROWS)==len(ids)==len(set(ids.values()))and set(ids)=={r[0]for r in ROWS})
    totals={}
    for key,n,digest in ROWS:
        oid=ids[key]
        check(re.fullmatch('[a-f0-9]{40}',oid)and re.fullmatch('[a-f0-9]{64}',digest))
        check(0<=n<=6*1024*1024)
        if not recorded:
            f=root/oid
            check(not f.is_symlink()and f.is_file()and f.stat().st_size==n)
            content=hashlib.sha1(b'blob '+str(n).encode()+b'\0')
            checksum=hashlib.sha256()
            with f.open('rb')as src:
                while chunk:=src.read(65536):
                    content.update(chunk);checksum.update(chunk)
            check(content.hexdigest()==oid and checksum.hexdigest()==digest)
        part=[row[0]for row in SERIES if row[1]<=int(key[1:])<=row[2]]
        check(len(part)==1)
        t=totals.setdefault(part[0],dict(count=0,bytes=0))
        t['count']+=1;t['bytes']+=n
    return dict(group=totals,identities=len(ROWS),bytes=sum(r[1]for r in ROWS),
        check_mode='receipt_only'if recorded else 'local_bytes',manifest_sha256=FINGERPRINT,
        payload_sha256_unique=len({r[2]for r in ROWS}),full_archive_decompression=False)


import math,statistics,struct,io,zlib,base64,ctypes,sys,tempfile
Q=1<<24
START=[(x,m)for m in (0,1)for x in (-1.5,-.25,.30,1.2)]
SIG=[.7,1.,1.3]
PHASE=[('free_fd','free_reference','fixed_selected','stop_now'),('jump_fd','positive_reference','mode_fixed_selected','stop_now')]
PROPOSALS=('reset_only','coarse_wait')
def digest(x):return hashlib.sha256(x).hexdigest()
def quant(v):return math.floor(v+.5)
def g(x,m):return (.2,.1)[m]+(.75,.4)[m]/(1+math.exp(-1.3*x))
def reflect(x):
    t=(x+4.)%16.
    return -4.+(t if t<=8 else 16.-t)
def interp(v,x):
    w=max(0.,min(320.,(x+4)*40))
    j=min(319,int(w))
    return v[j]+(w-j)*(v[j+1]-v[j])
def pair(x,y):
    return ((900*x+100*y-39*Q+500)//1000,(250*x+750*y-29*Q+500)//1000)
def choose(stop,reset,wait,k,allow):
    if not k:return 0
    if allow and wait>max(stop,reset):return 2
    return int(reset>stop)
def value_reset_only():
    fixed=[g(.6,j)for j in (0,1)]
    stop=statistics.mean(g(x,j)for x,j in START)
    gap=1.
    curve=[];x,y=fixed
    for k in range(1,7):
        b=(.9*x+.1*y-.039,.25*x+.75*y-.029)
        x,y=(max(a,c)for a,c in zip(fixed,b))
        gap=min(gap,min(abs(g(v,j)-b[j])for v,j in START+[(.6,0),(.6,1)]))
        curve.append(statistics.mean(max(g(v,j),b[j])for v,j in START))
    check(gap>4/Q)
    return dict(stop=stop,reset_curve=curve,advantage=curve[-1]-stop,min_gap=gap,
        rounding_bound=3.5/Q)
def program(native):
    # No gradient updates or sampled-world inputs. Millesimal costs and known
    # transition probabilities are encoded in write_barrier itself.
    bank=bytearray(b'HCSNOPT1');writes=0;est=[]
    anchors=[g(.6,m)for m in range(2)]
    def emit(u):
        nonlocal writes
        vals=pair(*u)
        check(all(Q//10<=v<=Q for v in u)and min(vals)>0)
        if native:
            z=native(0,u);check(z==vals);vals=z
        writes+=1
        bank.extend(struct.pack('<2I',*vals))
        return vals
    zero=[quant(z*Q)for z in anchors];v=zero
    for k in range(6):
        b=emit(v);v=[max(x,y)for x,y in zip(zero,b)]
    grid=[(i-160)/40 for i in range(321)]
    base=[[quant(Q*g(x,m))for x in grid]for m in range(2)]
    normal=statistics.NormalDist()
    for sigma in SIG:
        dx=[sigma*math.sqrt(.2)*normal.inv_cdf((i+.5)/128)for i in range(128)]
        points=[[reflect(x+h)for h in dx]for x in grid]
        prev=base
        for k in range(6):
            b=emit([row[184]for row in prev])
            updated=[]
            for m in (0,1):
                row=[quant(math.fsum(interp(prev[m],v)for v in rr)/128-.006*Q)for rr in points]
                check(min(row)>0 and max(row)<=Q)
                bank.extend(struct.pack('<321I',*row))
                updated.append([max(stop,b[m],wait)for stop,wait in zip(base[m],row)])
            prev=updated
        est.append(statistics.mean(interp(prev[m],x)/Q for x,m in START))
    return bytes(bank),dict(writes=writes,coarse_planner_estimates=est)
def loadbank(b):
    check(len(b)==8+24*8+36*321*4 and b.startswith(b'HCSNOPT1'))
    p=8
    def take(n):
        nonlocal p
        q=struct.unpack_from('<'+str(n)+'I',b,p);p+=n*4
        check(all(0<a<Q for a in q))
        return q
    only=[(take(2),None)for _ in range(6)]
    full=[[(take(2),[take(321),take(321)])for _ in range(6)]for _ in SIG]
    check(p==len(b))
    return only,full
def hostlib(so):
    check(digest(so.read_bytes())==EXPECTED['elf'])
    dll=ctypes.CDLL(str(so.resolve()))
    fns=[dll.write_barrier,dll.finite_choice]
    for fn in fns:
        fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        fn.restype=ctypes.c_uint64
    def invoke(code,data):
        check(len(data)==(2,5)[code]and all(0<=x<=Q for x in data))
        b=struct.pack('<'+str(len(data))+'Q',*data)
        ib=ctypes.create_string_buffer(b);ob=ctypes.create_string_buffer(16)
        check(fns[code](ib,len(b),ob,16)==0 and ib.raw[:-1]==b)
        return struct.unpack_from('<2Q'if code==0 else'<Q',ob.raw)
    return invoke

def historical(ids,root,n):
    key='P'+str(n);oid=ids[key];p=root/oid
    check(not p.is_symlink()and p.stat().st_size<80000)
    z=zlib.decompressobj(31)
    b=z.decompress(p.read_bytes(),1600000)
    check(z.eof and not z.unused_data and not z.unconsumed_tail)
    rows=b.splitlines();check(len(rows)==512)
    for b in rows:
        check(len(b)<10000)
        yield json.loads(b)

def draws(seed,t,ns):
    b=hashlib.sha256(f'r18-owner:{seed}:{t}:{ns}'.encode()).digest()
    a,c=struct.unpack_from('>2Q',b)
    return (a+.5)/2**64,(c+.5)/2**64

def one_world(phase,profile,w,arms,weights,native,counter):
    sigma=SIG[profile]
    lag=(80,320)[phase];dt=(.0025,.000625)[phase]
    seed=18180000+phase*10000+profile*100000+w
    horizon=6*lag
    noises=[None]*horizon
    def step(t,x):
        h=noises[t]
        if h is None:
            a,b=draws(seed,t,0)
            h=sigma*math.sqrt(dt)*(math.sqrt(-2*math.log(a))*math.cos(2*math.pi*b))
            noises[t]=h
        return reflect(x+h)
    def play(r=None,policy=None,allow=0):
        t=0;fee=0.;x,m=START[w%8];waits=0;resets=[];i=0
        if r is not None:
            check((x,m)==tuple(r['initial'])and r['seed']==seed and r['sigma']==sigma and r['world']==w)
        while True:
            if r is None:
                check(t%lag==0 and t<=horizon)
                k=6-t//lag
                if k:
                    b,W=policy[k-1]
                    reset=b[m]
                    wait=quant(interp(W[m],x))if allow else 0
                else:reset=wait=0
                inp=(quant(g(x,m)*Q),reset,wait,k,allow)
                chosen=choose(*inp)
                if native:
                    out=native(1,inp)[0];check(out==chosen);chosen=out
                counter['choices']+=1
                action='SRW'[chosen]
            else:
                action=r['actions'][i]
            i+=1
            if action=='S':
                prob=g(x,m);pay=int(draws(seed,t,2)[0]<prob)
                break
            if action=='R':
                check(t+lag<=horizon)
                old=m;fee+=(.035,.025)[old]+.004
                m=int(draws(seed,t,1)[0]>=(.9,.25)[old])
                resets.append(dict(start=t,before=old,after=m));x=.6;t+=lag
            else:
                check(action=='W')
                n=1 if r is not None else lag
                check(t+n<=horizon)
                for j in range(n):
                    x=step(t,x);t+=1
                fee+=n*.03*dt;waits+=n
        if r is not None:
            check(i==len(r['actions'])and resets==r['resets']and t==r['elapsed_steps']and horizon-t==r['remaining_steps'])
            check(m==r['final_mode']and r['success']==pay)
            for field,z in (('final_x',x),('fee',fee),('success_probability',prob),('utility',pay-fee),('propensity_utility',prob-fee)):
                check(abs(r[field]-z)<1e-10)
            counter['verified']+=1
        counter['worlds_executed']+=1
        return (pay-fee,prob-fee,pay,fee,len(resets),waits*dt)
    a,b=weights
    u={PROPOSALS[0]:play(None,a,0),PROPOSALS[1]:play(None,b[profile],1)}
    for arm,r in arms.items():u[arm]=play(r)
    return u

def paired(x,y):
    out={}
    for i,metric in enumerate(('realized','propensity')):
        d=[a[i]-b[i]for a,b in zip(x,y)];check(len(d)==1024)
        mu=statistics.mean(d)
        half=1.962285*statistics.stdev(d)/32
        out[metric]=[mu,mu-half,mu+half]
    return out

def experiment(ids,root,b,native):
    weights=loadbank(b);counter=collections.Counter()
    result={}
    for phase in (0,1):
        names=PHASE[phase]
        for profile in range(3):
            samples=collections.defaultdict(list)
            for part in range(8):
                rid=9504+24*phase+8*profile+part
                block=collections.defaultdict(dict)
                for row in historical(ids,root,rid):
                    w=row['world'];arm=row['arm']
                    check(w//128==part and arm in names and arm not in block[w])
                    block[w][arm]=row
                for w in range(128*part,128*part+128):
                    check(set(block[w])==set(names))
                    for name,row in one_world(phase,profile,w,block[w],weights,native,counter).items():
                        samples[name].append(row)
            means={name:dict(zip(('realized','propensity','success','fee','resets','wait_duration'),map(statistics.mean,zip(*rows))))for name,rows in samples.items()}
            diffs={x+'_minus_'+y:paired(samples[x],samples[y])for x in (*PROPOSALS,names[0])for y in (*names,PROPOSALS[0])if x!=y and not(x==names[0]and y==PROPOSALS[0])}
            result[f'phase_{phase+1}_sigma_{SIG[profile]}']=dict(arms=means,deltas=diffs)
    check(counter['verified']==24576 and counter['worlds_executed']==36864)
    return dict(outcomes=result,comparisons='paired t intervals, conditional on profiles, unadjusted',measured=dict(counter))

def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='ddea988c451cd7897ecbc6aefeca53107e0369a3444adecbb1102af643e2018f')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('write_barrier',1<<20),('finite_choice',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    files=[]
    for name in ('one.so','two.so'):
        out=work/name
        compiler.compile_program_machine(machine,program=program,output=out,linker='ld')
        files.append(out)
    check(files[0].read_bytes()==files[1].read_bytes())
    info=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
              elf=digest(files[0].read_bytes()),bytes=files[0].stat().st_size,rebuilt_twice=True)
    return info,files[0]


EXPECTED={"core": "b61af82bb6ea1b4c8004583729e8b00655db6908404d60ee81a186bef55027c4", "object": "0d51b14c33021d93a69afb9e2bdad2b9987d5773a06bf1354c0e535e4a95e4e6", "compiler": "9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991", "elf": "fdd10bdf4589f982fc6b315d381dce37b458cca248b90aaa5c724bf518933e78", "bytes": 13800, "rebuilt_twice": True}
def study(ids,root,options,native=None):
    b,mat=program(native)
    with tempfile.TemporaryDirectory(prefix='bank_',dir=options.source.parent)as folder:
        bank=Path(folder)/'body.bin'
        bank.write_bytes(b)
        check(bank.read_bytes()==b)
        data=bank.read_bytes()
    if options.write_bank:
        with options.write_bank.open('xb')as f:f.write(data)
    if options.bank:
        check(options.bank.stat().st_size==len(b)and not options.bank.is_symlink())
        data=options.bank.read_bytes();check(data==b)
    return dict(exact_no_wait=value_reset_only(),bank_sha256=digest(data),bank_bytes=len(data),materialization=mat,
                **experiment(ids,root,data,native))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--compiler',type=Path)
    p.add_argument('--source',type=Path,default=Path(__file__).with_name('reset_option.hepta'))
    p.add_argument('--write-bank',type=Path);p.add_argument('--bank',type=Path)
    a=p.parse_args();mapping=json.loads(a.index.read_text())
    ids={k:mapping[k]for k,_,_ in ROWS}
    result=replay(ids,a.cache,False)
    if a.compiler:
        with tempfile.TemporaryDirectory(prefix='reset_',dir=a.source.parent)as tmp:
            info,so=build(a.compiler,a.source,Path(tmp));check(info==EXPECTED)
            result.update(study(ids,a.cache,a,hostlib(so)));result['build']=info
    else:result.update(study(ids,a.cache,a))
    print(json.dumps(result,sort_keys=True,indent=1))
if __name__=='__main__':main()

from pathlib import Path
import io,tarfile,zipfile,zlib,hashlib,json,math,collections,struct
def check(x):
    if not x:raise ValueError('inconsistent or oversized archive')
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def unz(b,cap):
    z=zlib.decompressobj(31);r=z.decompress(b,cap)
    check(z.eof and not z.unused_data and not z.unconsumed_tail)
    return r
def get(root,oid,n,h):
    p=root/oid
    check(len(oid)==40 and all(x in '0123456789abcdef'for x in oid))
    check(p.is_file()and not p.is_symlink()and p.stat().st_size==n<=1800000)
    b=p.read_bytes()
    check(git(b)==oid and sha(b)==h);return b
def rebuild14(root,ids,m,job=None,save=False):
    rows=[];members=total=0
    for a in m['archives']:
        blob=a['source_git_blob'];data=bytearray()
        check(blob in ids.values()and len(a['chunks'])<=3)
        for chunk in a['chunks']:
            name=Path(chunk['file']).name
            check(name.startswith(blob+'.'))
            oid=NAME14[name];b=get(root,oid,chunk['size'],chunk['sha256'])
            x=unz(b,450001)
            check(len(x)==chunk['raw_size']and sha(x)==chunk['raw_sha256'])
            data.extend(x)
        b=bytes(data)
        check(len(b)==a['size']and sha(b)==a['sha256']and git(b)==blob)
        rows.append([blob,len(b),sha(b)])
        if save:
            p=root/blob
            if not p.exists():
                with p.open('xb')as w:w.write(b)
            else:check(not p.is_symlink()and p.read_bytes()==b)
        with zipfile.ZipFile(io.BytesIO(b))as z:
            index={r['path']:r for r in a['members']}
            check(len(z.infolist())==len(index)<=16)
            for f in z.infolist():
                info=index.pop(f.filename)
                check(f.file_size==info['size']and f.file_size<2200000)
                raw=z.read(f)
                check(sha(raw)==info['sha256']);members+=1;total+=len(raw)
                if job and f.filename.endswith('.json')and 'TRAINING'not in f.filename:
                    job(Path(f.filename).name,json.loads(raw))
    check(len(rows)==9 and members==134)
    return dict(bytes=sum(u[1]for u in rows),count=len(rows),inner_bytes=total,inner_members=members)
def rebuild13(root,ids,m,job=None):
    items=total=0
    for a in m['archives']:
        if not a['file'].startswith('TRAINING_'):continue
        b=b''.join(get(root,NAME13[v['file']],v['bytes'],v['sha256'])for v in a['parts'])
        check(len(b)==a['bytes']and sha(b)==a['sha256'])
        src=unz(b,12<<20)
        with tarfile.open(fileobj=io.BytesIO(src),mode='r:')as z:
            for i,f in enumerate(z):
                check(i<40)
                if not f.name.startswith('evidence/fits/')or not f.name.endswith('.json'):continue
                check(f.isreg()and f.size<=2200000)
                data=z.extractfile(f).read()
                check(sha(data)==a['members'][f.name]);items+=1;total+=len(data)
                if job:job(Path(f.name).name.split('_',1)[1],json.loads(data))
    check(items==24)
    return dict(count=4,fits=items,fit_bytes=total)
NAME13={"TRAINING_01.tar.gz.vol001":"7251ab3121ec129c6b4f4fea001a053644ab83fe","TRAINING_01.tar.gz.vol002":"056c6ddacc8d1229b809e480709db1619c05ebe7","TRAINING_02.tar.gz.vol001":"a904765b3ad3471133eeb7285ebf6437a73abffe","TRAINING_02.tar.gz.vol002":"4e15b6f44f63cc15a5ac4a6afa040f41e25e38eb","TRAINING_03.tar.gz.vol001":"82e7758ae78ca8cd7651a6391b8cffc0a12275d6","TRAINING_03.tar.gz.vol002":"cfa709864bdd817ca5873596d6175a2954080af4","TRAINING_04.tar.gz.vol001":"8942d9d0567e44db4d0e53c0f4a53ddcc05817cb","TRAINING_04.tar.gz.vol002":"175f42c8712ff515b1ce808e9265eb2800a04688"}
NAME14={"0bcdd5a8b7546de63164041f5007c9b8a0e41a5c.000.gz":"edbd59ce8e49f95730cd2666096358d4fad750c0","0bcdd5a8b7546de63164041f5007c9b8a0e41a5c.001.gz":"3d3dbaaa4db95db5fff132bf52f905700440bfe0","0bcdd5a8b7546de63164041f5007c9b8a0e41a5c.002.gz":"3c71efbec587c4f4da49df1e8e2bf29d90a6b85f","0e25a613b09c9d98355ae5e9517bdf34d87cc44a.000.gz":"fb37500198d7bcc378c7c126464bb7809c38be00","0e25a613b09c9d98355ae5e9517bdf34d87cc44a.001.gz":"bc135a5e2f7e4079d7c298ecf7a60d888c11f5b0","0e25a613b09c9d98355ae5e9517bdf34d87cc44a.002.gz":"910d574e2ecaa910dbc8f0ba3ae8c4d9a4ed16fd","6418240cf8c22c96d7c30d8528a44cf4487a4785.000.gz":"6c071e132f82a9f8f559d1249c93a13ded741132","6418240cf8c22c96d7c30d8528a44cf4487a4785.001.gz":"cedae0485344e3db93734a24986bc333dc5efe2c","740faa94858b1cf41d8827a90b808eec730b2548.000.gz":"4759302e3a3d714299b6a69364ae8cbf6d90dc09","740faa94858b1cf41d8827a90b808eec730b2548.001.gz":"d2e6c272cbd8e1276bc0d73c68b1379d298ac022","740faa94858b1cf41d8827a90b808eec730b2548.002.gz":"975b612295ce5a553d51e6cb11e009556f10708a","9ad972f903525431a0b0128857033fc2d57e1247.000.gz":"f577dac6eb5fa3994d3d5ccf06bb272ce81c72ec","9ad972f903525431a0b0128857033fc2d57e1247.001.gz":"c929d1a6ef8ba73927206a1b250f110fb3363c66","9ad972f903525431a0b0128857033fc2d57e1247.002.gz":"e6af09ed61df88ccdbc6f987f5af74dd8f321df0","afffece08218e0aa536a4685015e0417740ed53b.000.gz":"7d5225c2fe9bb70a402d96a64849b84bf56a199d","afffece08218e0aa536a4685015e0417740ed53b.001.gz":"8c353da188e280fdc40f723dd9a5e601d6fb7f1e","afffece08218e0aa536a4685015e0417740ed53b.002.gz":"15a94e6d0a8f16f4ea84c73fd087065098dc1a3b","ba1c1249cfa5f3f38b373b17094e9888283331c1.000.gz":"e2809c7d243f2cb972230b478d5ead259b7e6f71","ba1c1249cfa5f3f38b373b17094e9888283331c1.001.gz":"68ab8f90f5e7aed71646e0135a8719eb70f55c6c","ba1c1249cfa5f3f38b373b17094e9888283331c1.002.gz":"e7f2d3b259a90b1001bc74ea7a30f85e614563b9","d48e2a0efeea20e965e07e4cab6317b06d3ffcc1.000.gz":"4c9b7d17f846f63efc7747a3535f72d01f457a00","d48e2a0efeea20e965e07e4cab6317b06d3ffcc1.001.gz":"0434170d4e05e9f4263e1db19fbdbeec62dbea61","d48e2a0efeea20e965e07e4cab6317b06d3ffcc1.002.gz":"a09cc668ff09ccf3865920fa7ae3b9796aed50f5","f65febafd683c517f9578bbac2c6afa9c869af92.000.gz":"b49e093d5787ca9796003d9df64707999d6d6765","f65febafd683c517f9578bbac2c6afa9c869af92.001.gz":"eabe849aed02767c882f19b5cd663856bc3719d7","f65febafd683c517f9578bbac2c6afa9c869af92.002.gz":"919e7535acf737db9d82493f620d6e5f9354e711"}

import argparse,statistics,sys,ctypes,tempfile,random
import numpy as np
from scipy.linalg import expm
Q=1<<24
TIMES=(.05,.15,.45,.75,1.05,2.1)
def digest(b):return sha(b)

class Writer:
    def __init__(self,dll=None):
        self.parameter_data=bytearray(b"HCSNSP01");self.n=0;self.h=hashlib.sha256()
        self.native=None
        if dll:
            check(sha(dll.read_bytes())==EXPECTED['elf'])
            self.lib=ctypes.CDLL(str(dll.resolve()));f=self.lib.divide_mass
            f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            f.restype=ctypes.c_uint64;self.native=f

    def write(self,p,a,b):
        src=struct.pack('<3Q',p,a,b)
        if 0<=p<=Q and 0<=a+b<=Q:
            new=((a+b)*p+Q//2)//Q;main=a+b-new
            row=(40*(Q-p),40*p,main,new,0)
            check(0<=main<=a+b and abs(new*Q-(a+b)*p)<=Q//2 and row[0]+row[1]==40*Q)
        else:row=(0,0,0,0,1)
        if self.native:
            buf=ctypes.create_string_buffer(src);out=ctypes.create_string_buffer(40)
            check(self.native(buf,24,out,40)==0 and buf.raw[:-1]==src)
            physical=struct.unpack('<5Q',out.raw);check(row==physical);row=physical
        self.n+=1;self.h.update(src+struct.pack('<5Q',*row))
        return row

    def stress(self):
        rng=random.Random(628402)
        for _ in range(1024):
            m=rng.randrange(Q+1);b=rng.randrange(m+1);a=m-b
            for p in (0,1,Q//2,Q-1,Q,rng.randrange(Q+1)):
                _,_,a,b,reject=self.write(p,a,b);check(a+b==m and not reject)
        for bad in ((Q+1,1,0),(Q,1,Q),((1<<64)-1,1,0),(1,(1<<64)-1,0),(0,0,Q+1)):
            check(self.write(*bad)[4]==1)
        return dict(writes=self.n,trace_sha256=self.h.hexdigest())

def analyze(d,writer,history):
    q,e,r,c,pi=[np.asarray(d[k],dtype=np.float64)for k in ('Q','emission','answer_rewards','read_cost','prior')]
    F=np.column_stack((e,r,c))
    check(q.shape==(116,116)and F.shape==(116,10)and pi.shape==(116,))
    check(np.all(np.isfinite(q))and np.min(q-np.diag(np.diag(q)))>=0 and np.max(abs(q.sum(axis=1)))<1e-11)
    check(np.max(abs(e.sum(axis=1)-1))<1e-12 and abs(pi.sum()-1)<1e-12)
    check(len(np.unique(e,axis=0))==3)
    check(np.array_equal(F[56],F[57])and np.array_equal(F[114],F[115]))
    check(len(np.unique(F,axis=0))==114 and len(np.unique(np.column_stack((F,q@F)),axis=0))==116)
    check(np.flatnonzero(q[:,57]).tolist()==[56,57] and np.flatnonzero(q[56]).tolist()==[56,57])
    check(pi[56]==pi[57]==0 and q[56,57]==40/7 and q[56,56]==-40/7 and abs(q[57,57]+40/7)<1e-13)
    # A one-edge slowdown passes the first derivative test for every old immediate observable.
    half=q.copy();half[56]*=.5
    change=half-q
    first=np.max(abs(change@F));second=np.max(abs(change@(q@F)))
    check(first<1e-13 and abs(second-800/49)<1e-10)
    # Physical split of phase 57. L is the projection back to the old process.
    L=np.eye(116)[list(range(116))+[57]]
    baseline=[expm(t*q) for t in TIMES]
    harms=[]
    for t,T in zip(TIMES,baseline):
        before=T@F;after=expm(t*half)@F
        harms.append([t,abs(before[56,6]-after[56,6]),float(np.max(abs(pi@(before-after))))])
    details=[];n=0
    for p in (Q//8,Q//2,7*Q//8):
        a,b,_,_,bad=writer.write(p,0,0);check(not bad)
        writer.parameter_data.extend(hashlib.sha256(q.astype('<f8').tobytes()).digest()+struct.pack('<3I',p,a,b))
        check(struct.unpack('<3I',writer.parameter_data[-12:])==(p,a,b))
        B=np.zeros((117,117));B[:116,:116]=q;B[116,:116]=q[57]
        B[116,116]=q[57,57];B[116,57]=0
        B[56,57]=a/(7*Q);B[56,116]=b/(7*Q)
        errQ=float(np.max(abs(B@L-L@q)))
        check(errQ<1e-13)
        peak=0.;pred=0.;warm=[];posterior_peak=0.
        marg=pi.copy();expanded=np.r_[pi,0.]
        h=np.zeros(117);h[56]=1
        prior=np.r_[pi,0.]
        for t,T in zip(TIMES,baseline):
            Tp=expm(t*B)
            peak=max(peak,float(np.max(abs(Tp@L-L@T))))
            pred=max(pred,float(np.max(abs(Tp@(L@F)-L@(T@F)))))
            # Hypothetical positive-probability observations. Not source labels.
            symbol=(0,6,1,5,6,3)[len(warm)]
            marg=(marg@T)*e[:,symbol];expanded=(expanded@Tp)*(L@e[:,symbol])
            check(marg.sum()>0 and expanded.sum()>0)
            marg/=marg.sum();expanded/=expanded.sum()
            posterior_peak=max(posterior_peak,float(np.max(abs(marg-expanded@L))))
            z=h@Tp
            check(z[57]+z[116]>0)
            warm.append(float(z[116]/(z[57]+z[116])))
            history.update(np.round((prior@Tp)@L,10).astype('<f8').tobytes())
            n+=1
        check(peak<1e-10 and pred<1e-10 and max(abs(z-p/Q)for z in warm)<1e-10)
        check(posterior_peak<1e-10)
        details.append([p,errQ,peak,pred,posterior_peak])
    # Sequential noncommutativity. A previously occupied main/clone pair
    # continues to carry the old share until it is explicitly remapped.
    mass=Q//2
    _,_,a,b,_=writer.write(Q//8,mass,0)
    _,_,aa,bb,_=writer.write(7*Q//8,a,b)
    check(a+b==aa+bb==mass and bb-b==3*Q//8)
    return dict(first=float(first),second=float(second),harms=harms,split=details,checks=n)

def summary13(rows,writer):
    h=hashlib.sha256();diagnostics=[];comparison={}
    for name,z in rows:
        k=z['core'];check(k+'.json'==name)
        cell=comparison.setdefault(k,[])
        cell.append(z['selected_validation']['posterior_ce'])
        if k=='hx_distribution':
            check(z['parameter_count']==14)
            diagnostics.append(analyze(z['shared_model'],writer,h))
    check(len(comparison)==3 and all(len(c)==8 for c in comparison.values()))
    split=[z for v in diagnostics for z in v['split']]
    def span(a):
        a=list(map(float,a));return [min(a),statistics.mean(a),max(a)]
    return dict(checkpoints=len(diagnostics),distinct_emission_distributions=3,observed_symbols=7,immediate_distinct_rows=114,with_first_derivative=116,
        validation_ce={k:span(v)for k,v in comparison.items()},
        slowdown_first_peak=max(v['first']for v in diagnostics),
        slowdown_second=span(v['second']for v in diagnostics),
        by_dt=[dict(seconds=t,unavailable_abs_change_from_56=span(v['harms'][i][1]for v in diagnostics),
            max_column_abs_change_from_prior=span(v['harms'][i][2]for v in diagnostics))for i,t in enumerate(TIMES)],
        split_cases=sum(v['checks']for v in diagnostics),generator_intertwining_max=max(r[1]for r in split),
        semigroup_intertwining_max=max(r[2]for r in split),output_intertwining_max=max(r[3]for r in split),
        posterior_max=max(r[4]for r in split),stale_fraction_delta=3/4,stale_total_mass_delta=3/8,rounded_marginal_hash=h.hexdigest())
def summary14(rows):
    by=collections.defaultdict(list)
    for name,z in rows:
        if 'validation'not in z or z.get('seed',0)<141100:continue
        q=z['validation'];ce=z['ce_matched_validation']
        check(q['count']==ce['count']==256 and q['tape_hash']==ce['tape_hash'])
        def utility(obj):
            col=obj['episode_values'];check(len(col['utility'])==256)
            check(max(abs(a-b-c)for a,b,c in zip(col['reward'],col['fee'],col['utility']))<1e-12)
            check(abs(statistics.mean(col['utility'])-obj['mean']['utility'])<1e-12)
            return col['utility']
        a,b=utility(q),utility(ce)
        vals=[u-v for u,v in zip(a,b)]
        by[name.split('.')[0]].append((statistics.mean(vals),z['training_q_mse_after']<z['training_q_mse_before'],
            sum(x>1e-12 for x in vals),sum(x< -1e-12 for x in vals)))
    out={}
    for name,v in by.items():
        check(len(v)==8)
        out[name]=dict(mse_improved=sum(r[1]for r in v),validation_utility_delta=statistics.mean(r[0]for r in v),
           fits_better=sum(r[0]>1e-12 for r in v),fits_worse=sum(r[0]< -1e-12 for r in v),
           episodes_improved=sum(r[2]for r in v),episodes_lost=sum(r[3]for r in v))
    check(len(out)==5)
    return out

def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='cae1b1aba3e0270a499dd4753ff21ad28d45061d4a2e6b57054186d512630af0')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('divide_mass',1<<20),))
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


EXPECTED={"core": "de5c7f268ebbe1ee85b63c192a33c88f5d53b0eee1eb09642ca4d304fffff1c4", "object": "0dec877b90523011c6dcfd5b0b4e38cc4fd41e04f315534bccefb20cfbce3070", "compiler": "9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991", "elf": "58baefb4cfe19cf09d6933b60e4a12126bb7c83d554a60098f379edee05e0b26", "bytes": 13720, "rebuilt_twice": True}
ROWS=[["P9478",450141,"ddb081076e73d8eabb6d59d9feb95f86062e34e667737e354f12b0e8eb7d046a"],["P9479",450051,"917de4433508d5e00d0e349ef1d2d0ee565cd96cb2e275548c38193b098d782a"],["P9480",69440,"a22f2c05bb49e032a6d1c9090233902af78915bbff991071be0aa83458862d15"],["P9481",450144,"64af6e9ec7dafc78b24933ff2c7beb49b569fbb6f538d952176b0d025e0047d3"],["P9482",450133,"a73572182353ab3bee343438071af1ba17d94abff6e4e0d21d38bb752da679fa"],["P9483",92745,"6d60aa1744e5bee2c8279ca0e03b678ef43cbd5f37c9a6d166c2e21e2f0f4363"],["P9484",449870,"fa788ebb94f6332d917a6a39c5695057a13052efc4efa8be7ac3ff90f3aaa4f5"],["P9485",129316,"d7be819bf9da57ecb109f8a81324cd962f182a57b9d648dffa6af8e1cf799632"],["P9486",450147,"b0186420726f3c4152d274d7f8bf8030cb0cb131b0e5579a96c274653f7e42fb"],["P9487",450004,"46761beb5cf7fc0a1fa4a2b60b8ddb53db7233b2263429a87e9f18c74199146b"],["P9488",72181,"8b49a36ec669b2885e5d94c76ca8b6198ce034b4965d7b6930c996ce4b80b378"],["P9489",450149,"9c89ffedfdb2f9aefe9f27270baff0344da458d9651d1f32e5d1cddd1850226f"],["P9490",450123,"421f15929c7c707cb0ee9083ce6445c7946bbe11e6fd0ba5b88b98125b9b8ee2"],["P9491",81612,"6346e45a73e540f6ae6008734f643344ed0b9f3f4f718c3ab2c43addf2cbf122"],["P9492",450151,"8915221a37bb0dc357172744768d5c16465268c3045f65cc13b2f46228975e86"],["P9493",450079,"89420c0d400fe82ebec271348117d9e5acf470834ec894798390fe50102a2710"],["P9494",69986,"4ca70eb1f186d81656c75066ab6675724278776537264c81f4b1eaa80f54b284"],["P9495",450149,"7578df4318275dd73e02cc2c72ff54acf5836b5cac46e8ec9eb06b26a81a15c3"],["P9496",449946,"147295250040214acd45d52440b70294af25fbf99852966216a9568190b59c0c"],["P9497",50888,"86e261c7f01cb1ff33cfbc3f6fb7fa06a7496b529aaa4b89770501767a7ea27d"],["P9498",450142,"2a93d6dcdd3dfc18f06e93df70e34710197ce5bdaa79b2fe19bfe2a17c843225"],["P9499",449934,"d31a35090349906d901c391de16879e830f4fa0dc5d050df026d3c228e2835df"],["P9500",70843,"91de916c15637ac3b1fba581cd344dc30dc0a307ab65de212f547edce70c49a6"],["P9501",450140,"9c31154b9450028694d955ff66471f0ac565d404fd0a97009db8c9647a64ff47"],["P9502",449949,"afaf874c455e74d43deaa6d1a3945c379568bbd76efb70cb31683d843faf6641"],["P9503",59849,"8753381cfbf46546fa8692c5b9d9b9c73b465f02f0b233ba46f71e744665a08e"],["P9641",480000,"d8a369a007d561c3fcde024e11a4018ca9d02f723a686a9c22b037d8bcd4cfca"],["P9642",380050,"dcb33b96ddc09152514a5aa5b9162b704aab9b98f8b3b2f363ed35c55855cc79"],["P9643",480000,"faa401a47b9872cdce32a6156d62124d335376c768ae2cc64a911b81d428a483"],["P9644",380940,"aceb4f0295be9a587413ba81785e8cb357a1dec49cb40870b75e748375ae4989"],["P9645",480000,"400a1adf55e0cdfc170c30bbf3fb760bee6df4e05bdf19c479e01f989be430bb"],["P9646",386549,"de3e236457ddfb9dc53c05683d8b566073fffc6d9020f11c2bfc0745284871aa"],["P9647",480000,"4cff2af5089d0504af5fa06bff3d7ec272d85076925e297e80d4ae0ce4ca9aaf"],["P9648",386871,"51b3242e47186cc1ad430027279b74339d3a6fc2aa86e553b20284ac8471ab72"],["P9935",960355,"0d116c65a2cd12983199004540e1e9e661dfa0fb55c8ecfac25ff18913201c2e"],["P9936",951406,"4648d9c979cc619ad9c19df632b1a6cd03a255074098c87b33c8ec7ed043f5f7"],["P9937",972685,"c3eeba891d106de9e0d379bc2be306f1c783e04b5a770599b9ba7a031026113f"],["P9938",993246,"411a717ce14aa02f8d4f403af3c55c355e92dc7a6674cb474fdc6356e1008f95"],["P9939",969941,"00ea28a3a617bd0d9f1691e28dbd32120a2e385477a677c582202e190c9fe2fa"],["P9940",970495,"7fc6c83c848edb3cd4f8aec9c3a3d8ee75a9d5a6813388335bca26eb493fe1ab"],["P9941",982115,"7dc214e876c43a54b4cdf0b2839622d42ad3e3e665de95e5b8bcd8a8955a9e47"],["P9942",971349,"8ad73ad64dba5091b0a7acce35ba74663a384420560b4bfc42dcc7f88a4e8a4b"],["P9943",465949,"f035d7ca6395644eb987adf3d7e4c15f39debc4b0a16d5f90c050cc2e76eb72c"],["P9944",579791,"713b8c014ae0681b356c2d4a6825b214dedf67aaa874b08669388ec5f80f22f0"]]
def main():
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('train13',type=Path)
    p.add_argument('train14',type=Path)
    here=Path(__file__).resolve().parent
    p.add_argument('--index',type=Path,default=here/'history_division_map.json')
    p.add_argument('--source',type=Path,default=here/'divide_mass.hepta')
    p.add_argument('--compiler',type=Path)
    p.add_argument('--write-patch',type=Path)
    p.add_argument('--materialize',action='store_true')
    a=p.parse_args()
    ids=json.loads(a.index.read_text());check(len(set(ids.values()))==len(ids)==44)
    b=a.train13.read_bytes();c=a.train14.read_bytes()
    check(sha(b)=='fd955f274824e4a6ab433b91e575ef89511e8dd06049c2eabecaee16a7a9110f' and sha(c)=='5a66dd67edd204e6382c0216e74f4484100e234793ce0d4aa601904c6196c06d')
    old=[];new=[]
    r13=rebuild13(a.cache,ids,json.loads(b),lambda k,x:old.append((k,x)))
    r14=rebuild14(a.cache,ids,json.loads(c),lambda k,x:new.append((k,x)),a.materialize)
    for key,n,h in ROWS:
        data=get(a.cache,ids[key],n,h)
        if key=='P9943':
            with zipfile.ZipFile(io.BytesIO(data))as z:
                check(len(z.infolist())==14 and sum(m.file_size for m in z.infolist())<8<<20)
                check(z.testzip()is None)
    out=dict(count=len(ROWS),bytes=sum(r[1]for r in ROWS),transport13=r13,transport14=r14,standalone_zip=14,validation14=summary14(new))
    def run(so=None):
        writer=Writer(so)
        a=summary13(old,writer);stats=writer.stress()
        data=bytes(writer.parameter_data)
        check(len(data)==1064)
        return dict(direct=a,writer=stats,patch_sha256=sha(data),patch_bytes=len(data)),data
    ref,data=run()
    if a.compiler:
        with tempfile.TemporaryDirectory(prefix='division_',dir=here)as tmp:
            info,so=build(a.compiler,a.source,Path(tmp));check(info==EXPECTED)
            native,emitted=run(so)
            check(native==ref and emitted==data);out['build']=info
            data=emitted
    if a.write_patch:
        with a.write_patch.open('xb')as w:w.write(data)
    out.update(ref)
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':main()

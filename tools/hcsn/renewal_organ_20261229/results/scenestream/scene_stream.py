"""No-answer CPU verification. Only the frozen input and prediction hashes are accepted."""
import ctypes as C, hashlib, json, os, shutil, struct, subprocess, sys, tempfile, time
from collections import Counter, defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
SOURCE={"story_scene.py": "2bbb5df9312decc6667d88bb6877fb08f019441a52e4897fab435964eb7c8ff0", "story_cell.py": "364e34b45c157390b7a4804b13453de42b9ccdd0c1c168f88ff7620d2025ec40", "story_organ.py": "be88ebf2466a78fb6b29bfc73266119a226a2c69099e2ae07f434999a6da7269", "story_weights.py": "81cb78131249a0fbd65a1c1a821272487dd004cca4455de3056b366f83a4ff52", "story_field.json": "986c9bf637086e18ab026f9b6bd8d1ffffe1009050397a8ba29caa85281d3d13", "lexical_head.json": "ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781", "lexical_projection.py": "5c872e5d1f6f06c1833d7c86643119f57069f8d63872214ec958cc9b80e608dc", "core_small.py": "571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1", "mq_synapse.py": "0fdc9e515acfd043ab09ac510059df23e4ae96313dab3024bc6594626d32ff41", "eventfield_build.py": "451c9ad2fe18ba701ffc76d13b54c6793446eaeb69bc380bb816ba53ccdfef7b", "eventfield_native.py": "8eb88a3b6b84d733a541a887ff248377e9dc1d5978801f34a1ad09b9cd93a61a", "eventfield.hepta": "002d4eebfae516ae6e3bf41d257881b0455ce0c91ca3bc56d5299e783d808505", "eventfield.b64": "8c0e1fe4a61828aa8344f3ee21f577db79f00675fd9cc2e37d019616e7d786ee", "story_blind.py": "e033606e736760af641f4097dc1571a2dde59cccdb4632186576e03f40050b2a", "story_self.py": "7e72f75038682656550838ea4456f361df742f402ac7c61c74ca95f6331be04b"}
ROOM={'room_native.py':'3e5286e04f8cc168c13c7265ae15c2bf1ed576bba02f95a4ec6192fd95da7d51',
      'build0/room9.so':'4931a4542c708f62641d772bc86c84832d6d6cf2d66706b8244c4edb2e67cdd5'}
INPUT='8ae68715f422b7dd8b3bf4cf2d9c69470199fc128ef8b00fa2e2b680c7596ddd'
PRED='cb42cd71944ed7670be9c5733efd19ec461f9134236da13d78622bab8fd3ee77'
CHILD='1285074ffedf516e216d8ea950ac8f1d67f91fa781300e1054917f108f2cc582'
U64=C.c_uint64
U32=C.c_uint32
State=U64*1536
Codes=U32*25
Order=C.c_uint16*84
V=C.c_void_p
COUNT=U64*3
WORDS=struct.Struct('<6Q')
def digest(data):return hashlib.sha256(data).hexdigest()
def checked(p,h):
    data=p.read_bytes()
    if digest(data)!=h:raise ValueError('SHA256 mismatch '+p.name)
    return data

def bind():
    cc=shutil.which('gcc')
    flags=['-std=c11','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror','-fPIC','-shared']
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        out=Path(d)/'bridge.so'
        subprocess.run([cc,*flags,'scene_bridge.c','-o',str(out)],check=True,cwd=HERE)
        lib=C.CDLL(str(out))
        build=dict(compiler=subprocess.check_output([cc,'-dumpfullversion'],text=True).strip(),
                   flags=flags,bridge_sha=digest(out.read_bytes()))
    for name,args in [('scan',[V]*4+[C.c_size_t]+[V]*4),('expand',[V]*4),
                      ('specialize',[V]*3+[C.c_size_t]+[V]*2)]:
        fn=getattr(lib,name)
        fn.argtypes=args
        fn.restype=C.c_int
    return lib,build

def measure(cost,k,fn,*args):
    cpu0=time.thread_time_ns()
    wall0=time.perf_counter_ns()
    z=fn(*args)
    cost[k]['wall_ns']+=time.perf_counter_ns()-wall0
    cost[k]['cpu_ns']+=time.thread_time_ns()-cpu0
    cost[k]['calls']+=1
    return z

def template(scene,story,q):
    seq,ns=scene.encode(story,q)
    return seq,ns,b''.join(WORDS.pack(*row)for row in seq)

def substitute(seq,a,b):
    out=[]
    for o,d,x,g,k,t in seq:
        if o==17:g,k=a,b+25
        if o==16:
            x=k=x-1+(x-26>=b)
            g=a
        out.append((o,d,x,g,k,t))
    return out

def group(q):
    if q.startswith('where was '):return 'past'
    if q.startswith('where is '):return 'present'
    if q.startswith('is ') and ' in ' in q:return 'maybe'
    if q.endswith(' carrying'):return 'count' if q.startswith('how many') else 'list'
    if q.startswith(('who ','what did ')):return 'ledger'
    if q.startswith(('what color ','where will ','why did '))or q.endswith(' afraid of'):return 'attributes'
    return 'spatial'

def run(src,roomlib,inpath,predpath):
    if not __debug__ or sys.byteorder!='little' or C.sizeof(V)!=8:raise RuntimeError('require native little-endian 64-bit, no -O')
    os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    for path,files in ((src,SOURCE),(roomlib,ROOM)):
        for name,sig in files.items():checked(path/name,sig)
    sys.path[:0]=[str(src),str(roomlib)]
    from story_scene import Scene
    from story_cell import ident,LOC,OB,text,TOKENS,ROOMS,ALT
    from story_organ import set_up,seal
    from room_native import Kernel
    raw=checked(inpath,INPUT)
    rows=[json.loads(x) for x in raw.splitlines()]
    assert len(rows)==20000 and all(set(r)=={'question','story'} for r in rows)
    del raw
    stories=defaultdict(list)
    for i,row in enumerate(rows):stories[tuple(row['story'])].append(i)
    engine=set_up(src/'story_field.json',src/'lexical_head.json',src/'eventfield.b64')['main']
    assert seal(engine.w)==CHILD
    scene=Scene(engine.w,engine.eng,engine.codebook,False)
    lib,build=bind()
    native=Kernel(roomlib/'build0'/'room9.so')
    f=C.cast(engine.eng.fn,V)
    r=C.cast(native.fn['fast32'],V)
    w=scene.field
    assert LOC==list(range(26,35)) and OB==list(range(22,26))
    assert [scene.codes[x]for x in ('set','past','follow','relation')]==[1,16,17,19]
    assert scene.live['second'] and w[2] and not w[3] and w[38] and not w[39]
    assert len(w)==64 and C.sizeof(State)==12288 and C.sizeof(Codes)==100
    def question(a,b):return 'Where was '+TOKENS[a]+' before the '+ROOMS[b-1]+'?'
    def token(k):return TOKENS[25+k] if k else ''
    canonical=question(1,1)
    cost=defaultdict(Counter)
    stats=Counter()
    diff=defaultdict(Counter)
    answers=[None]*len(rows)
    tags=[None]*len(rows)
    for j,(story,indices) in enumerate(stories.items()):
        # Phase 1. No q, no per-example metadata. Scan carried state exactly once per ordered group.
        s,ns,buffer=measure(cost,'encode_neutral',template,scene,story,'')
        z=State()
        ids=Codes()
        order=Order()
        st=COUNT()
        code=measure(cost,'scan_neutral',lib.scan,f,r,w,buffer,len(s),z,ids,order,st)
        if code:raise ValueError(('scan',code))
        ex=(C.c_uint8*250)()
        code=measure(cost,'expand_25x10',lib.expand,r,ids,z,ex)
        if code:raise ValueError(('expand',code))
        # Phase 2. Independent native target streams, queried only after the neutral state is complete.
        ts,ns2,tbuf=measure(cost,'encode_template',template,scene,story,canonical)
        special=(C.c_uint8*225)()
        ts_stats=COUNT()
        code=measure(cost,'specialize_25x9',lib.specialize,f,w,tbuf,len(ts),special,ts_stats)
        if code:raise ValueError(('specialize',code))
        assert ns==ns2 and [row for row in ts if row[0] not in (16,17)]==s
        assert len(ts)==len(s)+9*ts_stats[0]
        # Segmentation check against native single call and direct scalar interpreter.
        zz=engine.eng.step(s,w,True) if s else State()
        assert bytes(z)==bytes(zz)
        # Cross-check substitution against an independently encoded rotating pair each story.
        a,b=1+j%25,1+j%9
        q=question(a,b)
        assert scene.encode(story,q)==(substitute(ts,a,b),ns)
        sample=scene.infer(story,q)
        assert sample==token(special[9*(a-1)+b-1])
        stats.update(dict(stories=1,unique_statements=len(story),neutral_rows=len(s),
                    groups=st[0],compressed_updates=st[1],unknown_updates=st[2],
                    order_entries=sum(bool(x)for x in order),nonempty_codes=sum(bool(x)for x in ids),
                    current_pairs=25,known_current=sum(bool(ex[i])for i in range(0,250,10)),
                    history_blocks=ts_stats[0],fallback_nonzero=ts_stats[1],native_specialized_calls=ts_stats[2],
                    expanded_native_calls=25,neutral_empty=not s,specialized_empty=not ts,
                    specialized_rows=225*len(ts),specialized_rows_one_subject=9*len(ts),
                    all_pairs=225,nonempty_specialized=225-bytes(special).count(b'\0'),
                    populated_history_pairs=9*sum(bool(x) for x in ids)))
        stats['max_neutral_rows']=max(stats['max_neutral_rows'],len(s))
        stats['max_template_rows']=max(stats['max_template_rows'],len(ts))
        packed=b''.join(bytes(ex)[i+1:i+10]for i in range(0,250,10))
        stats['nonempty_compressed']+=225-packed.count(b'\0')
        stats['counterfactual_disagreements']+=sum(x!=y for x,y in zip(packed,special,strict=True))
        # Original user questions. No sealed output has been read.
        for i in indices:
            q=rows[i]['question']
            u=text(q)
            p=[ident(wd)for wd in u.split()if ident(wd)]
            tag=tags[i]=group(u)
            before=engine.eng.rows
            legacy=measure(cost,'original_legacy_infer',engine.infer,story,q)
            stats['original_legacy_rows']+=engine.eng.rows-before
            before=engine.eng.rows
            direct=measure(cost,'original_scene_infer',scene.infer,story,q)
            stats['original_scene_rows']+=engine.eng.rows-before
            raw_answer=scene.decode(q,z,ns) if s else ''
            def readout():
                if tag in ('past','present'):
                    assert 1<=p[0]<=25
                    target=0
                    if tag=='past':
                        assert len(p)==2 and p[-1] in LOC
                        target=p[-1]-25
                        assert direct==token(special[9*(p[0]-1)+target-1])
                    return token(ex[10*(p[0]-1)+target])
                if not s:return ''
                if tag=='maybe':
                    a=p[0]
                    assert 1<=a<=21 and len(p)>=2
                    pos=ex[10*(a-1)]
                    if pos:pos+=25
                    alt=z[3*(ALT+a)]
                    if alt and p[-1]in(pos,alt):return 'maybe'
                    return 'yes' if pos==p[-1] else 'no'
                if tag=='list':
                    a=p[0]
                    assert 1<=a<=21
                    wq=State.from_buffer_copy(z)
                    for k in range(4):
                        t=order[4*(a-1)+k]
                        wq[3*(488+k)]=int(t>0)
                        wq[3*(488+k)+2]=t
                    return scene.decode(q,wq,ns)
                return scene.decode(q,z,ns)
            chosen=answers[i]=measure(cost,'original_postread',readout)
            diff[tag].update(dict(rows=1,compressed_empty=chosen=='',unaugmented_vs_scene=raw_answer!=direct,
                                  enhanced_vs_scene=chosen!=direct,legacy_vs_scene=legacy!=direct,
                                  enhanced_vs_legacy=chosen!=legacy))
        if not (j+1)%4000:print('completed',j+1,file=sys.stderr,flush=True)
    # Only now open the sealed predictions. No answer key is consumed.
    sealed=checked(predpath,PRED)
    old=[json.loads(x)for x in sealed.splitlines()]
    for pred,prev,tag in zip(answers,old,tags,strict=True):diff[tag]['enhanced_vs_sealed']+=pred!=prev
    outsha=digest(b''.join((json.dumps(x,ensure_ascii=False)+'\n').encode()for x in answers))
    return dict(input=INPUT,prediction=PRED,child=CHILD,output=outsha,
        rows=len(rows),statements=sum(len(row['story'])for row in rows),
        counts=stats,by_query=diff,timing=cost,build=build,bytes=dict(scene=C.sizeof(State),
        online_extra=C.sizeof(Codes),order_extra=C.sizeof(Order),special_history_inside_scene=48),
        files={k:digest((HERE/k).read_bytes())for k in ('scene_bridge.c','scene_stream.py')})
if __name__=='__main__':
    print(json.dumps(run(*[Path(x).resolve()for x in sys.argv[1:]]),sort_keys=True,indent=1))

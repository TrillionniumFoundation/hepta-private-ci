"""Synthetic parity checks against the pinned clock_live.py. No external evaluator."""
from pathlib import Path
import hashlib,json,sys,time,random,struct
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mass_asm import source,BANK,BASE
from mass_live import Engine,MassLive,SIZE,LIMIT,MASK,PROGRAM
REFERENCE='b6865148315793f395707b617bcbcc55ab6fa6d64942fbfc275409d84fa4f9a5'
CASES=((32,3246901351,32,620,1),(96,77924891280687347502274969728,32,15129,-1),
       (32,4215329416,43,9603,1),(96,68909475248908073476082703720,2,1429,1))

def verify(flag):
    if not flag:raise ArithmeticError('mismatch')

def load_reference(path):
    raw=Path(path).read_bytes()
    verify(hashlib.sha256(raw).hexdigest()==REFERENCE)
    m={'__name__':'clock_reference'}
    exec(compile(raw,'clock_live.py','exec'),m)
    verify(BANK==m['BANK'])
    return m['Live']

def sign(x):
    return int(x>0)-int(x<0)

def fail(fn):
    try:fn()
    except ValueError:return True
    return False

def reference(c,parent,l,h,d):
    x,y=(c.m,c.p)if parent==1 else(c.p,c.m)
    a=d*sum(x)+h*x[0]
    b=(d+l)*sum(y)+h*y[0]
    return sign(a-b),a,b

def check_weights(e):
    cases=0
    for i,m in enumerate(BANK):
        for j,(u,v,w,z)in enumerate(m):
            for x,y in ((0,0),(0,MASK),(MASK,0),(1,1),(MASK,MASK)):
                c=u+v-1
                d=w+z-1
                p=x*u+y*v+c
                q=x*w+y*z+d
                want=[p%BASE,q%BASE,p//BASE,q//BASE]
                name=f'mix{i}s{j}'
                args=x,y,c,d
                verify(e.call(name,*args)==e.public(name,*args)==want)
                cases+=1
    verify(e.call('gather',*([MASK]*12),11)==[MASK,11])
    for a,b,c in ((65536,0,0),(1,0,65535),(1,65535,0)):
        args=(MASK,)*4+(a,a+b,c,a+c-1,a+b+c-1,1)
        verify(e.call('utility',*args)==e.public('utility',*args)==[MASK,MASK,a+c-1,a+b+c-1,1])
    return cases

def check_tree(e,Live):
    front=[Live().pack()]
    n=0
    for depth in range(8):
        nxt=[]
        for snapshot in front:
            for s in (-1,1):
                x=Live.restore_trusted(snapshot)
                y=MassLive.restore_trusted(snapshot,e)
                x.feed(s);y.feed(s)
                verify(x.pack()==y.pack())
                n+=1
                nxt.append(x.pack())
        front=nxt
    return n

def end(e,x,y):
    verify(y.weights()==(tuple(x.p),tuple(x.m)))
    verify(y.totals()==(sum(x.p),sum(x.m)))
    verify(y.direction()==sign(sum(x.p)-sum(x.m)))
    for i in range(12):verify(y.direction(i)==sign(x.p[i]-x.m[i]))
    scores=0
    for parent in (-1,1):
        verify(y.aggregate(parent)==-parent*y.direction())
        verify(y.component0(parent)==-parent*y.direction(0))
        for l,h,d in ((0,0,1),(48,16384,64),(1,3,7),(65535,0,1),(0,65535,1),(0,0,65536)):
            verify(y.score(parent,l,h,d)==reference(x,parent,l,h,d))
            scores+=1
        for lo,hi,a,b in ((0,5,0,7),(42,48,16377,16384)):
            v=[reference(x,parent,l,h,64)[0]for l in range(lo,hi+1)for h in range(a,b+1)]
            verify(y.box(parent,lo,hi,a,b,64)==(min(v),max(v)))
    expected=x.terminal()
    verify(y.terminal()==expected)
    verify(y.aggregate(1)==sign(expected[1]-2*expected[0]))
    verify(fail(lambda:y.feed(-1))and fail(y.pack)and fail(y.terminal))
    verify(fail(lambda:y.compare(True)) and fail(lambda:y.compare(1,65536,0,1)))
    return scores

def words():
    rng=random.Random(933821)
    for s in (-1,1):
        yield (s,)*96
        yield (s,-s)*48
    for n in (16,24,32,48,72):
        yield (1,)*n+(-1,)*(96-n)
    for _ in range(3):yield tuple(2*rng.randrange(2)-1 for _ in range(96))

def check_stream(e,Live):
    frames=ends=scores=maxbits=0
    digest=hashlib.sha256()
    transitions=0
    for seq in words():
        x=Live();y=MassLive(e)
        for i,s in enumerate(seq):
            if i in (15,16,23,24,31,32,33,47,48,71,72,95):
                x=Live.restore_trusted(y.pack())
                y=MassLive.restore_trusted(x.pack(),e)
                transitions+=1
            x.feed(s);y.feed(s)
            a=x.pack()
            verify(a==y.pack())
            maxbits=max(maxbits,max(x.p+x.m).bit_length())
            digest.update(a)
            frames+=1
            if y.t in (32,96):
                ends+=1
                scores+=end(e,Live.restore_trusted(a),MassLive.restore_trusted(a,e))
            else:
                verify(fail(y.terminal)and fail(y.direction))
        verify(fail(lambda:y.feed(1)))
    return dict(frames=frames,endpoints=ends,restores=transitions,max_bits=maxbits,
                integer_scores=scores,sha256=digest.hexdigest())

def check_shapes(e,Live):
    bad=[b'',bytes([97])+bytes(SIZE-1),bytes(SIZE)]
    y=MassLive(e)
    for z in (1.0,None,True,0,-2):verify(fail(lambda:y.feed(z)))
    verify(y.t==0)
    for i in range(97):
        raw=y.pack()
        verify(Live.restore_trusted(raw).pack()==MassLive.restore_trusted(raw,e).pack())
        if i in (0,16,17,24,25,32,33,48,49,72,73,96):
            for slot in (0,9,10,11,12,21,22,23):
                start=1+slot*LIMIT
                v=int.from_bytes(raw[start:start+LIMIT],'little')
                bad.append(raw[:start]+(0 if v else 1).to_bytes(LIMIT,'little')+raw[start+LIMIT:])
        if i<96:y.feed(1)
    for z in bad:verify(fail(lambda:Live.restore_trusted(z))and fail(lambda:MassLive.restore_trusted(z,e)))
    # Shape passes for an unreachable fabricated snapshot. It is not evidence of provenance.
    cap=640**96
    raw=bytes([96])+cap.to_bytes(LIMIT,'little')*24
    x=Live.restore_trusted(raw);y=MassLive.restore_trusted(raw,e)
    verify(y.score(1,65535,0,1)==reference(x,1,65535,0,1))
    verify(x.terminal()==y.terminal())
    return dict(invalid_snapshots=len(bad),valid_ticks=97,synthetic_limit_bits=cap.bit_length(),
                shape_only_unreachable_accepted=True)

def f32(x):
    return struct.unpack('f',struct.pack('f',x))[0]

def counterexamples(e,Live):
    rows=[]
    for n,v,l,h,parent in CASES:
        x=Live();y=MassLive(e)
        for i in range(n):
            s=2*((v>>i)&1)-1
            x.feed(s);y.feed(s)
        verify(x.pack()==y.pack())
        direction,a,b=y.score(parent,l,h,64)
        verify((direction,a,b)==reference(x,parent,l,h,64))
        shift=1<<max(a.bit_length(),b.bit_length())
        lossy=sign(f32(a/shift)-f32(b/shift))
        near=[y.compare(parent,l,k,64)for k in (h-1,h,h+1)]
        verify(y.box(parent,l,l,h-1,h+1,64)==(min(near),max(near)))
        rows.append(dict(n=n,mask=str(v),parent=parent,l=l,h=h,den=64,sign=direction,
                         normalized_fp32=lossy,adjacent_eta=near,
                         aggregate=y.aggregate(parent),component0=y.component0(parent)))
    verify(rows[0]['adjacent_eta']==[-1,-1,1]and rows[1]['adjacent_eta']==[1,-1,-1])
    verify(all(r['normalized_fp32']==0 and r['sign']==1 for r in rows[2:]))
    return rows

def timing(e,Live):
    rows=[]
    seqs=list(words())[:3]
    for n in (32,96):
        for variant,repeat in (('reference',300),('hia',1),('read_verified_snapshot',8)):
            total=calls=steps=0
            for seq in seqs:
                q=Live()
                for s in seq[:n]:q.feed(s)
                raw=q.pack()
                expected=reference(q,1,48,16384,64)[0],q.terminal()
                c0=e.calls;t0=e.steps
                start=time.process_time_ns()
                for _ in range(repeat):
                    if variant=='read_verified_snapshot':y=MassLive.restore_trusted(raw,e)
                    else:
                        y=MassLive(e)if variant=='hia'else Live()
                        for s in seq[:n]:y.feed(s)
                    decision=y.compare(1,48,16384,64)if variant!='reference'else reference(y,1,48,16384,64)[0]
                    verify((decision,y.terminal())==expected)
                total+=time.process_time_ns()-start
                calls+=e.calls-c0
                steps+=e.steps-t0
            rows.append(dict(n=n,variant=variant,count=repeat*len(seqs),cpu_ns=total,
                             vm_calls=calls,vm_steps=steps))
    return rows

def run(deps,clock,out):
    Live=load_reference(clock)
    e=Engine(deps)
    result=dict(reference=REFERENCE,program=PROGRAM,weight_cases=check_weights(e),
        prefixes=check_tree(e,Live),stream=check_stream(e,Live),
        shapes=check_shapes(e,Live),examples=counterexamples(e,Live))
    result.update(vm_calls=e.calls,vm_steps=e.steps,rotations=e.rotations)
    runtime=timing(e,Live)
    out=Path(out)
    out.mkdir(exist_ok=True)
    for name,d in (('mass_report',result),('mass_times',runtime)):
        raw=(json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
        (out/(name+'.json')).write_bytes(raw)
        print(name,len(raw),hashlib.sha256(raw).hexdigest(),d)
    (out/'mass.hepta').write_text(source())

if __name__=='__main__':
    run(*sys.argv[1:])

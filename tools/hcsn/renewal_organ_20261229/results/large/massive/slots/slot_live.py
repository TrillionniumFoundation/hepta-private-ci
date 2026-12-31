"""Native clock and target-specific dynamic edits. Replay anonymous level summaries without reference answers."""
from slot_native import Body,formulas,decode,kernel,ct,Path
from slot_child import *
import subprocess,struct
CHILD='abec14c69169eb246a69280c6961d2c08289c29de239b826f9b689df5eb239a1'
TEST='4f2216e9ec0eef650b713ed8851342d24bc6781c5789b64bf6229f16d01b80b7'
SIGNATURE={'sensed':3,'rested':2,'signal':4,'prefer':3,'legacy':4,'after':4,'bell':4,'book':4,
    'acceptlevel':3,'applygain':3}
def lower(C,name,only=None):
    need(C.dtype==np.dtype('<i2') and C.shape==(512,60)and not C[248:].any(),'code')
    A=C.astype('i8')
    neg=np.maximum(-A,0).sum(0)
    shift=int(neg.max())
    cap=shift+int(np.maximum(A,0).sum(0).max())
    need(cap*64+59<2**63,'capacity')
    args='p:u64,q:u64,r:u64,s:u64'
    src=['fn '+name+'('+args+') -> (u64) effects(read,write,trap) entry(b0)','block b0('+args+')']
    literals={};flags={}
    def val(s,t='u64'):
        key='u'+str(len(src))
        src.append('  '+key+':'+t+' = '+s)
        return key
    def num(n):
        n=int(n)
        if n not in literals:literals[n]=val('const() {"value":%d}'%n)
        return literals[n]
    def flag(i):
        if i not in flags:
            word='pqrs'[i//62]
            z=val('bit.and('+word+','+num(1<<(i%62))+')')
            flags[i]=val('compare.gt('+z+','+num(0)+')','bool')
        return flags[i]
    best=None
    for j in (range(60) if only is None else (only,)):
        acc=num((shift-int(neg[j]))*64+59-j)
        for i in np.flatnonzero(A[:,j]):
            v=int(A[i,j])*64
            inc=val('select('+flag(int(i))+','+num(max(0,v))+','+num(max(0,-v))+')')
            acc=val('int.add.checked('+acc+','+inc+')')
        if best is None:best=acc
        else:
            test=val('compare.gt('+acc+','+best+')','bool')
            best=val('select('+test+','+acc+','+best+')')
    src+=['  ret('+best+')','end']
    return '\n'.join(src)+'\n',shift,cap



def control():
    # State holds a committed value in the low 16 bits and a veto latch in bit 16.
    b=Body('acceptlevel',3)
    flag=b.val('bit.and(v0,'+b.num(65536)+')')
    y=b.val('compare.eq(v2,'+b.num(1)+')','bool')
    deny=b.val('bit.or(v0,'+b.num(65536)+')')
    change=b.val('select('+y+',v1,'+deny+')')
    locked=b.val('compare.gt('+flag+','+b.num(0)+')','bool')
    s=b.body(b.val('select('+locked+',v0,'+change+')'))
    b=Body('applygain',3)
    value=b.val('bit.and(v2,'+b.num(65535)+')')
    shift=b.val('int.mul.checked('+value+','+b.num(64)+')')
    edited=b.val('int.add.checked(v1,'+shift+')')
    win=b.val('compare.gt('+edited+',v0)','bool')
    return s+b.body(b.val('select('+win+','+edited+',v0)'))
def compose(d,hia,banks,storage,feedback,child):
    ref=(Path(kernel.__file__).parent/'affine_step.hepta').read_bytes()
    need(sha(ref)=='f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f','core')
    lines=ref.decode('ascii').splitlines()
    lines[0]='hia-asm.v1 hepta.hia.program.v8 hepta_dispatch'
    lines[1]='exports('+','.join(SIGNATURE)+')'
    s='\n'.join(lines)+'\n'+formulas()+control()
    index,field,support=allocate(feedback)
    rec=pinned(child/'slot_child.json',CHILD)
    base=storage/'intent_1B.npz'
    pack=child/'feedback_heads.npz'
    need(sha(base.read_bytes())==DIGEST and sha(pack.read_bytes())==rec['sha256'],'weight files')
    H,_=source(banks,'1B',Extension().M)
    with np.load(base,allow_pickle=False)as f,np.load(pack,allow_pickle=False)as z:
        W=f['selected']
        C=codes(H,W)
        W[ROWS]=z['m1_1B']
    V=codes(H,W)
    need(digest(W)==rec['params']['1B']['arms']['1']['matrix'] and
        np.array_equal(V,design(C,index,field,support,1)),'projection')
    shifts={}
    for key,mat,target in [('legacy',C,None),('after',V,None),('bell',C,2),('book',C,9)]:
        seg,lo,hi=lower(mat,key,target)
        need(lo==125 and hi<2**31,'shared bias')
        s+=seg
        shifts[key]=[lo,hi]
    sourcefile=d/'dispatch.hepta'
    sourcefile.open('xb').write(s.encode('ascii'))
    print(sourcefile.name,sha(sourcefile.read_bytes()),flush=True)
    asm,native,_=kernel._compiler(hia)
    program=asm.assemble_program(s,source_name=sourcefile.name).as_dict()
    log={}
    for kind,name in [('object','dispatch.o'),('shared','dispatch.so')]:
        p=d/name
        result=native.build_program_machine(program,p,**({'kind':'object'}if kind=='object'else{}))
        need(result['ok']and result['artifact_sha256']==sha(p.read_bytes()),'build')
        log[kind]={k:result[k]for k in ('implementation_sha256','core_sha256','artifact_sha256','machine_text_sha256',
            'artifact_bytes','machine_text_bytes','target')}
        print(name,result['artifact_sha256'],p.stat().st_size,flush=True)
    need(log['object']['machine_text_sha256']==log['shared']['machine_text_sha256'],'text')
    need(subprocess.check_output(['nm','-u',d/'dispatch.o']).split()==[b'U',b'abort'],'imports')
    lib=ct.CDLL(str((d/'dispatch.so').resolve()))
    for name,n in SIGNATURE.items():
        fn=getattr(lib,name);fn.argtypes=[ct.c_uint64]*n;fn.restype=ct.c_uint64
    return lib,C,V,index,field,dict(compiler=log,program=sha(sourcefile.read_bytes()),shifts=shifts)
def build_feedback(m,A,P,spans,mask,ask,field):
    group,r,caps,old,target=offer(A,P,spans)
    jobs=proposals(group,r,caps,mask)
    state=[0]*513
    levels=[];reads=0
    for key,items in sorted(jobs.items()):
        for req,ids in sorted(items.items()):
            accept=1
            for i in ids:
                reads+=1
                if not ask(i,DIRECTIONS[key]):accept=0;break
            need(0<req<65536 and req>state[key],'order')
            before=state[key]
            state[key]=m.acceptlevel(before,req,accept)
            levels.append((key,req,accept))
            if not accept:
                need(m.acceptlevel(state[key],req+1,1)==state[key],'latch')
                break
    need([s&65535 for s in state]==field and reads==99,'feedback')
    return state,levels
def pack(ids):
    z=[0]*4
    for j in ids:
        k=int(j)
        need(0<=k<248,'flag')
        z[k//62]|=1<<(k%62)
    return z
def score(m,idx,words,state):
    previous=m.legacy(*words)
    if not idx:return previous
    one=(m.bell if idx%8==0 else m.book)(*words)
    return m.applygain(previous,one,state[idx])
def check(d,hia,banks,storage,feedback,child,src,pred,test,testpred):
    m,C,V,index,field,log=compose(d,hia,banks,storage,feedback,child)
    A,_,P,spans,mask=panel(src,pred,storage)
    state,levels=build_feedback(m,A,P,spans,mask,bitsource(src),field)
    log['levels']=len(levels)
    log['state']=sha(struct.pack('<513i',*state))
    f=d/'levels.bin'
    with f.open('xb')as out:
        for z in levels:out.write(struct.pack('<HHB',*z))
    print(f.name,sha(f.read_bytes()),f.stat().st_size,flush=True)
    log['feedback']=sha(f.read_bytes())
    manifest=pinned(testpred/'slot_seal.json',TEST)
    need(sha((test/'slot_source.json').read_bytes())==manifest['source'],'test')
    T,_,Q,terms=bank(get(test,'x'),'hcsn',storage/'intent_1B.npz')
    for label,B,S,tt in [('replay',A,P,spans),('extra',T,Q,terms)]:
        G=offer(B,S,tt)[0]
        assigned=apply(B,G,index)
        ref=assigned@V.astype('i4')
        expected=(ref.max(1)+125)*64+59-ref.argmax(1)
        base=(S.max(1)+125)*64+59-S.argmax(1)
        fixed=[];dynamic=[];old=[];reset=[]
        for x,i in zip(assigned,G):
            args=pack(np.flatnonzero(x))
            fixed.append(m.after(*args));old.append(m.legacy(*args))
            dynamic.append(score(m,int(i),args,state))
            reset.append(score(m,int(i),args,[0]*513))
        need(np.array_equal(fixed,expected)and dynamic==fixed and np.array_equal(base,old)and reset==old,'packed')
        rec=dict(n=len(B),changed=int((ref.argmax(1)!=S.argmax(1)).sum()),
            before=sha(S.argmax(1).astype('u1').tobytes()),after=sha(ref.argmax(1).astype('u1').tobytes()))
        if label=='extra':
            need(rec['after']==manifest['arms']['m1'] and rec['before']==manifest['arms']['base'],'sealed')
        log[label]=rec
    save(d,'dispatch.json',dict(child=CHILD,test=TEST,**log))

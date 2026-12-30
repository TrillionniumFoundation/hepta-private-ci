from pathlib import Path
import ctypes,hashlib,math,struct,base64,zlib,sys,json,argparse,itertools,tempfile
import numpy as np
Q=1<<24
def check(ok):
    if not ok:raise ValueError('identity, bounds or selection')
def digest(data):return hashlib.sha256(data).hexdigest()
def unpack(blob,rows,cols,expected=None):
    z=zlib.decompressobj();limit=rows*cols*4
    b=z.decompress(base64.b64decode(blob,validate=True),limit+1)
    check(z.eof and not z.unused_data and len(b)==limit and (expected is None or digest(b)==expected))
    x=np.frombuffer(b,'<f4').reshape(rows,cols).astype(np.float64)
    check(np.isfinite(x).all())
    return x
def inputs(values):
    check(values.ndim==2 and values.shape[1]==12 and np.isfinite(values).all())
    check(np.max(abs(values[:,:8]))<=8 and np.isin(values[:,8:],[0,1]).all())
    return np.column_stack([np.rint(values[:,:8]*Q),values[:,8:]]).astype('<i8')
def select_ungated(x):
    m=(x[:,8:]==1)&(x[:,4:8]>0)
    y=np.where(m,x[:,:4],-9)
    return np.column_stack([np.zeros(len(x)),y]).argmax(axis=1)
def rules(x,prior):
    a=x[:,:4];v=x[:,4:8];m=x[:,8:]!=0
    contenders=np.where(m&(v>=-1678),a,-(1<<28))
    out=np.where(np.max(contenders,axis=1)<=-1679,0,-1).astype('<i8')
    threshold,gap=(1680,3359)if prior else(1679,3357)
    for t in range(4):
        rest=contenders[:,[k for k in range(4)if k!=t]].max(axis=1)
        eligible=m[:,t]&(v[:,t]>=threshold)&(a[:,t]>=threshold)&(a[:,t]-rest>=gap)
        out[eligible]=t+1
    return out
def corners(x):
    # Exact independent box, coordinates in 1/10000 of one Q24 unit.
    r=Q+5000
    a=x[:,:4]*10000;v=x[:,4:8]*10000;m=x[:,8:]==1
    def winner(y,z):
        u=np.where(m&(z>0),y,-10**15)
        return np.column_stack([np.zeros(len(x),np.int64),u]).argmax(axis=1)
    # Hold is most difficult when every candidate is at its upper corner.
    out=np.where(winner(a+r,v+r)==0,0,-1).astype('<i8')
    for i in range(4):
        delta=np.full(4,r,dtype=np.int64);delta[i]=-r
        bottom=winner(a+delta,v+delta)
        out[bottom==i+1]=i+1
    return out

def grids():
    # Independent finite boundary probes, no observed data or labels used as generators.
    A=[-10000,-1680,-1679,-1678,-1,0,1,1678,1679,1680,5000,6641,6642,6643,6644,10000]
    V=[-1679,-1678,0,1678,1679,1680];M=[0,1]
    k=np.asarray(list(itertools.product(A,A,V,V,M,M)),np.int64)
    blocks=[]
    for i,j in ((0,1),(0,3),(2,3)):
        row=np.zeros((len(k),12),dtype='<i8');row[:,[i,j,i+4,j+4,i+8,j+8]]=k
        blocks.append(row)
    y=np.vstack(blocks)
    check(np.array_equal(corners(y),rules(y,False)))
    return y
def panels(read,j):
    for name,idx in (('initial',12244),('refined',12247)):
        r=read(idx+j);q=unpack(r['raw'],156,7,r['summary']['sha256'])
        group=[]
        for col in (3,5):
            b=np.zeros((156,12))
            for i,n in enumerate(q[:,0]):
                t=int(n);check(t==n and 0<=t<4)
                b[i,[t,t+4,t+8]]=[q[i,col],q[i,col+1],1]
            group.append(b)
        yield name,group
    c,d=read(12253+j),read(12256+j);check(c['inputs']==d['inputs'])
    group=[]
    for r in (c,d):
        z=unpack(r['raw'],234,4,r['sha256']);v=np.zeros((234,12))
        for t,(i,k)in enumerate(itertools.combinations(range(4),2)):
            s=slice(t*39,(t+1)*39)
            v[s,[i,k,4+i,4+k]]=z[s]
            v[s,[8+i,8+k]]=1
        group.append(v)
    yield 'tie',group
    yield 'ordinary',[unpack(c['normal'],128,12)]
def run(ids,cache,execute=None):
    def read(i):
        oid=ids['R'+str(i)]
        f=cache/oid
        check(len(oid)==40 and set(oid)<=set('abcdef0123456789') and not f.is_symlink() and f.stat().st_size<65536)
        b=f.read_bytes()
        check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
        return json.loads(b)
    def apply(z):
        old=rules(z,True);new=rules(z,False)
        check(np.array_equal(corners(z),new))
        check(np.all((old==-1)|(old==new)))
        if execute is not None:check(np.array_equal(execute(z),new))
        return old,new
    source=read(12239)['results'];stress=read(12240)
    modes={};all_x=[];all_y=[]
    for j,size in enumerate(['0.1B','0.5B','1B']):
        base=read(12236+j)
        check(base['size']==size and base['passed']and not base['changes'] and base['cpu_actions']==base['gpu_actions'])
        if j==0:
            verify=read(12252)
            check(verify['cpu_actions']==base['cpu_actions'] and verify['gpu_actions']==base['gpu_actions'])
        for name,examples in panels(read,j):
            key=size+'/'+name
            mode={};modes[key]=mode
            if len(examples)==2:
                previous,nextside=map(select_ungated,examples)
                changed=previous!=nextside
                abs_error=float(np.max(abs(examples[0][:,:8]-examples[1][:,:8])))
                report=stress[size][name]
                check(int(changed.sum())==report['flips']and abs_error==report['max_error'] and abs_error<=1e-4)
                mode.update(raw_flips=int(changed.sum()),maximum_error=abs_error)
            mode['deferred_pairs']=[]
            for side,values in enumerate(examples):
                z=inputs(values);old,new=apply(z)
                ref=source[size][name][side]
                check(digest(old.tobytes())==ref['output_sha256'])
                if len(examples)==2:
                    check(np.all(new[changed]<0))
                check(np.all((new==-1)|(new==select_ungated(values))))
                mode['deferred_pairs'].append([int(np.sum(old<0)),int(np.sum(new<0))])
                all_x.append(z);all_y.append(new)
    all_cases=np.vstack(all_x);all_output=np.concatenate(all_y)
    boundary=grids();old,new=apply(boundary)
    return dict(source_rows=len(all_cases),input_sha256=digest(all_cases.tobytes()),decision_sha256=digest(all_output.tobytes()),
         pressure_flips=sum(x.get('raw_flips',0)for x in modes.values()),
         archived_old_to_new_deferrals=[sum(r[i]for m in modes.values()for r in m['deferred_pairs'])for i in (0,1)],
         archived_panels=modes,probe_rows=len(boundary),probe_output_sha256=digest(new.tobytes()),
         boundary_old_to_new_deferrals=[int(sum(old<0)),int(sum(new<0))],
         native_rows=(len(boundary)+len(all_cases))if execute is not None else 0,executed_actions=0)
def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='3a0efbcd1cbf5bec626b499e18c0ee85955c112c43591a84cd6ebca35a5318c9')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('certify_box',1<<20),))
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
EXPECTED={"core":"abf640b8af9894646d0afb12e7631e1dd8805063fadfdb79401160ac284b3b9d","object":"775d1c942a95dd28e23f660425871fe8c0afec91c39651b723e2917f43ddfc54","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"7a91ed09470fea3a789331ab16235a028184e548aba6789701bed244ff283462","bytes":17816,"rebuilt_twice":True}
def native(so):
    check(digest(so.read_bytes())==EXPECTED['elf'])
    lib=ctypes.CDLL(str(so.resolve()))
    f=lib.certify_box
    f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    f.restype=ctypes.c_uint64
    def execute(rows):
        check(rows.ndim==2 and rows.shape[1]==12 and rows.dtype==np.dtype('<i8') and len(rows)>0)
        check(np.min(rows[:,:8])>=-8*Q and np.max(rows[:,:8])<=8*Q and np.isin(rows[:,8:],[0,1]).all())
        answers=[]
        for j in range(0,len(rows),4096):
            x=np.ascontiguousarray(rows[j:j+4096])
            y=np.full(len(x),-4,dtype='<i8')
            check(x.nbytes<=1<<20 and f(x.ctypes.data,x.nbytes,y.ctypes.data,y.nbytes)==0)
            check(np.min(y)>=-1 and np.max(y)<=4)
            answers.append(y)
        return np.concatenate(answers)
    return execute
def verify(ids,cache,deps,src):
    with tempfile.TemporaryDirectory(prefix='box_cert_',dir=src.parent)as tmp:
        info,elf=build(deps,src,Path(tmp))
        check(info==EXPECTED)
        res=run(ids,cache,native(elf));res['build']=info
        return res

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--compiler',type=Path)
    p.add_argument('--source',type=Path,default=Path(__file__).with_name('box_certificate.hepta'))
    args=p.parse_args();ids=json.loads(args.index.read_text())
    res=verify(ids,args.cache,args.compiler,args.source)if args.compiler else run(ids,args.cache)
    print(json.dumps(res,indent=1,sort_keys=True))

"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b
REFS=[["P8218","28285525d6ac377ab4135a3dc983774d6543fd3d",1048576,"03630d58f41e75ea2c87c1d15242d3a05914b5f93424f981ec2f7235fea26c3e"],["P8219","4f3fd5da15c9d9d145594f2de2d05c9d14b08739",1048576,"eca69092416f4d8f2c9678cca00ec8c41c3fcc8de5035ef3b8941233e9962aaa"],["P8220","926049c9c53dd733a504e7b69bd64100f11da217",1048576,"8d1747ed68cdbeb72240e6127c96e2df1e9c23c8c0c1ca1b8992be33fe553928"],["P8221","30defc14b4192de525f55c77b6d4436a24f6be9e",1048576,"1c22ebaa738b2f3f88d98c37d5a30580d153fe292db040e89294e82dc38345a5"],["P8222","556d61e857ff8f9c176e7b2a6a5a17d29ae1fa77",1048576,"0efeffcfc1e20c8d9016b3ca37a0a058fddfb1eea2562d6a325521f52018f5b6"],["P8223","3a219f88d6784a9604bb4edda4eb8673fb6e44eb",1048576,"517f58db90ec66b8c1d9198bc7984c5b5bca7e557f04e3bd5fea3976880ef7df"],["P8224","a60793e6aef543b55e581ae41be297f9c32e97f1",1048576,"535b41a7516d89f69bafc3a87354efd3caf36b5c0ee4b8473e5f54e8c31c0f47"],["P8225","495bc3535c909481faeb3282ab4defeecad36f43",1048576,"ed232d793bd65686242850779ac2353429dd6305b7b176bb53586b0e58fdd237"],["P8226","acd436dc9b0617ea954a7c85af73ab32cab580db",1048576,"6fcfb8a142c9e44a1ce23377af01faeee0f64c35e1dbcffd37f96d4286e1e436"],["P8227","cb0e07be5a2d0f0bbc5f429b525117c4acd983e7",1048576,"a498494e65d69513639a3123bcf91735d96ec848a38602ec3d8277c36f017b14"],["P8228","5f192ffcdedb1bcf6dadcc2f9309072e00cc654c",1048576,"400451908841fca13fff9520d57ebdb5e4513d2905e530bae6b890a4faa45622"],["P8229","efe9923a6dccb8ec04ecbae50294e537e9528d46",1048576,"afd76c1346dc6f8b971f10a76978f91b57819f694a80eb83885c71ce0ad42e54"],["P8230","41ef9de90bd27a2efe400d3b2a176b8d2413235d",1048576,"c2df3e7cd79a9abe90e75114b7b6fef3435a748911b43c56d8c5e2fb1d8d1f75"],["P8231","36dc10c6924843e742de94254c1066e0e38ab1b1",1048576,"e032ab6f5266ccd25be5f25e66e1a0bbbb1531e38432ae5f6e1d2b311925d2b1"],["P8232","c3414dcf9033a874153701e0a991d4541428205f",1048576,"c7114e3721605484a853863b8d14a84418d6ae84589e36ab32d0078ba7cf3609"],["P8233","532bd49b695b092fc2233706454acc3fa20bc476",1048576,"ca7f3244b6cb83f097402ea7a99904e20477fce1b29790aa91c767c7548b1e79"],["P8234","2e3da4fc61dfbe23332b2a61d7e0919a1307fbd5",1048576,"fb12b448b68d9d819b29a7a9ae0ce737b803d4f572216a36498f19404803f9eb"],["P8235","6b79d72572dd46e923cc73c0847785f7bde0e3ba",1026048,"9b9ea6a0f4ba5cbb1b127692b09cf1e0b89e0eb3a933560fefe0ba8e4a887b33"],["x22a3","c0b9441f7bbda03b82524e299b76dc0ded64dc1d",4650,"b2237b4f50643088e6d822dc4cfe30f4ad5eabadf8447160ca122ba6526a829b"],["x22c3","dff86022ba37824cc73ceffb6a1647aa195a368e",12474,"c7f9e3443c9403cc0603c9bae32434323d59fcc89c4166fd7f62c547192580e1"],["x22c6","e187c513d2e1d0fee717ccf9040bf7968b948109",328738,"45fdc943c0484c36313199c6ab67c2f5e2c10ce02ef63eae52605ec1daa9620e"]]
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
def vector(t,shape,dtype):
    f=io.BytesIO(t)
    check(np.lib.format.read_magic(f)==(1,0))
    n,fortran,d=np.lib.format.read_array_header_1_0(f,max_header_size=512)
    check(n==shape and d.str==dtype and len(t)-f.tell()==math.prod(shape)*d.itemsize)
    a=np.frombuffer(f.read(),dtype=d).reshape(shape,order='F' if fortran else 'C')
    check(np.isfinite(a).all())
    return a.astype(np.float64,copy=False)


def archive(root):
    refs={v[0]:content(root,v)for v in REFS}
    raw=b''.join(refs[k]for k in sorted(refs)if k.startswith('P'))
    check(sha(raw)=='4e017937b50851922d9a752f2e3400f66d97fc803963eb0dbe30680c7ceb0191')
    data=dict(members(raw))
    check(data['index.json']==refs['x22a3'])
    check({k:[len(v),sha(v)]for k,v in data.items()if k!='index.json'}==json.loads(refs['x22a3']))
    sealed=json.loads(refs['x22c6'])
    check(sha(refs['x22c3'])==sealed['source_sha256'])
    check(b'F.normalize(x@w,dim=1)'in refs['x22c3'] and b'F.normalize(text@w,dim=1)'in refs['x22c3'])
    heads={}
    for name,row in sealed['evidence'].items():
        d=data[name+'.npz']
        check(sha(d)==row['states_sha256'])
        tables=dict(members(d))
        heads[name]=np.stack([vector(tables[f's{i}.npy'],(96,256),'<f4')for i in range(6)])
    return heads,sealed['gains'],data

import tempfile,ctypes,sys
from fractions import Fraction as F
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('gram96',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='7f6f553723ac3a97926dc3ae995d78580454c14371cd74410c9773e9986b659d'
FROZEN={"core":"f871a96a9013bc7ddc7f6c7f973fa4a9b5e3d5fe00f7b63319693a24b3c790f0","object":"88fca6ab32ec4d110118584e53ec6bce552dc7403a43fc644accab1a36bc7003","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"6fba9a59ff5deda40d942a7ea1e26596271e2d1cdd0ff2f8132ca7d6a91fcb2c","bytes":17808,"rebuilt_twice":True}
U=1<<28
Q=1<<56
OFFSET=48*Q
I=np.eye(96)
def native(dll):
    fn=ctypes.CDLL(str(dll.resolve())).gram96
    fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    fn.restype=ctypes.c_uint64
    n,m=270336,196608
    def request(payload,length=n,size=m,valid=True):
        raw=payload+bytes(8)
        source=ctypes.create_string_buffer(raw,len(raw))
        init=b'\x7e'*(m+8)
        out=ctypes.create_string_buffer(init,m+8)
        rc=fn(source,length,out,size)
        check(source.raw==raw and out.raw[-8:]==init[-8:])
        if not valid:
            check(rc==1 and out.raw==init)
            return
        check(rc==0)
        return out.raw[:m]
    for a,b in ((n-8,m),(n+8,m),(n,m-8),(n,m+8)):request(bytes(n),a,b,False)
    for ix,x in ((0,4*U+1),(73720,4*U+1),(73728,U//2+1),(n-8,2**64-1)):
        v=bytearray(n)
        struct.pack_into('<Q',v,ix,x)
        request(bytes(v),valid=False)
    def mix(c,w):
        p=np.rint(c*U).astype(np.int64)
        b=np.rint(w*U).astype(np.int64)
        check(p.shape==(96,96)and b.shape==(96,256))
        check(np.max(np.abs(p))<=2*U and np.max(np.abs(b))<=U//4)
        payload=(p+2*U).astype('<u8').tobytes()+(b+U//4).astype('<u8').tobytes()
        encoded=request(payload)
        result=np.frombuffer(encoded,'<i8').reshape(96,256)-OFFSET
        check(np.array_equal(result,p@b))
        return result,dict(input_sha256=sha(payload),output_sha256=sha(encoded),q56_sha256=sha(result.astype('<i8').tobytes()))
    for x in (-2.,2.):
        for y in (-.25,.25):
            out,_=mix(np.full((96,96),x),np.full((96,256),y))
            check(np.all(out==int(96*Q*x*y)))
    return mix

def gram(z):
    # Three base-2^20 chunks. Each dot product sums <=256 products;
    # normal operands are bounded by 8*2^56, so signed int64 suffices per pair.
    check(z.dtype==np.int64 and z.shape[1]<=256 and np.max(np.abs(z))<=8*Q)
    scale=1<<20
    chunks=[z%scale,(z//scale)%scale,z//(scale*scale)]
    check(all(np.max(np.abs(x))<=scale for x in chunks))
    r=np.zeros((96,96),dtype=object)
    for i,a in enumerate(chunks):
        for j,b in enumerate(chunks[:i+1]):
            prod=a@b.T
            if i!=j:prod=prod+prod.T
            r+=prod.astype(object)*(scale**(i+j))
    return r

def prove_positive(d):
    # A rounded factor only suggests a witness. The remaining integer matrix
    # is verified to have positive diagonal and strict diagonal dominance.
    w=d.astype(np.float64)/float(Q**2)
    factor=np.linalg.cholesky(w-I/65536)
    l=np.rint(factor*Q).astype(np.int64)
    err=d-gram(l)
    check((err==err.T).all())
    lower=min(2*err.diagonal()-abs(err).sum(axis=1))
    check(lower>0)
    return dict(factor_sha256=sha(l.astype('<i8').tobytes()),min_integer_margin=str(lower))

def bounds():
    # Conservative rational enclosure. 1-sqrt(255/256)<196/100000,
    # sqrt(1-delta)>0.998 and sqrt(0.998)>0.998.
    d=F(1,256)
    c=F(196,100000)
    r=F(998,1000)
    check((1-c)**2<1-d and (1+c)**2>1+d and r**4<1-d)
    delta=24*c/r
    check(2*delta<F(1,10))
    return dict(gram_radius=str(d),per_logit_lt=str(delta),all_label_nll_abs_lt=str(2*delta),
                universal_logit_limit=float(delta),universal_nll_limit=float(2*delta))

def ratios(parent,heads,gains,seed):
    L=np.linalg.cholesky(parent@parent.T)
    inv=np.linalg.inv(L)
    summary={}
    for name,s in gains.items():
        h=heads[name+'-'+seed]
        traces=[]
        for gain in (1.,s):
            ratios=[]
            for w in h:
                f=inv@(parent+gain*(w-parent))
                v=np.linalg.svd(f,compute_uv=False)
                k=float(v[0]/v[-1])
                ratios.append(dict(condition=round(k,6),sharp_single_logit=round(24*(k-1)/(k+1),10)))
            traces.append(dict(gain=gain,by_stage=ratios))
        summary[name]=traces
    return L,inv,summary
def derive(root,deps,destination):
    heads,gains,archives=archive(root)
    report={}
    outputs={}
    with tempfile.TemporaryDirectory()as t:
        pin,dll=build(deps,Path(__file__).with_name('gram96.hepta'),Path(t))
        check(pin==FROZEN)
        multiply=native(dll)
        for seed in ('137','311','557'):
            parent=heads['parent-'+seed][0]
            check(np.all(heads['parent-'+seed]==parent))
            fixed=np.rint(parent*Q).astype(np.int64)
            check(np.array_equal(fixed/float(Q),parent))
            g=gram(fixed)
            L,inv,summary=ratios(parent,heads,gains,seed)
            primitive=prove_positive(g)
            arc=dict(members(archives['logits-parent-'+seed+'.npz']))
            logits=vector(arc['scores.npy'],(1311,72),'<f4')
            ordered=np.sort(logits,axis=1)
            margins=ordered[:,-1]-ordered[:,-2]
            at_risk=int((margins<=bounds()['universal_nll_limit']).sum())
            writes=[]
            for i,raw in enumerate(heads['beta-'+seed]):
                p=inv@raw
                metric=p@p.T
                metric*=96/np.trace(metric)
                eig,v=np.linalg.eigh(metric)
                check(min(eig)>0)
                radius=1/260
                base=eig-1
                scale=min(1.,radius/float(np.max(np.abs(base))))
                options={'clip':np.clip(eig,1-radius,1+radius),'scalar':1+scale*base}
                rec={}
                for key,value in options.items():
                    op=L@(v*np.sqrt(value))@v.T@inv
                    updated,meta=multiply(op,parent)
                    h=gram(updated)
                    floor=prove_positive(256*h-255*g)
                    ceiling=prove_positive(257*g-256*h)
                    matrix=updated.astype(np.float64)/Q
                    actual=(inv@matrix)@(inv@matrix).T
                    initial=float(np.linalg.norm(metric-I)**2)
                    residual=float(np.linalg.norm(metric-actual)**2)
                    factor=np.linalg.eigvalsh(actual)
                    meta.update(lower=floor,upper=ceiling,
                          relative_squared_error_drop=(initial-residual)/initial,
                          relative_metric_displacement=float(np.linalg.norm(actual-I)),
                          changed=int(np.count_nonzero(fixed!=updated)),
                          gram_min=float(factor[0]),gram_max=float(factor[-1]),
                          scalar_gain=scale if key=='scalar' else None)
                    rec[key]=meta
                    if key=='clip' and i==5:
                        outputs[seed]=updated.astype('<i8').tobytes()
                check(rec['clip']['relative_squared_error_drop']>rec['scalar']['relative_squared_error_drop'])
                writes.append(rec)
            report[seed]=dict(parent_exact_spd=primitive,reported_parent_margins_le_bound=at_risk,
                              old_geometry=summary,checked_writes=writes)
    if destination is not None:
        destination.mkdir(exist_ok=False)
        for seed,v in outputs.items():
            (destination/(seed+'.q56')).write_bytes(v)
    return dict(source=SRC,native=pin,refs=REFS,added_objects=0,bounds=bounds(),results=report,
                materialized_heads=36,weights_written=36*96*256,strict_integer_psd_checks=75,negative_controls=8,limit_controls=4)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('cache',type=Path)
    cli.add_argument('deps',type=Path)
    cli.add_argument('--emit',type=Path)
    x=cli.parse_args()
    print(json.dumps(derive(x.cache,x.deps,x.emit),sort_keys=True,separators=(',',':'),allow_nan=False))

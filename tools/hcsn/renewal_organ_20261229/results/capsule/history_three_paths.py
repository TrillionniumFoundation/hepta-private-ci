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

REFS=[["P2713","8e90232da0d8b635e4a40012c981565e8f18ee8a",9807,"123bb675e1629322609e6c31062e645a8544dfd21d42ae9befe7828c8550a56f"],["P2715","e5c9edc1aa4883527ce5cd42f8ad0124ee24c26b",11459,"6b4a8e487e36f40672d0c87f3c0e486b1e6a74f9013e8f0543e7e4711e1b9499"],["P2213","b85a4596a2ac7aff22d4ad3c806d7b9c7e825d1a",14641,"439402610cf9969236438f1f8b0329ffd354608e310109e3011b4303e670e17f"],["P2217","bf8697b63c93d7be250d9c11ae17d196a638db16",14641,"dc927fc389446d483ed493339e44977f88aea37942698157c36a4d35a0f67194"],["P1900","ca6ca79fb67192af4c994f15de107e211e0ffd10",14641,"15296a1f4f193100f3a714a2942872090f9d3153855ec594048e9c8c02be9e39"],["P2206","feab339dcefd9aa27dd6bac4a6224a266e5e5d85",14641,"8cbcd81e8daac2b9cb28492aeea47e8ff63899943978be180433c09f4feb5b1e"],["P2207","277c89d64b52d19ba39a1946a1ac0eade23a0392",24798,"853683b8b84491d0ad99b16340b37fb1c2102c0c60745cac9a6de4c712167632"],["P1901","31ed79151c6c61bb8172dad040d4d3402dc7e12b",24798,"937e80e372f1466d9416ed90ed63b580c4daf025f72e21de40ce8c7b247c590a"],["P2218","46455cd2134f0fe4e640b81ff4819953ed0fe5f5",24798,"8ae173771eaebdba42860a6ffd27e7d8f04b48aabedbbff1630335c165f352ad"],["P2214","5dd4ea46aa0bebc9bd20be59a87109fcbbdb6c60",24798,"54643d90c26436286485eb0dd97d5965530bb077fd67d4bc94b8683967aa4da2"],["P1899","8e3c0b2b326211055ef515e59597f9ea71d41abf",459768,"6366cd79877232623cf510629efeb7e5b321dc72a85c0b73b47f92c99c586178"],["P2266","451f2efe22e0be147acbf533896a6472a38f75d7",16051,"1e3593b55057ff7619175334ae0b1623303c4e85f2e481fc6333ac8ca0c64db8"],["P2209","597ebc3bb447a7c91645bb5bc0d699699a914276",41220,"04062197ad525effc88eba3094f775d7a1c9bab91a448644494462f3742017f8"],["P2263","5e1113f13de0b20299f6cbdb2310f84796fe56dc",14837,"93ac785cc89e5e3aa30e3e479c8edb725c00f6ffab3ae156a878f101285bc2e4"],["P2212","62613533b53a025dad382e2e95d4b51378efe1a0",567172,"bbba4cea6edfdbc25710bfdcad7f9201e8e299493644c22565c0f2ed69c18901"],["P2265","7043eec71e0d4c815b328f8edbb1549814fbe4fc",4093,"571a9ed43233d8a9f4d361399331ba216f24043a5417a6fb09ae6bdac41fc488"],["P2210","9169fdf3ebbc6cf7a1e91056fc521f8791d1822c",215940,"23bf42980cbb14767421bdee8c7b410d26e0cbe5b18b221d8e0135ecccd54fdf"],["P2262","926ce7ca54b970e754973b52a801576209deb842",16051,"8e5370aec01b3bee1de9831b09b65ff55ad7d6e0a5cd61fe073cd89774ffd55d"],["P2211","9f2c17d01c607832e25875b87d42a497c1509dd8",728708,"5af4f111aed6b8af14ced6aefdec59e24d5f3663802341aa31277d3fd28150c5"],["P2264","f55be8c4a1325a50d0d80dffae6a5f4c14cd675e",19254,"47dcb3b25c8f2446e85dd17db9fe3f8ca4f20b62b4a8805eee68a19a35e7fe9b"],["P1695","0150102962c5660fe4290f6163cfdd7ad221a847",543463,"01e0b3fd4bbc4df05cddae7723d3433bc5c58d3e5263905c12d64b5b888db2f7"],["P2667","0212a000ea9da74963dda5860ff0c6332ac9a1a7",1200454,"1b24905d3cbb85421ceb8b7e90adf839622489f0906132a8dfeaacf768aef6e3"],["B1358","07a7bba430ac08ea565088a5ee1a75f14a9ec0b4",112212,"d5bcfcc05634be8d1e36dad08788b7d11dce055b64bc274e43772ba7946edefb"],["B2108","0bc8adc0462967ac8990b9b4885442814f4d4882",7292,"3436e4e2e929b0271eba587f6a157b2584bba2a99788e9e7e9c4344f781bab3e"],["P2253","10afce2c3bd65e51ef43198ca1ce125a9b7d76b9",46117,"cc23aac8ea6ecf8cb97ee990593c909e6431a2a3c1a16cf0421e84db0afab1c9"],["P1691","112a16f86545f42fb21b1100cbf691f5464c2b18",817273,"3850c5d956e30fdd2a7215378aa8c6054dbee5f622cb8991f2120d3cb7e062f3"],["B7096","287a1ba4eb7ac02c73b49c7bbde0e1d32ae41d0c",23337,"f3da0310d02d0115650f94ebc389c1dea7b8f9b0392559df69b5cb20b4f660ef"],["B10126","39d9da9edf449d21e752c32fe14a60924d1c20df",546,"7175c16e02925542d667f2c11bc3bef24e6fa4f7c1f170b1282adcc2f18e92f6"],["B10312","3af72d4687fffc9963590519f6cbe7a492f39b90",5035,"8a51d5bb9cd336b19915195d874573a9acd96e4882776ae4e65a3f664e4e2f60"],["R10607","4971d3a77a80d9c8846caf6ad4c039ea426d265d",659,"5b160e2551ee4a8068b55d3c6d557a33e65ee505ed2be4e288770dc61c6ce154"],["R17874","551a147ae5c6936a29aad517e1f21d27281b3ed5",445,"fc256a3704dce4213f49281832c14404fbf5716573686d3c2556d90e5b10bd2c"],["B15434","58bd071c936c343e1fa21c9fab0b73c0267f0146",1944,"e2d2415bba95ff7375022ef61972a3e5908259e16b0808bf1da7096b3c27bb89"],["B16403","5e00eef70878ccea660e0591aa0c057c424fc56a",18297,"0a4886e6797c8d6d3fe63e43eb738158a20c1f354caa848ca583e10a78ec27e0"],["R12914","6989e1d2ca66b129d8f1bb86774e740282cd8a7b",21075,"452af00195e8707924fa7aff29bcb17bb25ebcefe13700a5e69f45a575332d52"],["B26442","9746e85d33bd97770e1d9a9659d6aa635567dbec",2098721,"d27c854d375acecbcca70604f610d88c28e87f3c4586a66d82089548106dc762"],["B26642","986c42fa0b8584034187a61810d9712b90acca58",281,"bb48130d7646a2858b84ae01e4aeb43e28dcda9d8e8f31957e2dca7557cd598c"],["B36465","d08e4f19c9b514277e67080256936a5e595602bf",54949,"5237382898fd6540b5a464c94cb5d4d985a6a586e12c678922cf0d5f8d3872e6"],["P1693","fde0902ec2532c0dfb43317f85804ef9e3ec47d9",592878,"e6ce3616602bdbc544a687b524dea426f58e72e13c674aee8f6dadbe8a199653"],["x26e0","72aebef95b2bf245d27efac5e3753c3ce3169fbf",2479,"7974b452851c1f6244f89bd08d4021244e82ff261fae977d6dce635e54ee60bf"],["x26e1","6f0ecb2badc9fa2e2a959d68eeaedc0fe5ad1706",6871,"00e20b631e62cbb53479df74aa84c20afee02910df8c6153d2c4f9dd7b25141d"],["x26e2","e263d879ba1cba8cd313533ceafa9d95c6832878",1777,"e2a37f7086f342a88b1374c85831ed449acb5ad7e389a291c4db2a0473f2aef2"],["x26e3","f3343b533c371dea25fe5b15c4d54a3ddcf29efa",1856,"439df6b9a6ee6d39645e92bef6f30c4650441630851eaab285ddc38bd9d2e08c"],["x26e4","8f903cd330985ef21df67521f2f72fde0bf8e1d9",1714,"258cf265f97635147477ca7b45109d55e49ba863c41f5e4869b7738ceadd200d"],["x26e5","6e12da1eb66fa0c962009447b297fb96782bfa26",2357,"bc86e16ed939f16e9af8450452073f3e397cc7df0b05b2c2dde746f689521ed3"],["x26e6","188bb065ad088c41169a2ed69827a3a7b7577e25",11164,"f87e8f8531483313013d64a413b207c26ab14c09f82500088b506b5a682bc794"],["x26e7","2977279c1142563b46a8d13a5c8cce15d7263b32",25384,"5b42b5a5dccf244deaa2135264367badc549604287b234aff02797a39266dbc0"],["x26e10","1ec1b82f44ec743310c4e438a627f84ebc32be3d",12545,"0a3af594b1a07163d87a421a53725da3a0ddd6b8fdbd6de806b02f076ded69fd"]]
COUNT=38
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42146)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))



from statistics import mean
from pathlib import PurePosixPath
from fractions import Fraction as F
from collections import defaultdict
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np

import ctypes,sys,tempfile
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('three_paths',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='05465c1ab36622856cd82e96ab52e5260ea64907dec4b8d1418c26cc5c25e57b'
FROZEN={"core":"c61ff863dac9122f3366e3b24694309500b302dadb0edbd159806aa736430ffc","object":"b7aa55071ceca8dfceb78368aded2d1c4a36756cda6bdb7c9caf7bf171829f12","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"bcad8c37c1a4b5d2d87ac2c53088a8fafd3bd8e9d2028f004b70958303ea424e","bytes":26008,"rebuilt_twice":True}
def containers(d):
    storages={}
    reports={}
    for a,_,_,_ in REFS[:20]:
        x=d[a]
        if not x.startswith(b'PK\x03\x04'):
            check(a=='P2715'and x[:2]==b'QK')
            reports[a]=dict(accepted=False,reason='bad_local_signature')
            continue
        with zipfile.ZipFile(io.BytesIO(x))as z:
            entries=z.infolist()
            check(len(entries)<=512 and sum(y.file_size for y in entries)<=CAP)
            payload={}
            skip=0
            for f in entries:
                m=re.search(r'/data/([0-9]+)$',f.filename)
                if not m:
                    skip+=1
                    continue
                check(not f.flag_bits&1 and f.compress_type in (0,8))
                k=int(m[1])
                check(k not in payload)
                b=z.read(f)
                check(len(b)==f.file_size and zlib.crc32(b)==f.CRC)
                payload[k]=(len(b),sha(b))
            check(set(payload)==set(range(len(payload))))
            t=tuple(payload[i]for i in range(len(payload)))
            storages[a]=t
            reports[a]=dict(accepted=True,blocks=len(t),storage_bytes=sum(i for i,_ in t),other_members_skipped=skip,
                            raw_storage_digest=sha(canonical(t)))
    check(storages['P2262']==storages['P2266'])
    comparison={}
    for label,group in [('cold_inputs',['P1900','P2206','P2213','P2217']),
                       ('cold_outputs',['P1901','P2207','P2214','P2218'])]:
        arrays=[storages[k]for k in group]
        check(len({tuple(t[0]for t in z)for z in arrays})==1)
        constant=sum(len(set(row))==1 for row in zip(*arrays,strict=True))
        comparison[label]=dict(files=len(arrays),blocks_per_file=len(arrays[0]),
            distinct_storage_series=len(set(arrays)),same_positions=constant)
    return dict(archive_summary=reports,alignments=comparison,
            accepted=len(storages),distinct_storage_sets=len(set(storages.values())),
            raw_blocks=sum(len(t)for t in storages.values()))

def supporting(d,ids):
    f={}
    rows=list(csv.DictReader(io.StringIO(d['B26442'].decode()),delimiter='\t'))
    for v in rows:
        h=v['git_blob_sha1']
        n=int(v['bytes'])
        s=v['sha256']
        check(n>=0 and re.fullmatch('[a-f0-9]{40}',h)and re.fullmatch('[a-f0-9]{64}',s))
        check(f.setdefault(h,(n,s))==(n,s))
    branches=list(csv.DictReader(io.StringIO(d['B36465'].decode())))
    check(all(re.fullmatch('[a-f0-9]{40}',v['head_sha'])for v in branches))
    witness=list(csv.reader(io.StringIO(d['B1358'].decode())))
    for row in witness:check(len(row)==16 and all(math.isfinite(float(x))for x in row))
    z=base64.b64decode(d['B16403'].strip(),validate=True)
    check(z[:4]==b'\x7fELF')
    tags=['B2108','B7096','B10312','B15434','B26642','B10126']
    lines={k:len(d[k].decode().splitlines())for k in tags}
    check('fn 'in d['B7096'].decode())
    inputs=parse(d['R17874'])
    check(len(inputs)==5 and all(re.fullmatch('[a-f0-9]{64}',s)for s in inputs.values()))
    timing=parse(d['R10607'])
    measurement=parse(d['R12914'])
    return dict(paths=len(rows),distinct_oids=len(f),old_ledger_oid_overlap=len(set(f)&set(ids)),
        branch_rows=len(branches),unique_branch_heads=len({v['head_sha']for v in branches}),
        numeric_rows=len(witness),text_line_counts=lines,library_bytes_without_execution=len(z),library_sha256=sha(z),
        clock_ends=len(timing['ends']),associated_measurements=len(measurement['sources']))

def vector(b,shape,dtype):
    f=io.BytesIO(b)
    check(np.lib.format.read_magic(f)==(1,0))
    n,fortran,d=np.lib.format.read_array_header_1_0(f,max_header_size=512)
    check(n==shape and d.str==dtype and len(b)-f.tell()==math.prod(shape)*d.itemsize)
    v=np.frombuffer(f.read(),dtype=d).reshape(shape,order='F'if fortran else'C')
    check(np.isfinite(v).all())
    return v
Q=1<<29

def machine(dll):
    fn=ctypes.CDLL(str(dll.resolve())).three_paths
    fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    fn.restype=ctypes.c_uint64
    calls=Counter()
    def issue(v,n=48,m=24,ok=True):
        raw=struct.pack('<6Q',*v)+bytes(8)
        inp=ctypes.create_string_buffer(raw,len(raw))
        init=b'\x7a'*32
        dst=ctypes.create_string_buffer(init,len(init))
        rc=fn(inp,n,dst,m)
        check(inp.raw==raw and dst.raw[-8:]==init[-8:])
        if ok:
            check(rc==0)
            calls['valid']+=1
            return struct.unpack('<3Q',dst.raw[:24])
        check(rc==1 and dst.raw==init)
        calls['invalid']+=1
    for n,m in ((40,24),(56,24),(48,16),(48,32)):
        issue([0,1,0,Q,0,0],n,m,False)
    for i,y in enumerate((3,2**26,16*Q+1,4*Q+1,16*Q+1,256)):
        x=[0,1,0,Q,0,0]
        x[i]=y
        issue(x,ok=False)
    for args in ([0,512,0,Q,0,0],[0,3,0,Q,0,0],[1,131073,0,Q,0,0],[2,1,0,Q,0,0]):
        issue(args,ok=False)
    return issue,calls

def sequence(d,tag,task,split,issue):
    n=512
    width=32 if split=='test' else 64
    results=np.full((n,width),-100,dtype='<i8')
    scores=Counter()
    minimum=10**6
    maximum=0.
    with zipfile.ZipFile(io.BytesIO(d[tag]))as archive:
        items=archive.infolist()
        check(len(items)==12 and sum(v.file_size for v in items)<=CAP)
        check(len({v.filename for v in items})==12)
        x=vector(archive.read(split+'_x.npy'),(n,width,64),'<f4')
        dt=vector(archive.read(split+'_dt.npy'),(n,width),'<f4')
        check(np.min(dt)>=.19 and np.max(dt)<=4)
        extraction=x.copy()
        if task==2:extraction[:,:,0]=0
        check(not np.any(extraction[:,:,26:]) and np.all((extraction==0)|(extraction==1)))
        bit=(extraction[:,:,:26].astype(np.uint64)@(1<<np.arange(26,dtype=np.uint64))).tolist()
        check(np.max(np.abs(x[:,:,0]))<=8)
        for j in range(n):
            memory=8*Q if task==2 else 0
            count=0
            fixed=integral=scaled=running=elapsed=0.
            symbols=[]
            bank={}
            last=None
            qnum=0
            for k in range(width):
                mask=bit[j][k]
                amplitude=float(x[j,k,0])if task==2 else 0.
                dur=float(dt[j,k])
                state,nc,guess=issue((task,mask,round(amplitude*Q)+8*Q,round(dur*Q),memory,count))
                if task==0:
                    ask=bool(x[j,k,9])
                    if x[j,k,8]:
                        last=int(x[j,k,:8].argmax())
                        symbols.append(last)
                    expected=symbols[qnum]if ask else 8
                elif task==1:
                    ask=bool(x[j,k,17])
                    key=int(x[j,k,:8].argmax())
                    if x[j,k,16]:
                        last=int(x[j,k,8:16].argmax())
                        check(key not in bank)
                        bank[key]=last
                    expected=bank[key]if ask else 8
                else:
                    ask=bool(x[j,k,2])
                    if not ask:
                        decay=math.exp(-.2*dur)
                        integral=decay*integral+(1-decay)*amplitude
                        fixed=math.exp(-.2)*fixed+(1-math.exp(-.2))*amplitude
                        nominal=3 if split=='ood'else 1
                        z=math.exp(-.2*nominal)
                        scaled=z*scaled+(1-z)*amplitude
                        elapsed+=dur
                        smooth=math.exp(-.2*elapsed/(k+1))
                        running=smooth*running+(1-smooth)*amplitude
                        last=int(amplitude>0)
                    else:minimum=min(minimum,abs(integral))
                    maximum=max(maximum,abs((state-8*Q)/Q-integral))
                    expected=int(integral>0)if ask else 8
                check(guess==expected)
                memory,count=state,nc
                if ask:
                    qnum+=1
                    results[j,k]=guess
                    scores['queries']+=1
                    scores['last_only']+=int(last==guess)
                    scores['zero_only']+=int(guess==0)
                    if task==2:
                        scores['ignore_dt']+=int(int(fixed>0)==guess)
                        scores['public_scale_only']+=int(int(scaled>0)==guess)
                        scores['duration_mean_to_date']+=int(int(running>0)==guess)
            check(qnum==(1 if task==2 else 4))
        # Compare the whole prediction block only after all outputs are fixed.
        # The target payload is never decoded as numeric values.
        opaque=archive.read(split+'_y.npy')
        header=io.BytesIO(opaque)
        check(np.lib.format.read_magic(header)==(1,0))
        shape,order,dtype=np.lib.format.read_array_header_1_0(header,max_header_size=512)
        check(shape==(n,width)and not order and dtype.str=='<i8')
        hypothesis=results.tobytes()
        match=sha(header.read())==sha(hypothesis)
    out=dict(rows=n,frames=n*width,query_count=scores['queries'],complete_block_matches=match,
             prediction_sha256=sha(hypothesis),reference_agreements=dict(scores))
    if task==2:out.update(smallest_reference_margin=minimum,max_state_absolute_error=maximum)
    return out
def clips(d):
    m=parse(d['x26e10'])
    x=d['P2667']
    check(m['per_clip_sha256']==sha(x)and m['clips']==1311)
    check(b'F.cross_entropy(scores.double()'in d['x26e1']and b'actor_ci95'in d['x26e2'])
    check('retrieval'in d['x26e0'].decode())
    out={}
    count=0
    keys=(137,311,557)
    with zipfile.ZipFile(io.BytesIO(x))as bank:
        check(len(bank.infolist())==317 and sum(v.file_size for v in bank.infolist())<=CAP)
        for arm,table in m['methods'].items():
            out[arm]={}
            def arrays(mode,stem,shape=(1311,),dtype='<f8'):
                return np.stack([vector(bank.read(f'{arm}-{seed}__{mode}__{stem}.npy'),shape,dtype)for seed in keys])
            old=arrays('intact','losses')
            top=arrays('intact','top1',dtype='<i8')
            for mode,upstream in table.items():
                loss=arrays(mode,'losses')
                pred=arrays(mode,'top1',dtype='<i8')
                shift=arrays(mode,'absolute_logit_change',())
                check((loss>=0).all() and (pred>=0).all()and (pred<72).all())
                for field,z in [('nll',loss.mean()),('nll_change',(loss-old).mean()),
                                ('changed_top1',(pred!=top).mean()),('mean_absolute_logit_change',shift.mean())]:
                    check(abs(z-upstream[field])<1e-12)
                # Only previously released per-example cross entropy is used.
                # Loss of an equally weighted probability mixture, not mean logits.
                mixed=np.log(3)-np.logaddexp.reduce(-loss,axis=0)
                base=np.log(3)-np.logaddexp.reduce(-old,axis=0)
                check((mixed<=loss.mean(0)+1e-12).all())
                out[arm][mode]=dict(raw_mean=float(loss.mean()),changed_top1=int((pred!=top).sum()),
                      mean_shift=float(shift.mean()),ensemble_nll=float(mixed.mean()),
                      ensemble_delta=float((mixed-base).mean()),member_mean_minus_mix=float(loss.mean()-mixed.mean()),
                      mixture_better_examples=int((mixed<base).sum()),unchanged_examples=int((mixed==base).sum()))
                count+=loss.size
    return dict(arms=out,loss_entries=count,reference_uniform=math.log(72))

def caption(d):
    x=d['P2253']
    u=parse(d['x26e5'])
    check(u['array_sha256']==sha(x)and b'paired_image_95'in d['x26e4'] and b'256'in d['x26e3'])
    out={}
    with zipfile.ZipFile(io.BytesIO(x))as z:
        check(len(z.infolist())==20 and sum(v.file_size for v in z.infolist())<=CAP)
        n=vector(z.read('counts.npy'),(256,),'<i8')
        check(int(n.sum())==u['tokens']==16412 and (n>0).all())
        draws=np.random.default_rng(20261127191).integers(256,size=(5000,256))
        for npaths in (1,2,4):
            losses=[]
            gaps=[]
            for key in sorted(u['weights']):
                prefix=key+'_'+str(npaths)
                raw=vector(z.read(prefix+'_correct.npy'),(256,),'<f8')
                wrong=vector(z.read(prefix+'_shifted.npy'),(256,),'<f8')
                cell=u['per_model'][prefix]
                check(abs(raw.sum()/n.sum()-cell['nll'])<1e-12)
                check(abs((wrong-raw).sum()/n.sum()-cell['conditioning_gain'])<1e-12)
                losses.append(raw)
                gaps.append(wrong-raw)
            avg=np.stack(losses).mean(0)
            g=np.stack(gaps).mean(0)
            if npaths==1:base=avg.copy()
            diff=avg-base
            ci=np.quantile(diff[draws].sum(1)/n[draws].sum(1),[.025,.975])
            row=u['summary'][str(npaths)]
            check(abs(avg.sum()/n.sum()-row['nll'])<1e-12 and abs(g.sum()/n.sum()-row['conditioning_gain'])<1e-12)
            check(abs(diff.sum()/n.sum()-row['minus_n1'])<1e-12 and max(abs(ci-row['paired_image_95']))<1e-12)
            out[npaths]=dict(nll=float(avg.sum()/n.sum()),wrong_minus_correct=float(g.sum()/n.sum()),
                            change=float(diff.sum()/n.sum()),ci95=ci.tolist(),better_images=int((diff<0).sum()))
    return out

def run():
    p=argparse.ArgumentParser()
    for name in ('cache','deps','previous','ledger'):p.add_argument(name,type=Path)
    args=p.parse_args()
    ledger=parse(args.ledger.read_text())
    report=roll(parse(args.previous.read_text()),ledger)
    d={r[0]:content(args.cache,r)for r in REFS}
    check(b"selective_copy"in d['x26e6'] and b'mqar'in d['x26e6'] and b'irregular'in d['x26e6'])
    check(b'MQAR'in d['x26e7'])
    out={}
    with tempfile.TemporaryDirectory()as t:
        pin,dll=build(args.deps,Path(__file__).with_name('three_paths.hepta'),Path(t))
        check(pin==FROZEN)
        fn,counts=machine(dll)
        for task,tag in enumerate(('P1695','P1693','P1691')):
            out[tag]={p:sequence(d,tag,task,p,fn)for p in ('test','ood')}
    report.update(refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),containers=containers(d),
        supporting=supporting(d,ledger),native=pin,source=SRC,synthetic=out,native_calls=dict(counts),
        clips=clips(d),caption=caption(d))
    print(canonical(report).decode())

if __name__=='__main__':run()

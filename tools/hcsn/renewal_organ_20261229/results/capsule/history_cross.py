"""Posthoc sensitivity audit. Never replaces archive bytes or the prior exact-byte gate."""
import argparse,collections,importlib.util,io,random,zipfile
import ctypes, hashlib,json,math,struct,tempfile,sys
from pathlib import Path
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def check(cond,reason='verification'):
    if not cond:raise ValueError(reason)
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('compare_normal39',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='dfdd72b8cff2dec31556432c8022bd359e5ca87b0326e024e27b095ff3b19c14'
FROZEN={"core":"eef3083b9b459155ea38d5a765dec6908336e99dfdc2ee67dd38568b4cb7e152","object":"05dca8c1415904e86d95167a425550ee147a4c7089a11e35535b3214d28fadad","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"9e8bc9eaef7d14d338b8f1ec701e9f2ce62b96417470d264b569379af4776361","bytes":13720,"rebuilt_twice":True}
SOURCE={
  "P4748": "10756f2b90346c6579f98aebe8ae4bbfbbb609c1",
  "P4749": "15c2d6cb54ffd94dbcf68d9760a93d61e6c16cd0",
  "P4751": "2dc05ff4662203c00dc24c8a2d6ebb7cd651110a",
  "P4750": "3110b087d7d210afb5d3e6d372c2d06ea4ee3601",
  "P4724": "c26ca77f2fbfd92d8afae1985e08f7c3223348d6",
  "P4726": "e85d4b87d1f814f2ed4086e13d5d6f43348c4904",
  "P4725": "fe6bb84f501629c393e209524e9109029323639d",
  "P4752": "fe85465299c7ce88783b95a3e1936fdb3b3d92a9"
}
ROOT=Path(__file__).resolve().parent
FILE=ROOT/'history_capsule.py'
check(sha(FILE.read_bytes())=='d3cb0d088d9470de48564c01377245943df274cd7fc485551fcf172745ce0fe7')
spec=importlib.util.spec_from_file_location('local_capsule',FILE)
local=importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)

def encode(x,precision):
    if not math.isfinite(x):return (0,1)
    scale=1<<(precision-1)
    sign=int(math.copysign(1.,x)<0)<<(precision+11)
    if x==0:return sign,0
    mantissa,exp=math.frexp(abs(x))
    m=round(mantissa*(2*scale))
    if m==2*scale:
        m=scale
        exp+=1
    if exp>1024:return (0,1)
    check(-1073<=exp<=1024 and scale<=m<2*scale)
    return sign+(exp+1074)*scale+m-scale,0

def decode(code,precision=39):
    scale=1<<(precision-1)
    sign,val=divmod(code,1<<(precision+11))
    exp,frac=divmod(val,scale)
    unsigned=0. if exp==0 else math.ldexp(scale+frac,exp-1074-precision)
    return -unsigned if sign else unsigned

class Numeric:
    def __init__(self,dll):
        self.total=0
        self.fn=None
        if dll:
            check(sha(dll.read_bytes())==FROZEN['elf'])
            self.so=ctypes.CDLL(str(dll.resolve()))
            self.fn=self.so.compare_normal39
            self.fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            self.fn.restype=ctypes.c_uint64
    def code(self,word):
        raw=struct.pack('<Q',word)
        value=struct.unpack('<d',raw)[0]
        want=encode(value,39)
        self.total+=1
        if self.fn:
            src=ctypes.create_string_buffer(raw)
            out=ctypes.create_string_buffer(16)
            check(self.fn(src,8,out,16)==0 and src.raw[:-1]==raw)
            got=struct.unpack('<2Q',out.raw)
            check(got==want,'HIA mismatch')
            return got
        return want
def archive(buf,allow):
    with zipfile.ZipFile(io.BytesIO(buf)) as z:
        check(len(z.infolist())<=16 and len(z.namelist())==len(set(z.namelist())))
        check(sum(a.file_size for a in z.infolist())<=32<<20)
        values={}
        for k in allow:
            item=z.getinfo(k)
            check(item.file_size<=10<<20 and item.compress_type in (0,8))
            with z.open(item)as fd:
                data=fd.read((10<<20)+1)
                check(len(data)==item.file_size)
            values[k]=data
        return values
def acquire(args):
    meta=args.ledger.read_bytes()
    check(sha(meta)=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    rows=list(map(json.loads,meta.splitlines()))
    idx={'P'+str(i):j for j,(b,c,g,i,s,p,t) in enumerate(rows)if g=='P'}
    bits=int(json.loads(args.previous.read_bytes())['remaining_zero_based_ledger_hex'],16)
    check(bits.bit_count()==3077 and local.sign(r[0] for i,r in enumerate(rows) if bits>>i&1)=='b49d5cc3ab9d6043d0baa19f101b63dfa631e6b49c77b675f81519a2e4a63f00')
    blobs={}
    for k,b in SOURCE.items():
        i=idx[k]
        check(rows[i][0]==b and bits>>i&1)
        bits^=1<<i
        blobs[k]=local.cache(args.cache,b)
    for k in ('P10215','P10219'):
        check(not (bits>>idx[k]&1))
        blobs[k]=local.cache(args.cache,rows[idx[k]][0])
    report=dict(prior=41685,additional=8,stored_bytes=sum(len(blobs[k])for k in SOURCE),covered=44762-bits.bit_count(),
        remaining=bits.bit_count(),remaining_zero_based_ledger_hex=hex(bits)[2:],
        covered_ids_sha256=local.sign(r[0]for i,r in enumerate(rows)if not bits>>i&1),
        remaining_ids_sha256=local.sign(r[0]for i,r in enumerate(rows)if bits>>i&1),
        by_category=dict(collections.Counter(r[1]for i,r in enumerate(rows)if bits>>i&1)),
        by_queue=dict(collections.Counter(r[2]for i,r in enumerate(rows)if bits>>i&1)))
    joined=b''.join(blobs[f'P{i}']for i in range(4749,4753))
    check(sha(joined)=='c4bfa966127cb33464f7f2327869539270775f1c673572770fd2d797219a6ab7')
    key='COORDINATES.f64le'
    expanded=archive(joined,['project/CAPSULE.bin','project/'+key,'restore/'+key])
    check(expanded['project/CAPSULE.bin']==blobs['P10219'])
    stream=local.dense128(local.cap128(blobs['P10219'])[0])[0]
    check(stream==expanded['project/'+key]==expanded['restore/'+key])
    static=json.loads(archive(blobs['P4748'],['RESULT.json'])['RESULT.json'])
    check(not static['qualification'] and not static['all_closed'])
    prior=json.loads(archive(blobs['P4724'],['RESULT.json'])['RESULT.json'])
    localdata=archive(blobs['P4726'],['local-candidate/'+key])['local-candidate/'+key]
    check(localdata==local.dense128(local.cap128(blobs['P10215'])[0])[0])
    hosted=archive(blobs['P4725'],['candidate/CAPSULE.bin','candidate/'+key,'oracle/'+key,'restore/'+key])
    scalar=hosted['candidate/CAPSULE.bin']
    hostdata=hosted['candidate/'+key]
    decoded,stats=local.cap128(scalar)
    check(hashlib.sha256(scalar[:-32]).digest()==scalar[-32:])
    check(hostdata==hosted['oracle/'+key]==hosted['restore/'+key]==local.dense128(decoded)[0])
    capsule_delta=sum(a!=b for a,b in zip(scalar,blobs['P10215'],strict=True))
    check(capsule_delta==prior['capsule']['differing_bytes'] and not prior['qualification'])
    check(len(localdata)==len(hostdata)==1151028*8 and len(stream)==870739*8)
    report.update(map_git=SOURCE,joined_sha256=sha(joined),old_static=static['prospective_comparison_coordinates'],
        expanded_coordinates=len(stream)//8,verified_expanded_sha256=sha(stream),host_packets=stats['packet_count'],
        reported_gate=prior['cross_runtime_exact_byte_gate'],differing_archive_bytes=capsule_delta,
        local_sha256=sha(localdata),hosted_sha256=sha(hostdata))
    return report,localdata,hostdata

def audit(localdata,hostdata,codec):
    vals=[]
    malformed=0
    rng=random.Random(254297)
    check(struct.calcsize('<d')==8)
    for sign in [0,1<<63]:
        for e in (0,1,1023,2046,2047):
            for mant in (0,1,8191,8192,8193,24576,(1<<52)-8192,(1<<52)-1):
                vals.append(sign+(e<<52)+mant)
        for bit in range(52):
            vals.append(sign+(1<<bit))
    vals.extend(rng.getrandbits(64)for _ in range(4096))
    for u in vals:malformed+=codec.code(u)[1]
    # Same archive value is deterministic, evaluated once per distinct bit pattern.
    records={}
    first=hashlib.sha256()
    second=hashlib.sha256()
    different=0
    nonzero=0
    subnormals=0
    signs=0
    diff_by_p=collections.Counter()
    q={i:collections.Counter()for i in [24,29,40,46,47,52,53,61]}
    max_err=max_rel=max_pair=0.
    for (u,),(v,) in zip(struct.iter_unpack('<Q',localdata),struct.iter_unpack('<Q',hostdata),strict=True):
        for z in (u,v):
            if z not in records:
                code,error=codec.code(z)
                check(not error and code<1<<51)
                value=struct.unpack('<d',struct.pack('<Q',z))[0]
                restored=decode(code)
                check((value==0)==(restored==0) and math.copysign(1.,value)==math.copysign(1.,restored))
                if value!=0:
                    max_rel=max(max_rel,abs(value-restored)/abs(value))
                max_err=max(max_err,abs(value-restored))
                records[z]=(value,code)
        x,c=records[u]
        y,d=records[v]
        first.update(struct.pack('<Q',c))
        second.update(struct.pack('<Q',d))
        check(c==d)
        if u!=v:
            different+=1
            signs+=int((x<0)!=(y<0))
            max_pair=max(max_pair,abs(x-y))
            for precision in range(1,54):
                a=encode(x,precision)
                b=encode(y,precision)
                check(not a[1] and not b[1])
                diff_by_p[precision]+=a!=b
        if x!=0:
            nonzero+=1
            subnormals+=abs(x)<2.**-1022
        if x!=0 or y!=0:
            for prec,cnt in q.items():
                a=round(math.ldexp(x,prec))
                b=round(math.ldexp(y,prec))
                cnt['different']+=a!=b
                cnt['new_zero_local']+=x!=0 and a==0
                cnt['new_zero_hosted']+=y!=0 and b==0
                cnt['i64_out_of_range']+=max(a,b)>=1<<63 or min(a,b)<-(1<<63)
    check(first.digest()==second.digest() and max_rel<=2.**-39)
    below=1.+2.**-39
    above=math.nextafter(below,math.inf)
    x=codec.code(struct.unpack('<Q',struct.pack('<d',below))[0])
    y=codec.code(struct.unpack('<Q',struct.pack('<d',above))[0])
    check(x!=y and not x[1] and not y[1])
    return dict(different_raw=different,max_pair_absolute=max_pair,sign_flips=signs,
        normal_significand_disagreements=dict(diff_by_p),fractional_bits_reference={k:dict(v)for k,v in q.items()},
        shadow_p39_sha256=first.hexdigest(),distinct_archive_words=len(records),local_nonzero=nonzero,local_subnormals=subnormals,
        maximum_p39_roundtrip_error=max_err,maximum_p39_relative_error=max_rel,
        one_ulp_counterexample=[below.hex(),above.hex(),x[0],y[0]],
        stress=len(vals),stress_rejections=malformed,calls=codec.total)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ['ledger','previous','cache','out']:
        parser.add_argument(n,type=Path)
    parser.add_argument('--deps',type=Path)
    args=parser.parse_args()
    report,one,two=acquire(args)
    with tempfile.TemporaryDirectory(dir=args.out.resolve().parent)as wd:
        dll=None
        if args.deps:
            pin,dll=build(args.deps,ROOT/'normal39.hepta',Path(wd))
            check(pin==FROZEN)
        report.update(metrics=audit(one,two,Numeric(dll)),reference_implementation='stdlib',
                      script_sha256=sha(Path(__file__).read_bytes()),source_sha256=SRC,
                      native=bool(dll),frozen=FROZEN)
    with args.out.open('x')as f:
        json.dump(report,f,indent=2,sort_keys=True,allow_nan=False)
        f.write('\n')
    print(report['covered'],report['remaining'],report['covered_ids_sha256'],report['metrics']['calls'])

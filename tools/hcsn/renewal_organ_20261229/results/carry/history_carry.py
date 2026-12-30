"""Recover 15 authored readouts and remove a Q24 ordering ambiguity. No old code imported."""
from pathlib import Path
from fractions import Fraction as F
import math,hashlib,json,re,argparse,struct,sys,ctypes,tempfile,random
Q=1<<24
ENV='072a0cace65b4d23871ad32fc9eb6f2fd4b47703'
def check(ok):
    if not ok:raise ValueError('source, arithmetic or runtime')
def digest(x):return hashlib.sha256(x).hexdigest()
def block(ids,root,k):
    oid=ENV if k=='ENV'else ids[k];p=root/oid
    check(re.fullmatch('[a-f0-9]{40}',oid)and not p.is_symlink()and p.is_file()and p.stat().st_size<=1000000)
    b=p.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
    return b
def archive(ids,root):
    owner=witness=0
    for k in ids:
        if k.startswith('P'):
            b=block(ids,root,k)
            if b[:8]==b'HPTACJ03':owner+=1
            elif b[:8]==b'HPTNWA01':witness+=1;check(len(b)%112==0)
            else:raise ValueError('unrecognized container')
    check(owner==witness==25)
    def receipt(i):return json.loads(block(ids,root,'R'+str(i)))
    stage=receipt(14176)['stages']
    check(len(stage)==4 and all(u['state_sha256']==v['previous_state_sha256']for u,v in zip(stage,stage[1:])))
    check([r['generation']for r in stage]==[1,1,2,2])
    n=sum(len(frames)for r in stage for frames in r['frame_hashes'])
    check(n==176 and all(len(r['state_sha256'])==11 for r in stage))
    a,b,c,d=[receipt(i)for i in (14182,14184,14203,14212)]
    check(a['active_calls']==0 and b['calls_before_death']+b['new_forward_calls_after_reopening']==16)
    check(c['positions']==176 and not c['physical_journals_read']and not d['activated'])
    models=[]
    for i in (14213,14216):
        r=receipt(i)
        check(r['callbacks']==r['matched_checkpoints']==len(r['committed'])==16)
        check(not r['activated']and not r['published'])
        models.append(dict(record=i,one_weight_image_bytes=r['one_memfd_bytes'],checkpoints=16,
                           state_bytes=r['state_bytes'],activated=False))
    return dict(owner_magic=owner,witness_magic=witness,upstream_stages=4,linked_state_digests=33,
        listed_frames=n,declared_mac_count=sum(r['q24_macs']for r in stage),
        numeric_positions=b['unique_numeric_positions'],upstream_frame_digests=b['unique_full_frame_digests'],
        upstream_barrier_rejections=len(a['rejections']),upstream_declined=d['rejected_cases'],
        separate_large_receipts=models)
def f32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def trits(rho):
    packs=[]
    for i in range(0,len(rho),20):
        digit=0
        for j in reversed(range(20)):
            v=rho[i+j]if i+j<len(rho)else 0
            check(v in (-1,0,1))
            digit=3*digit+(v+1)
        check(0<=digit<3**20<2**32)
        packs.append(digit)
    return packs
def build_head(d,s):
    # Parent DCT superposition -> binary32 -> child half -> signed fixed point.
    theta=[math.pi*(j+.5)/d for j in range(d)]
    w=[f32(2*math.sqrt(2)/d*(math.cos(32*a)+math.cos(36*a)))for a in theta]
    child=struct.pack('<'+str(d+1)+'f',*[a/2 for a in w],(s+4)/12)
    p=[round(x*Q)for x in w]
    y=struct.unpack('<'+str(d+1)+'f',child)
    c=[round(x*Q)for x in y[:-1]];b=round(y[-1]*Q)
    delta=[x-2*z for x,z in zip(p,c)]
    return child,p,c,b,delta
def bounds(p,c,b,rho,s,h):
    odd=sum(abs(t)for t in rho)
    tilt=F(Q*(s+1),6)
    a=2*b-Q//2
    left=(a-h*odd-1-tilt)/2;right=(a+h*odd-tilt)/2
    witness=[(-h*Q if t<0 else h*Q if t>0 else 0)for t in rho]
    hi=[-x for x in witness]
    k=next(i for i,t in enumerate(rho)if t==0 and 0<abs(c[i])<Q//2)
    witness[k]=-1 if c[k]>0 else 1
    return left,right,witness,hi
def direct(p,c,b,s,x):
    # The reference uses the actual unedited integer parent. Native receives no parent row.
    old=Q//2+sum(u*v for u,v in zip(x,p))//Q
    conventional=b+sum(u*v for u,v in zip(x,c))//Q
    mixed12=6*old+Q*(s+1)
    return conventional,mixed12
def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='dce6ccdb710542e2680b11a38c430a472e6424c2bd265b552e9e55526c2d6e30')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('quantized_head',1<<20),))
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

EXPECTED={"core":"c62110114c45f73ec7abae41b4ebeb05b95af569016e86979373eee7d84af189","object":"db5baf654f209453cb060686686a2d909ae2b0ca464710369419ea7c9fcbe79c","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"fd0198ee8895f77b8ea35099598efa0df5ba599c2704c6c785137a19ebb2fa94","bytes":17816,"rebuilt_twice":True}

def runner(so):
    check(digest(so.read_bytes())==EXPECTED['elf'])
    lib=ctypes.CDLL(str(so.resolve()));kernel=lib.quantized_head
    kernel.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    kernel.restype=ctypes.c_uint64
    def score(c,b,s,packs,x):
        check(len(c)==len(x)and len(c)in (1024,2048,2560)and len(packs)==(len(c)+19)//20)
        check(0<=s<=4 and 0<=b<=Q and max(map(abs,x))<=8*Q and max(map(abs,c))<=65536)
        v=[len(packs),b,s+1]
        for i,word in enumerate(packs):
            check(0<=word<3**20);v.append(word)
            for j in range(20*i,20*i+20):
                if j<len(c):v.extend((c[j],x[j]))
                else:v.extend((0,0))
        buf=struct.pack('<'+str(len(v))+'q',*v)
        inp=ctypes.create_string_buffer(buf);out=ctypes.create_string_buffer(16)
        check(len(buf)<1<<20 and kernel(inp,len(buf),out,16)==0 and inp.raw[:-1]==buf)
        return struct.unpack('<qq',out.raw)
    return score
def run(ids,root,native=None):
    data=archive(ids,root)
    a,b,c=[block(ids,root,k)for k in ('R14195','R14199','ENV')]
    check(digest(a)=='8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b')
    check(digest(b)=='3140e5bb08bd55c760af1e3e68d69a111d90aec100941929bbaf7f168a14e230')
    check(digest(c)=='8dd12ce3481119fe7d07222c32cb6049aa14fd509e01bc22c4e6101117ade9c3')
    old=json.loads(a)['results']
    env={(r['size'],r['successes'],r['hidden_abs_bound']):r for r in json.loads(c)}
    check(len(env)==30)
    cases=json.loads(block(ids,root,'R14224'))['cases']
    rows=[];ties=[];n=0;bank=bytearray(b'HCSNTR01')
    arch_th=0.;new_th=0.;finger=hashlib.sha256()
    for z,d in enumerate([1024,2048,2560]):
        spec=old[z];size=spec['size']
        for s in range(5):
            patch,p,v,bias,rho=build_head(d,s);packs=trits(rho)
            record=spec['rows'][s]
            check(record['patch']==digest(patch) and record['successes']==s and len(patch)==record['bytes'])
            encoded=struct.pack('<4I',d,s,bias,len(packs))+struct.pack('<'+str(d)+'i',*v)+struct.pack('<'+str(len(packs))+'I',*packs)
            bank.extend(encoded)
            rd,rs,bias,g=struct.unpack_from('<4I',encoded,0)
            check((rd,rs,bias,g)==(d,s,round(record['bias']*Q),len(packs)))
            v=list(struct.unpack_from('<'+str(rd)+'i',encoded,16))
            packs=list(struct.unpack_from('<'+str(g)+'I',encoded,16+4*rd))
            recovered=[packs[j//20]//(3**(j%20))%3-1 for j in range(rd)]
            check(recovered==rho and all(p[j]==2*v[j]+recovered[j]for j in range(rd)))
            item=dict(size=size,successes=s,patch_sha256=digest(patch),bytes=len(encoded),residue_bytes=4*len(packs),bounds=[])
            tests=[]
            for h in (1,8):
                l,u,x,y=bounds(p,v,bias,rho,s,h)
                ref=env[size,s,h];odd=sum(t!=0 for t in rho)
                check(odd==ref['odd_weights']==sum(x%2 for x in p)and ref['patch']==digest(patch))
                gap=F(bias)-Q//4-F(Q*(s+1),12)
                corner=abs(gap)+F(h*odd,2)
                check(gap==F(ref['bias_gap_q24'])and corner==F(ref['corner_abs_error_q24']))
                check(abs(float((corner+F(3,2))/Q)-ref['output_bound_exclusive'])<1e-12)
                sharp=max(abs(l),abs(u))
                check(sharp<corner+F(3,2))
                item['bounds'].append(dict(hidden=h,lower_q24=str(l),upper_q24=str(u),old_exclusive_q24=str(corner+F(3,2)),exact_max_abs_q24=str(sharp)))
                for row,target in ((x,l),(y,u)):
                    integer,num=direct(p,v,bias,s,row)
                    check(F(12*integer-num,12)==target)
                tests.extend((x,y))
                if z==0 and h==8:
                    arch_th=max(arch_th,ref['brier_and_root_bound_exclusive'])
                    new_th=max(new_th,float(2*sharp/Q))
            rng=random.Random(20261229+d+17*s)
            tests.extend([[0]*d,[-1]+[0]*(d-1),[8*Q]*d,[-8*Q]*d])
            tests.extend([[rng.randint(-8*Q,8*Q)for _ in range(d)]for _ in range(48)])
            for x in tests:
                expected=direct(p,v,bias,s,x)
                if native:check(native(v,bias,s,packs,x)==expected)
                finger.update(struct.pack('<qq',*expected));n+=1
            if s==2:
                integer,num=direct(p,v,bias,s,[-1]+[0]*(d-1))
                diff=(F(Q-integer,Q)**2-F(12*Q-num,12*Q)**2)
                anchor=cases[z]
                check(integer==anchor['old_q24']==anchor['new_q24']and F(num,12)==F(anchor['readonly_q24']))
                check(diff==F(anchor['readonly_gain_exact'])and diff>0 and not anchor['direct_gate']and anchor['readonly_gate'])
                ties.append(dict(size=size,integer=integer,mixed_numerator=num,brier_gain=str(diff)))
            rows.append(item)
    choices=[]
    for line in b.splitlines():
        r=json.loads(line)
        gap=min(u-v for u,v in zip(*r['qualify'],strict=True))
        check(math.isfinite(gap)and r['take']==(gap>0));choices.append(gap)
    def margins(t):
        take=sum(g>t+1e-10 for g in choices);hold=sum(g<-t-1e-10 for g in choices)
        return dict(threshold=t,take=take,retain=hold,ambiguous=len(choices)-take-hold)
    data.update(ledger=dict(archived=margins(arch_th),sharpened=margins(new_th)),
                ties=ties,entries=rows,score_cases=n,score_sha256=finger.hexdigest(),
                bank_bytes=len(bank),bank_sha256=digest(bank))
    return data,bytes(bank)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--compiler',type=Path);p.add_argument('--source',type=Path,default=Path(__file__).with_name('quantized_head.hepta'))
    p.add_argument('--write-bank',type=Path)
    args=p.parse_args();ids=json.loads(args.index.read_text())
    if args.compiler:
        with tempfile.TemporaryDirectory(prefix='quantized_',dir=args.source.parent)as work:
            info,so=build(args.compiler,args.source,Path(work));check(info==EXPECTED)
            result,bank=run(ids,args.cache,runner(so));result['build']=info
    else:result,bank=run(ids,args.cache)
    if args.write_bank:
        with args.write_bank.open('xb')as f:f.write(bank)
    print(json.dumps(result,sort_keys=True,indent=1))
if __name__=='__main__':main()

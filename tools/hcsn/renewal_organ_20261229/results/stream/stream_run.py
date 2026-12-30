"""No-training HIA comparison protocol. Run offline with the archived integer features and published labels."""
import argparse,ast,io,zipfile,importlib.util,statistics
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
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('step_tree_state',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='7b819e56a6214403191e3c782c5ced56c051c036b2ff71cb2b30179ef593dee9'
FROZEN={"core":"d0b324bd42026602e9567080befd3a7bd6fa3947ee6ed199e7bdcf9a626c16e3","object":"69b20970a16f43a3d2f3cf160306d0db0a189eeb325aeb32ad71c51e7d8858c7","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"c7826fdc2d922ec945e2b6f8c2f5ca1687ad78e0ccf0ef06a9c213192e3f1869","bytes":13720,"rebuilt_twice":True}
FILES={
  "R14889": "2584f123745d857ea55c526718b5553c716f18d2",
  "R14888": "2a2ec43627691f7db090b3da810a467ad2bfa602",
  "R15271": "2d622c54a1aa27a6bd90475c22497239cfc6e138",
  "R15272": "37b1d72e0b90ae0da09815aca54c3111d18aa9dd",
  "R15274": "9298c71dc5290bc2893d0d1d3d4b781ef09cd462",
  "P2899": "030f7c4221967eb4b571ce4c6167a5e8f6d5ec06",
  "P2823": "453b0d1921ffb1baf0f8f246d3b775a61d923d11",
  "P2824": "a880df0b5a98127b03edcd0321c827cdab2d0c6c",
  "P2898": "c4efbe817e750abb5325bcfb697a22a3d00d714c"
}
ROOT=Path(__file__).resolve().parent
FILE=ROOT/'stream_reader.py'
LOCK='ad6b09b44e74447f55af3fa264ad030190c4ca76c6c750b6b22f75a621cd02d1'
BANK='322341032a843259991d3cd1e9984b765aa85c9b6f62a1c63e09a052c6f8ca19'
check(sha(FILE.read_bytes())==LOCK)
spec=importlib.util.spec_from_file_location('hcsn_reader',FILE)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
names=module.METHODS
def rows(base,tag):
    oid=FILES[tag]
    raw=(base/oid).read_bytes()
    check(hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==oid)
    if tag[0]=='R':
        return json.loads(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        check(archive.namelist()==['x.npy'] and archive.infolist()[0].file_size<4<<20)
        buf=archive.read('x.npy')
    check(buf.startswith(b'\x93NUMPY\x01\x00'))
    length=int.from_bytes(buf[8:10],'little')
    check(length<1024)
    header=ast.literal_eval(buf[10:10+length].decode('ascii'))
    n=(len(buf)-10-length)//60
    check(header=={'descr':'<i4','fortran_order':False,'shape':(n,15)})
    return list(struct.iter_unpack('<15i',buf[10+length:]))
class Native:
    def __init__(self,dll):
        check(sha(dll.read_bytes())==FROZEN['elf'])
        self.so=ctypes.CDLL(str(dll.resolve()))
        self.call=self.so.step_tree_state
        self.call.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.call.restype=ctypes.c_uint64
        self.counter=0
        for index in range(9):
            v=[0]*9
            v[index]=(1<<64)-1
            check(self.compute(v)==(0,0,0,1))
        for indexes in [(3,4),(5,3),(6,7),(3,8)]:
            v=[0]*9
            for i in indexes:v[i]=1<<24
            check(self.compute(v)==(0,0,0,1))
    def compute(self,v):
        b=struct.pack('<9Q',*v)
        src=ctypes.create_string_buffer(b)
        dst=ctypes.create_string_buffer(32)
        check(self.call(src,len(b),dst,32)==0 and src.raw[:-1]==b)
        self.counter+=1
        return struct.unpack('<4Q',dst.raw)
    def __call__(self,x,y,t,drive,row,expected):
        new=self.compute((x,y,t,*row))
        check(new==expected+(0,))
        return new[:3]
def assess(files):
    n=len(files)
    positions=sum(r[0]for r in files)
    check(n>1 and positions>0)
    by_file={k:[r[1][j]/r[0]for r in files]for j,k in enumerate(names)}
    macro={k:statistics.fmean(v)for k,v in by_file.items()}
    micro={k:math.fsum(r[1][j]for r in files)/positions for j,k in enumerate(names)}
    correct={k:sum(r[2][j]for r in files)/positions for j,k in enumerate(names)}
    contrasts={}
    for base in names:
        if base=='hcsn':continue
        d=[u-v for u,v in zip(by_file['hcsn'],by_file[base])]
        contrasts[base]=dict(negative=sum(x<0 for x in d),positive=sum(x>0 for x in d),
            equal=sum(x==0 for x in d),mean=statistics.fmean(d),
            leave_one_range=[(math.fsum(d)-x)/(n-1)for x in (max(d),min(d))])
    return dict(files=n,positions=positions,macro=macro,micro=micro,accuracy=correct,hcsn_minus=contrasts)

def count(model):
    frontier=[t.root for t in model.experts]
    total=0
    while frontier:
        held=frontier.pop()
        total+=1
        frontier.extend(held.route.values())
    return total
def run(cache,domain,tags,bank,callback):
    model=module.Router(bank)
    checksum=hashlib.sha256()
    grouped={x:[]for x in ['all','kept','strict']}
    lengths=[]
    audit=rows(cache,'R15274')[domain]
    totals=[0.]*len(names)
    max_regret=[0.,0.]
    for stage,(label,feature)in enumerate(tags):
        panel=rows(cache,label)
        side=rows(cache,feature)
        check(list(panel)==sorted(panel))
        if stage==1:
            check(set(panel)==set(audit))
        loc=0
        for f,entries in panel.items():
            check(entries)
            losses=[0.]*len(names)
            correct=[0]*len(names)
            model.reset()
            for _,key,y in entries:
                x=side[loc]
                loc+=1
                check(0<=key<32)
                offered=model.offer(key,x)
                for j,probs in enumerate(offered):
                    check(min(probs)>0 and abs(sum(probs)-1)<1e-10)
                    loss=-math.log(probs[y])
                    losses[j]+=loss
                    totals[j]+=loss
                    correct[j]+=int(max(range(6),key=probs.__getitem__)==y)
                checksum.update(struct.pack('<%dd'%(len(offered)*6),*(v for row in offered for v in row)))
                model.reveal(y,callback)
                a=totals[names.index('bayes')]-min(totals[:6])
                b=totals[-1]-min(totals[names.index(v)] for v in ['static','bayes','hcsn'])
                max_regret[0]=max(max_regret[0],a)
                max_regret[1]=max(max_regret[1],b)
                check(a<=math.log(6)+1e-7 and b<=math.log(3)+1e-7,'prefix bound')
            if stage:
                rec=audit[f]
                check(len(entries)==rec['n'])
                record=(len(entries),losses,correct)
                grouped['all'].append(record)
                if rec['status']=='kept':grouped['kept'].append(record)
                if rec.get('score',1.)<.60:grouped['strict'].append(record)
        check(loc==len(side))
        lengths.append((len(panel),loc))
    return dict(sizes=lengths,groups={k:assess(v)for k,v in grouped.items()},tree_nodes=count(model),
        max_prefix_regret=max_regret,state_updates=model.calls,sha256_states=model.digest.hexdigest(),sha256_all_probabilities=checksum.hexdigest())
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--deps',type=Path)
    parser.add_argument('--weights',type=Path)
    a=parser.parse_args()
    if a.weights:
        bank=a.weights.read_bytes()
    else:
        bank=module.bank()
    check(sha(bank)==BANK)
    with tempfile.TemporaryDirectory(dir=a.out.resolve().parent)as d:
        f=None
        if a.deps:
            stamp,dll=build(a.deps,ROOT/'tree_state.hepta',Path(d))
            check(stamp==FROZEN)
            f=Native(dll)
        report={}
        for repo,tags in [('HeptaKernel',[('R14888','P2823'),('R15271','P2898')]),
                           ('Trillionnium-Chain',[('R14889','P2824'),('R15272','P2899')])]:
            report[repo]=run(a.cache,repo,tags,bank,f)
            print(repo,report[repo]['sizes'],report[repo]['tree_nodes'],flush=True)
        output=dict(methods=names,repositories=report,bank_bytes=len(bank),sha256_bank=BANK,
            compiler=FROZEN,source_sha256=SRC,script_sha256=sha(Path(__file__).read_bytes()),
            reader_sha256=LOCK,files=FILES,native_calls=f.counter if f else 0)
    with a.out.open('x')as fd:
        json.dump(output,fd,sort_keys=True,indent=2,allow_nan=False)
        fd.write('\n')
if __name__=='__main__':
    main()

"""HIA v9 on CPU. Checked scalar projection and three-topic integer release gate."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
from ctypes import CDLL,c_void_p,c_uint64,create_string_buffer
import sys,struct,json,subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
NAMES=('subject','place','link','commit','emit','one','two')
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
def check(x):
    if not x:raise ValueError('native verification')
def build(deps,dest):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_program_native as native
    from hepta import hia_agent_assembly as asm
    f=HERE/'openpi.hepta'
    program=asm.assemble_program(f.read_text('ascii'))
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('openpi_score',1<<20),('openpi_accept',1<<20)))
    check(obj.implementation_sha256==COMPILER)
    a,b=[dest/(n+'.so')for n in ('a','b')]
    for p in (a,b):native.compile_program_machine(obj,program=program,output=p,linker='ld')
    check(a.read_bytes()==b.read_bytes())
    return a,dict(source=sha256(f.read_bytes()).hexdigest(),core=program.sha256,object=obj.sha256,
      compiler=COMPILER,bytes=a.stat().st_size,elf=sha256(a.read_bytes()).hexdigest(),
      ld=subprocess.check_output(['ld','-v'],text=True).strip(),repeat=True)

def dispatch(fn,src,n):
    check(0<len(src)<=1<<20 and 0<n<=131072)
    a=create_string_buffer(src);b=create_string_buffer(n*8)
    status=fn(a,len(src),b,len(b))
    check(not status and a.raw[:-1]==src)
    return struct.unpack('<%dq'%n,b.raw)
class Native:
    def __init__(self,so,records):
        self.lib=CDLL(str(so.resolve()))
        self.op=self.lib.openpi_score
        self.gate=self.lib.openpi_accept
        for f in (self.op,self.gate):
            f.argtypes=[c_void_p,c_uint64,c_void_p,c_uint64]
            f.restype=c_uint64
        self.rows=[records[k]['assignment']['coefficients']for k in NAMES]
        self.base=self.pack(self.rows)
        self.calls=0
    @staticmethod
    def pack(rows):
        check(len(rows)==7 and all(len(r)==12 and all(type(x)is int and abs(x)<=63 for x in r)for r in rows))
        return b''.join(struct.pack('<12q',*r)for r in rows)
    def many(self,qs,rows=None):
        check(0<len(qs)<=32768 and all(type(r)is int and 0<=r<7 and type(k)is int and 0<=k<4096 for r,k in qs))
        prefix=self.base if rows is None else self.pack(rows)
        block=b''.join(struct.pack('<2Q',r,k)for r,k in qs)
        self.calls+=1
        return dispatch(self.op,prefix+block,len(qs))
    def release(self,w,d,miss,stats):
        check(abs(w)<=31 and abs(d)in (2,4,6,8,12)and 0<=miss<=100000)
        check(len(stats)==3)
        for n,old,h,new,g in stats:
            check(0<n<=100000 and 0<=h<=min(n,old)and 0<=g<=min(n,new) and max(old,new)<=100000)
        return dispatch(self.gate,struct.pack('<18q',w,d,miss,*sum(stats,[])),2)
class Cell:
    def __init__(self,h,i):
        self.h=h;self.i=i
    def __getitem__(self,address):
        return self.h.many([(self.i,int(address))])[0]
def trial(h,examples,reference):
    import numpy as np
    from openpi_edit import Evaluation,TOP,f1
    ev=Evaluation(examples,TOP)
    table=list(h.rows[4]);baseline=table.copy()
    receipts=[];totals=0;approved=0
    for logged in reference['direct']['trials']:
        before=ev.run(tuple(table))
        parent=ev.result(before)
        check(parent==logged['before'])
        candidates=[];elig=0
        for i in range(12):
            for d in (-12,-8,-6,-4,-2,2,4,6,8,12):
                proposed=table.copy();proposed[i]+=d
                if abs(proposed[i])>31:
                    check(h.release(table[i],d,0,[[1,0,0,1,1]]*3)==(table[i],0))
                    totals+=1;continue
                rows=h.rows.copy();rows[4]=proposed
                values=np.array(h.many([(4,int(k))for k in ev.masks],rows))
                ok=(values>0)[ev.pos]
                pick=ok&(np.cumsum(ok,axis=1)<=3)
                check(np.array_equal(pick,ev.run(tuple(proposed))))
                lose=sum(ev.diff(before,pick)['lost'])
                results=ev.result(pick)
                inp=[[parent[t][-1],*parent[t][::2][:2],*results[t][::2][:2]]for t in TOP]
                val,take=h.release(table[i],d,lose,inp);totals+=1
                gain=[f1(results[t])-f1(parent[t])for t in TOP]
                expected=not lose and min(gain)>=0 and f1(results['total'])>f1(parent['total'])
                check(take==int(expected) and val==(proposed[i]if expected else table[i]))
                if not take:continue
                elig+=1
                merit=(min(gain),sum(gain),f1(results['total']),-abs(d),-i,-d)
                candidates.append((merit,i,val,d))
        check(elig==logged['evaluated'].get('eligible',0))
        if candidates:
            _,i,val,d=max(candidates)
            check(logged['accepted']and (logged['index'],logged['delta'])==(i,d))
            table[i]=val;approved+=1
            check(table==logged['weights']==h.rows[4+approved])
        else:check(not logged['accepted'])
        receipts.append(dict(admissible=elig,selected=bool(candidates),
            parameter_sha=sha256(struct.pack('<12q',*table)).hexdigest()))
    check(table==reference['final'])
    for stage in reversed(reference['direct']['trials']):
        if stage['accepted']:table[stage['index']]-=stage['delta']
    check(table==baseline)
    return dict(stages=receipts,tests=totals,selected=approved,restored=True)
def test(deps,training,cache=None):
    from openpi_param import analytic,read,tablehash
    from openpi_edit import collect,train
    from openpi_forward import predict,load,ARMS,checked
    from openpi_model import run
    from openpi_grid import dump
    from openpi_cache import panel
    program=checked()
    records=json.loads((HERE/'openpi_ports.json').read_bytes())
    ref=json.loads((HERE/'edition22a.json').read_bytes())
    banks=load()
    examples=collect(training,banks['initial'])
    counter={}
    with TemporaryDirectory()as d:
        p,n=build(deps,Path(d))
        check(n['core']=='cb25787bbb59244b11ab6d81d4d38b463f0bcc98782522c103752f412c6ff5e6')
        check(n['object']=='ff392c6183ac6f6987a7efd8a7288c269c8e4effbdeac61093b598c563cb04a6')
        h=Native(p,records)
        grid=h.many([(i,k)for i in range(7)for k in range(4096)])
        hashes=[]
        for i,name in enumerate(NAMES):
            x=grid[i*4096:(i+1)*4096]
            check(x==analytic(h.rows[i]))
            hashes.append(tablehash(x))
            check(hashes[-1]==records[name]['short_sha'])
        tests=0
        for fn in (lambda:h.many([]),lambda:h.many([(7,0)]),lambda:h.many([(0,4096)]),lambda:h.many([(0,-1)]),
                   lambda:h.release(0,3,0,[[1,1,1,1,1]]*3),lambda:h.release(2,4,0,[[0,0,0,0,0]]*3)):
            try:fn()
            except ValueError:tests+=1
        check(tests==6)
        stat=trial(h,examples,ref)
        slots=[Cell(h,i)for i in range(7)]
        def with_rows(v):return dict(subject=slots[0],place=slots[1],link=slots[2],commit=slots[3],emit=slots[v])
        active=with_rows(6)
        calls=h.calls
        for topic,item in train(training):
            ss=item['sentence_texts']
            z,native=run(ss,active)
            q,other=run(ss,banks['edited'])
            check(z==q and native==other)
            counter[topic]=counter.get(topic,0)+1
        train_calls=h.calls-calls
        paired={}
        if cache is not None:
            # Explicitly not a replacement for the frozen two-panel score.
            expect=json.loads((HERE/'openpi_cache.json').read_bytes())
            for s in ('dev','test'):
                lines=(cache/s/'input.jsonl').read_bytes().splitlines(keepends=True)
                check(sha256(b''.join(sorted(lines))).hexdigest()==expect[s]['inputs'])
                cache_out={name:[]for name in ARMS}
                source=load()
                for i,arm in enumerate(('initial','first','edited')):source[arm]=with_rows(i+4)
                count=h.calls
                for b in lines:
                    output,_=predict(json.loads(b),source)
                    for a in ARMS:cache_out[a].append(dump(output[a]))
                cmp=panel(lines,cache_out)
                check(cmp['associations']==expect[s]['associations'])
                paired[s]=dict(pages=len(lines),associations=len(ARMS)*len(lines),native_scalar_calls=h.calls-count)
        return dict(build=n,grid=len(grid),ids=hashes,selection=stat,training=counter,train_scalar_calls=train_calls,
               bad_host_inputs=tests,association_replay=paired,program=program,scores=False)
if __name__=='__main__':print(json.dumps(test(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))

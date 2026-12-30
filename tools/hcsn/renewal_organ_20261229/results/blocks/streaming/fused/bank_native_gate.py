"""HIA-produced one-hot self-edit with on-device selected projection, still a bounded digital experiment."""
from pathlib import Path
from struct import Struct
from collections import Counter
import ctypes as C,json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from bank_core import build,check,sha,pinned,INITIAL,rows,BANK_PIN
from bank_port import Port,pack
from bank_verify import expected,aliases,reference
from bank_guard import Gate
BASE='dd495b3bbea3f740e4753634024d705a0c6c5216daa205ad9e3584f479baab11'
WEIGHT=Struct('<3q');OUT=Struct('<386q')
START=(1,0,0)
def source(raw):
    check(sha(raw.encode())==BASE,'input program')
    raw=raw.replace('-> (u32) effects(write,trap)','-> (i64,i64,i64,i64) effects(write,trap)')
    raw=raw.replace('  complete:u32 = const 0\n  ret(complete)','  ret(row26old,row28old,row30old,row32old)')
    def out(k):return ','.join(f'probe{k}{i}:i64'for i in range(4))
    for k in 'BAP':raw=raw.replace('status'+k+':u32',out(k))
    lines=[raw.split('  ret(statusP)')[0].rstrip()]
    def put(s):lines.append('  '+s)
    for n,v in [('g0',0),('g1',1)]:put(f'{n}:i64 = const {v}')
    for j,k in enumerate('BAP'):
        put(f'gp{k}:usize = const {3888+8*j}')
        put(f'gw{k}:u64 = buffer.load.u64.le(da,gp{k})')
        put(f'old{k}:i64 = int.cast(gw{k}) {{"mode":"wrap"}}')
    for k in 'BA':
        for i in range(4):
            put(f'm{k}{i}:bool = compare.eq(probe{k}{i},probeP{i})')
        put(f'l{k}:bool = bool.and(m{k}0,m{k}1)')
        put(f'r{k}:bool = bool.and(m{k}2,m{k}3)')
        put(f'ok{k}:bool = bool.and(l{k},r{k})')
    for z in ('wasB:bool = compare.eq(oldB,g1)','notP:bool = compare.eq(oldP,g0)',
         'keepB:bool = bool.and(okB,wasB)','tryA:bool = bool.and(okA,notP)',
         'newB:i64 = select(keepB,g1,g0)','tempA:i64 = select(tryA,g1,g0)',
         'newA:i64 = select(keepB,g0,tempA)','used:i64 = int.add.checked(newB,newA)',
         'newP:i64 = int.sub.checked(g1,used)'):put(z)
    for j,k in enumerate('BAP'):
        put(f'delta{k}:i64 = int.sub.checked(new{k},old{k})')
        put(f'term{k}:i64 = int.mul.checked(new{k},d{k})')
        for offset,prefix in [(2448,'new'),(2472,'delta')]:
            q=prefix+k
            put(f'{q}slot:usize = const {offset+8*j}')
            put(f'{q}raw:u64 = int.cast({q}) {{"mode":"wrap"}}')
            put(f'_ = buffer.store.u64.le(do,{q}slot,{q}raw)')
    put('part:i64 = int.add.checked(termB,termA)')
    put('active:i64 = int.add.checked(part,termP)')
    put('slotActive:usize = const 2496')
    put(out('chosen')+' = call project(active,edits,do,slotActive)')
    put('okstatus:u32 = const 0');put('ret(okstatus)')
    return '\n'.join(lines)+'\nend\n'
class Feedback:
    def __init__(self,path,pin):
        self.f=Port(path,pin).f;self.state=INITIAL;self.w=START;self.log=[]
    def step(self,words,version,noise,edits):
        data=pack(words,version,self.state,noise,edits)+WEIGHT.pack(*self.w)
        check(self.w in ((1,0,0),(0,1,0),(0,0,1)),'weight domain')
        a=C.create_string_buffer(data,len(data));b=C.create_string_buffer(OUT.size)
        check(self.f(a,len(data),b,OUT.size)==0,'native')
        raw=OUT.unpack(b.raw)
        new=raw[306:309];delta=raw[309:312]
        check(new in ((1,0,0),(0,1,0),(0,0,1))and tuple(x+y for x,y in zip(self.w,delta))==new,'weight derivative')
        if new!=self.w:self.log.append(delta)
        self.w=new;self.state=tuple(zip(raw[4:84:2],raw[5:84:2]))
        return raw[312:316],raw[316:351],raw[351:],raw[:306]
    def undo(self):
        while self.log:
            self.w=tuple(x-y for x,y in zip(self.w,self.log.pop()))
        check(self.w==START,'inverse')
def test(deps,base,bank,target):
    root=Path(target);root.mkdir(exist_ok=False)
    code=source(pinned(base,BASE))
    (root/'active.hepta').write_text(code)
    pin=build(deps,code,root/'active.so')
    def fresh():return Feedback(root/'active.so',pin['elf'])
    names,_,_=rows(bank);b=json.loads(pinned(bank,BANK_PIN))
    here=fresh();g=Gate();counts=Counter();updates=[];passed=0
    for epoch,d in enumerate([0,1,2,3,1,0]):
        for f in range(256):
            w=((f*29)&1023,(f*317+11)&1023,(f*121+699)&1023,1023-f)
            noise=tuple(((d if ((i+3*f)%5)<2 else -d),)*10 for i in range(40))
            mask=f*3%32;v=f//3&1
            old=here.state
            q,y,z,raw=here.step(w,v,noise,mask)
            branches=[raw[i+4:i+39]for i in range(84,306,74)]
            i,j=g.observe(branches)
            goal=expected(b,w);counts[j]+=1
            check(here.state==reference(b,w,v,old,noise)and here.w==g.weight,'transition')
            check(q==w and y==goal and z==aliases(goal,names,mask),'active projection')
            if i!=j:updates.append([epoch,f,*here.log[-1]])
            passed+=1
    check(len(updates)==2,'update count')
    held=here.state;here.undo();check(here.state==held,'undo changed state')
    # Amplitude four is outside the production contract. Demonstrate exact native ambiguity.
    def adverse(bit):
        e=fresh();capture=[]
        for step in range(3):
            word=1 if step<2 else bit
            err=((0,-2)*5 if step==0 else (0,-4)*5 if step==1 else
                 ((-4,4)*5 if bit else (0,-4)*4+(-1,-4)))
            data=pack((word,0,0,0),int(step<2),e.state,((0,)*10,)*40,0)
            data=data[:56]+Struct('<10q').pack(*err)+data[136:]+WEIGHT.pack(*e.w)
            a=C.create_string_buffer(data,len(data));dest=C.create_string_buffer(OUT.size)
            check(e.f(a,len(data),dest,OUT.size)==0,'adverse status')
            r=OUT.unpack(dest.raw);e.state=tuple(zip(r[4:84:2],r[5:84:2]));e.w=r[306:309]
            capture.append(r)
        return capture
    a,c=adverse(0),adverse(1)
    check(a==c and a[-1][312]==0,'boundary counterexample')
    return dict(build=pin,frames=passed,chosen=list(counts[i]for i in range(3)),updates=updates,
       exact_before_and_after=True,unchanged_state_on_undo=True,amplitude_four=dict(
          different_last_bits=[0,1],identical_output_histories=True,returned_word=a[-1][312]))
if __name__=='__main__':print(json.dumps(test(*sys.argv[1:]),sort_keys=True,indent=1))

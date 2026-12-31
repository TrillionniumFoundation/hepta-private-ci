"""Local HIA-v8 F64 forward, state-only HIA-v9 recovery. Synthetic input only."""
import os,sys,tempfile,json,math,itertools,random
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from async_bound import *
from async_native import coordinates,build,source
from async_limit import collapse
def capture(m,previous,tmp):
    class Checked(type(previous)):
        def step(self,b,a,c):
            if self.phase==0:
                r=[[float(c[k][j])for k in ('da','ra','db','g','rb')]for j in (0,62,63)]
                if self.collect:self.rows[self.expected]=r
                need(self.rows[self.expected]==r,'coefficient mismatch')
            return super().step(b,a,c)
    h=Checked(tmp)
    h.rows=[None]*3;h.collect=True;h.fixed=previous.fixed;h.capture=False
    for i in [0,1,None]:h.pulse(m,None,i,1.)
    h.collect=False
    return h
def summary(m,h,interpret,slot,depth=5):
    start=h.calls;counters={};cells={}
    def scan(state,word,gaps):
        if len(word)>=depth:return
        for bit in (0,1):
            digits=word+str(bit)
            target=int(digits[-2:],2)
            now=state
            for gap in range(3):
                y,now,_=h.pulse(m,now,bit if gap==0 else None,1.)
                txt=gaps+str(gap);history=''.join(s+'2'*int(t)for s,t in zip(digits,txt))
                code=interpret(now)
                z,old=slot(float(now.ready[0,63]))
                z8=math.floor(256*float(now.ready[0,63]))
                need(z==z8 or z==old==-1,'old port contract')
                z=z8
                mem=int(y[4]>0)+2*int(y[5]>0)
                need(code==target,'state-only recovery')
                groups=['all','trailing_'+str(gap)]
                if gap==1:groups.append('ordinary_last')
                if gap>0:groups.append('positive_last')
                n=sum(t!='1'for t in txt)
                if n==0:groups.append('ordinary')
                if n==1:
                    groups.append('one_omission'if '0'in txt else 'one_repeat')
                    if gap==1:groups.append(groups[-1]+'_before_last')
                for name in groups:
                    r=counters.setdefault(name,dict(n=0,old_rejections=0,wrong=[0,0,0],first_bad_old=None,first_conflict_q8=None))
                    r['n']+=1
                    r['old_rejections']+=int(old<0)
                    for j,ans in enumerate((mem,old,code)):r['wrong'][j]+=int(ans!=target)
                    if old!=target and (not r['first_bad_old']or len(history)<len(r['first_bad_old']['ticks'])):
                        r['first_bad_old']=dict(ticks=history,old=old,target=target,floor8=z)
                    key=(name,z)
                    if key in cells and cells[key][1]!=target:
                        a,p=cells[key];prior=r['first_conflict_q8']
                        if not prior or len(a)+len(history)<sum(map(len,prior['ticks'])):
                            r['first_conflict_q8']=dict(ticks=[a,history],targets=[p,target],floor8=z)
                    if key not in cells or len(history)<len(cells[key][0]):cells[key]=(history,target)
                scan(now,digits,txt)
    scan(m.initial(),'','')
    need(h.calls-start==376*sum(6**k for k in range(1,depth+1)),'shared prefixes')
    return dict(max_pulses=depth,wrong_order=['V2','A63_floor8','unphase'],groups=counters,affine_calls=h.calls-start)
def more(m,h,inspect):
    def walk(history,mode=0):
        s=m.initial()
        bits=''
        for j,c in enumerate(history):
            dt=(1.,.5 if j%2 else 1.5,0. if j%2 else 1e6)[mode]
            _,s,_=h.pulse(m,s,None if c=='2'else int(c),dt)
            if c!='2':bits+=c
            if mode or len(history)<60:need(inspect(s)==int(bits[-2:]or '0',2),'walk')
        return s
    witness=[]
    for a,b in [
      ('020122020002020022100200212121122012202','002122021212021001220220212021020121002'),
      ('01212121122022102201120212122','12012002211020200112102200012'),
      ('012020201212120201020200212202','102121001020120120100000121002')]:
        need(all(w[0]!='2' and w[-1]=='2' and '222'not in w for w in (a,b)),'schedule')
        if not witness:need(a.count('2')==b.count('2') and a[-2]!='2' and b[-2]!='2','equal pulse counts')
        x,y=walk(a),walk(b)
        need(len(a)==len(b)and x.ready[0,63]==y.ready[0,63]and inspect(x)!=inspect(y),'single-slot conflict')
        witness.append(dict(ticks=[a,b],pulses=[len(s)-s.count('2')for s in (a,b)],pairs=[inspect(x),inspect(y)],common_a63=float(x.ready[0,63]).hex()))
    # Two short histories sharing a long blank suffix.
    x,y=walk('0'+'2'*80),walk('1'+'2'*80)
    a,b=[[math.floor(z*Q)for z in coordinates(s)]for s in (x,y)]
    need(a==b and inspect(x)==inspect(y)==-1,'finite precision limit')
    rng=random.Random(329)
    history=''.join(str(rng.randrange(2))+'2'*rng.randrange(3)for _ in range(160))
    st=[walk(history,k)for k in range(3)]
    need(all(coordinates(s)==coordinates(st[0])for s in st),'clock independence')
    return dict(slot_collision=witness,prolonged_idle=dict(idles=80,targets=[0,1],Q29=a,answers=[inspect(x),inspect(y)],
       raw_equal=coordinates(x)==coordinates(y)),jitter=dict(pulses=160,ticks=len(history),seed=329,
       schedules=['unit','1.5/.5','1e6/0'],errors=0,last_coordinates_equal=True))
def extension(m,h,iq,call14,call6):
    r=random.Random(71342)
    counts=[0,0,0];calls=h.calls
    def check(history):
        s=m.initial();target=0;total=0
        for bit,gap in history:
            target=2*(target%2)+bit
            for event in [bit]+[None]*gap:
                _,s,_=h.pulse(m,s,event,.5+r.randrange(1025)/1024)
                x=coordinates(s)
                z=[math.floor(q*Q)for q in x]
                answer=call14(*x)
                fast=call6(*x)
                need(answer==target==peel(z,iq,depth=14),'depth-14')
                need(fast==peel(z,iq) and fast in (-1,target),'safe depth-6 abstention')
                counts[0]+=1;counts[1]+=int(fast<0);total+=1
        return total
    for i,j,g,k in itertools.product(range(2),range(2),range(7),range(7)):
        check([(i,g),(j,k)])
    counts[2]=check([(r.randrange(2),r.randrange(7))for _ in range(96)])
    return dict(interval=[0,6],seed=71342,two_pulse_cases=196,long_pulses=96,
       ticks=counts[0],short_rejections=counts[1],long_ticks=counts[2],wrong_among_returned=[0,0],
       elapsed='0.5+j/1024 for j in 0..1024',affine_calls=h.calls-calls)
def stress(h,proof,read):
    # Disturb only the certified triangular substate, not the archived model.
    ix=proof['inverse']
    M=matrices(h.rows)
    stats=[]
    for e in [float(ETA)-2**-48,1e-5,.0001,.001]:
        r=random.Random(171829)
        wrong=0
        first=None
        checked=0
        for stream in range(16):
            x=[.5]*D
            answer=0
            for k in range(192):
                pulse=r.randrange(2)
                answer=2*(answer&1)+pulse
                for i in [pulse]+[2]*r.randrange(3):
                    x=[sum(float(c)*y for c,y in zip(row,x))+float(row[-1])+r.choice((-1,1))*e
                       for row in M[i]]
                    got=read(*x)
                    need(got==peel([math.floor(y*Q)for y in x],ix),'ABI mismatch')
                    checked+=1
                    if got!=answer:
                        wrong+=1
                        if first is None:first=dict(stream=stream,pulse_index=k,expected=answer,reply=got)
        stats.append(dict(injected=e,checked=checked,wrong=wrong,first=first))
    need(stats[0]['wrong']==0 and stats[-1]['wrong']>0,'noise sensitivity')
    return stats
def run(src,deps,lease,loop,slot):
    sys.path.insert(0,str(Path(slot).resolve()))
    from slot_trace import bootstrap,digest
    from slot_native import bits,build as build_slot
    output=dict(protocol='hepta-hcsn-unphase-v1',scripts={k:digest(HERE/k)for k in
      ('async_run.py','async_bound.py','async_native.py','async_limit.py')})
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,h0,output['identity']=bootstrap(src,deps,lease,loop,tmp)
        h=capture(m,h0,tmp)
        output['V2']=m.identity
        output['dyadic_rows']=[[[x.hex()for x in row]for row in cs]for cs in h.rows]
        proof=output['proof']=certify(h.rows)
        iq=proof['inverse']
        raw,output['slot']=build_slot('readslot',tmp)
        call,output['v9']=build(iq,tmp)
        need(output['v9']['compiler']==output['identity']['compiler'],'compiler')
        for bad in (-0.,1.,.1,-1.,math.nan,math.inf):
            for j in range(D):
                x=[.5]*D;x[j]=bad
                need(call(*x)==-1,'input rejection')
        def inspect(s):
            x=coordinates(s)
            a=call(*x)
            need(a==peel([math.floor(v*Q)for v in x],iq),'native disagreement')
            return a
        need(coordinates(m.initial())==[.5]*D and inspect(m.initial())==0,'initial')
        output['enumeration']=summary(m,h,inspect,lambda x:raw(bits(x)))
        output['cases']=more(m,h,inspect)
        output['sensitivity']=stress(h,proof,call)
        call14,output['v9_extended']=build(iq,tmp,14)
        output['extension']=extension(m,h,iq,call14,call)
        output['unbounded_tail']=collapse(m,h)
        output['forward_affine_calls']=h.calls+h0.calls
        output['forward_ticks']=output['forward_affine_calls']//376
        return output
if __name__=='__main__':
    if len(sys.argv)!=6:raise SystemExit('async_run.py RELEASE HEPTA LEASE CAUSAL_EDIT SLOT_MEMORY')
    print(json.dumps(run(*sys.argv[1:]),ensure_ascii=False,indent=2,allow_nan=False))

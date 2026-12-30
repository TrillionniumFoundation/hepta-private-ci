"""Native readout consistency and address-bound document approval controls."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_dual import *
from span_dual import advance,edit,encode as address,unrank,NUMS
from document_app import data,cases,route,PRIOR,patch,FILES,DESK,blanks,render,init,commit,read,unpack,infer
import time,statistics,subprocess
def audit(net):
    total=0;gaps=0;cold=0;seen=set()
    for age,b in enumerate(net.bands):
        start=0
        for a,z,word in struct.iter_unpack('<QQQ',b):
            for q in (a,z):
                assert net.lookup(net.clock,q)==age+1 and net.lookup(b,q)==word
                total+=1
            if start and a>start+1:
                try:net.lookup(b,start+1)
                except ArithmeticError:gaps+=1
                else:raise AssertionError
            seen.add(word);start=z
    assert total==651904 and len(seen)==NUMS
    # Every possible state, read and edit both slots on cyclic shift.
    rows=unrank(np.arange(NUMS,dtype='i8'))
    comparisons=0
    for j,z in enumerate(rows.tolist()):
        s,i,l,t=z;word=s+32*i+1024*l+32768*t
        assert word in seen and net.recode(word,2,6,True)==(tuple(z),1)
        for slot in [0,1]:
            k=(j+slot)%17;y=edit(z,slot,k)
            idx=address(y)
            assert net.recode(word,slot+1,k,False)==(y,idx+2 if idx>=0 else 0)
            comparisons+=1
    direct=Store(maps(1024),compact=True)
    rng=np.random.default_rng(672908)
    for age,side,value,neg in rng.integers((0,0,0,0),(52,3,17,5),size=(3072,4)).tolist():
        args=(age,side-1 if side else None,value,neg==0)
        assert net.operate(*args)==direct.operate(*args)
        assert tuple(int(float(v)*Q)for v in direct.state)==net.state
    invalid=0
    for args in [(0,3,1,0),(0,1,23,0),(0,2,0,2),(17,1,2,0),(32,0,0,0),(32*32*32,1,1,0)]:
        try:net.recode(*args)
        except ValueError:invalid+=1
    assert invalid==6
    return dict(bands=len(net.bands),intervals=total//2,bytes=len(net.clock)+sum(map(len,net.bands)),
      maximum_read_buffer=max(map(len,net.bands)),checked_endpoints=total,rejected_gaps=gaps,states=len(seen),
      edits=compared(comparisons),denied_checks=NUMS,invalid=invalid,sequence=3072,
      bank_hash=digest(net.clock+b''.join(net.bands)))
def compared(c):
    assert c==NUMS*2;return c
def witnessed(mem,fn,items,weights,alter):
    """External ticket preserves exact identity across both physical selections.
    Approval is a mock on the synthetic task; it does not unlock any real application.
    """
    report=[[] for _ in FILES];accepted=refused=0
    for target,sequence in cases():
        mem.reset()
        mem.operate(0,1,target if alter!='long' else 1+target%16)
        elapsed=0
        for at,cell in enumerate(sequence):
            tick=(2,14,24,32)[at];dt=(9,5,5,16)[at]
            ticket=16*(target-1)+cell-1
            mem.operate(tick-elapsed,0,cell if alter!='short'else 1+cell%16)
            mem.operate(1,at%2,(cell+6)%16+1,True)
            out=mem.operate(dt-1);elapsed=tick+dt
            if alter=='both':ticket=(ticket+1)%256
            src_id=16*(out[2]-1)+out[0]-1
            candidate=route(fn,out,src_id==ticket,items,weights)
            if candidate is None:refused+=1;continue
            n,fmt,team,boxes,factor,cards=candidate
            if (team*4+fmt)*16+n-1!=ticket:raise ArithmeticError('read mismatch')
            report[fmt].append([f'P{n:02}',DESK[team],str(boxes),str(factor),str(cards)])
            accepted+=1
    return report,dict(accepted=accepted,refused=refused)
def verify(file):
    return json.loads(subprocess.check_output([sys.executable,'-I','-B',str(ROOT/'document_verify.py'),str(file)]))
def run(dep):
    with tempfile.TemporaryDirectory(dir=ROOT)as tmp:
        root=Path(tmp);identity,ops=engine(root,dep)
        start=time.perf_counter_ns();net=Native(maps(1024),ops)
        init_us=(time.perf_counter_ns()-start)//1000
        proof=audit(net);items=data(root);f=ops['route']
        checks={};receipts=[];empty=blanks();file=root/'private.sqlite';init(file,empty)
        old=read(file);receipts.append(verify(file));bank=patch(PRIOR,'Azure',5,60,True)
        for fault in ('short','long','both'):
            output,counts=witnessed(net,f,items,bank,fault)
            assert not any(output)and counts['refused']==64 and read(file)==old
            checks[fault]=counts
        history=[]
        for w in [PRIOR,bank]:
            rows,counts=witnessed(net,f,items,w,'ok')
            assert counts['accepted']==64
            g,parent,_,_=read(file)
            history.append((render(empty,rows),w))
            commit(file,g,parent,history[-1][0],w,True)
            receipts.append(verify(file))
        for contents,w in (history[0],(empty,PRIOR)):
            g,parent,_,_=read(file);commit(file,g,parent,contents,w,True)
            receipts.append(verify(file))
        assert [s.get('hits')for s in receipts]==[None,48,64,48,None]
        assert receipts[-1]['blob']==receipts[0]['blob']
        legacy=Dual(maps(1024),ops['dual'])
        methods=[legacy,net]
        timings=[[],[]]
        for j in range(14):
            for i in [j%2,1-j%2]:
                a=time.perf_counter_ns();out,n=infer(methods[i],f,items,bank)
                timings[i].append((time.perf_counter_ns()-a)//1000)
                assert out==rows
        return dict(identity=identity,numbers=proof,build_inverse_us=init_us,receipts=receipts,slot_negative=checks,
          controls=dict(witness_bits=8,legacy_host_us=statistics.median(timings[0]),native_us=statistics.median(timings[1]),repeated=14))
if __name__=='__main__':print(json.dumps(run(sys.argv[1]),sort_keys=True))

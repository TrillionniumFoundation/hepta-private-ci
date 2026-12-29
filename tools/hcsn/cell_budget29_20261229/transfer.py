"""Fixed transfer test. Produce real bit-plane payloads after owner admission."""
import base64,csv,ctypes,itertools,json,lzma,math,os,resource,sys,time
from pathlib import Path
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import importlib.util
from datetime import datetime,timedelta
from functools import lru_cache

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from audit import check,read,blob,sha,digest,ledger,ELF,remaining,carry,profiles
OWNER=[{"path":"__init__.py","bytes":66,"sha256":"6a632200d5a1c28cb0e73950533dbda12c45536ed20a18fca5f95726e8425e96"},{"path":"budget_types.py","bytes":3035,"sha256":"4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc"},{"path":"shared_budget.py","bytes":12752,"sha256":"1790bc3823c742271185bf0277940d4b0d97d0e95173771143d63ea35e24a9bb"}]
SOURCES=((11979363,'2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d'),
         (11959627,'e7601453ceb2f346d6d721480d74438422705ce5ac5c504c1addfac540dff413'))
KSET=(1,3,5,8,12,17,24,31)
DOMAINS=('T','RH_')
ARMS=('wait','early','saved','uniform','balanced','calibrated')
ROWS=8192
BLOCK=ROWS//8
MIX=(407,593)
def code(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj
    spec.loader.exec_module(obj)
    return obj
def verify():
    lock=read(HERE/'FREEZE.json')
    for item,h in lock['sha256'].items():
        check('/' not in item and sha(blob(HERE/item))==h,'trial sources')
    return sha(blob(HERE/'FREEZE.json'))
def setup(v,cell,out):
    for x in OWNER:
        check(sha(blob(v/x['path']))==x['sha256'],'owner source')
    code(v/'__init__.py','budget_owner')
    bt=code(v/'budget_types.py','budget_owner.budget_types')
    owner=code(v/'shared_budget.py','budget_owner.shared_budget')
    catalog=read(cell/'research/hcsn_cell_u32_hia_20261229/SOURCES.json')
    for k,x in catalog['compiler']['files'].items():
        spec=importlib.util.find_spec(k[:-3].replace('/','.'))
        check(sha(Path(spec.origin).read_bytes())==x['sha256'],'compiler')
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_core
    raw=blob(cell/'experiments/multimodal_output_portfolio/hia_budget_guard_20261229/budget_guard.hia')
    check(sha(raw)=='f9dbaff15d13782ca18761edc581920355f1962ba8c1bec92d3b2f0fcffa4558','assembly')
    path=out/'guard.so'
    build=build_core(assemble_program(raw),path,backend='native',kind='shared')
    check(build['ok'] and build['artifact_sha256']==sha(blob(path))==ELF and
          build['implementation_sha256']=='d9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437','guard')
    lib=ctypes.CDLL(str(path))
    fn=lib.remaining
    fn.argtypes=[ctypes.c_uint32]*5
    fn.restype=ctypes.c_uint32
    def guard(k,x):
        expect=remaining([k,*x])
        actual=fn(k,*x)
        check(actual==expect,'ABI return')
        return actual
    old=cell/'tools/hcsn/cell_u32_hia_20261229/interval.py'
    check(sha(blob(old))=='047558ec8c2e09e9b0ce0fdbe2e7eefb7484d5fdc48b0ba90826c869ff2754be','solver')
    return (bt,owner.BudgetOwner.create(out/'owner.sqlite')),guard,code(old,'cell_interval')
def inv(q):
    lo,hi=-20.,20.
    for _ in range(80):
        u=(lo+hi)/2
        if 1.2*u+.075*math.log(math.cosh(u))<q:lo=u
        else:hi=u
    return (lo+hi)/2
def value(ctx,k,rows):
    b,d,c=ctx
    a=51*b/160
    def payoff(x,l):
        v=[math.expm1(-a*i/k)/math.expm1(-a) for i in x]
        return -sum((u-(i==l))**2 for i,u in enumerate(v))
    x=rows[0]
    marked=[]
    for t,y in enumerate(rows[1:]):
        u=[p+q for p,q in zip(x,y,strict=True)]
        marked.extend([(d/4,payoff(x,t)),((1-d)/4,inv(payoff(u,t)-b*c*sum(y)/k))])
    mean=sum(p*v for p,v in marked)
    var=sum(p*(v-mean)**2 for p,v in marked)
    return inv(mean-b*c*sum(x)/k-.15*(math.sqrt(1+2*var)-1))
def redo(u,subset,solver,guard):
    cases=read(u/'inputs/HIA_WORKLOAD.json')['cases']
    plans=read(u/'inputs/HIA_CASE_MAP.json')
    out=[]
    for i,record in enumerate(plans):
        original=[c['arguments'][1:] for c in cases[5*i:5*i+5]]
        k=record['units']
        ctx=subset[i//4]
        s=solver.solve(ctx,k,digits=48,exhaustive=k<=64)
        check(float(s['upper_regret'])<1e-34 and s['evaluated_totals']<=248 and s['target_calls']<=65,'interval')
        updated=[list(s['early'])]+[[int(j==l)*v for l in range(4)] for j,v in enumerate(s['add_target'])]
        costs=[]
        for x in (original,updated):
            left=guard(k,x[0])
            costs.append([left]+[guard(left,r) for r in x[1:]])
        check(costs[0]==[record['early_returned_carry'],*record['late_returned']],'reference')
        a,b=[value(ctx,k,v) for v in (original,updated)]
        check(abs(float(s['lower'])-b)<1e-11,'independent value')
        out.append(dict(i=i,k=k,policy=record['policy_index'],actions=updated,balances=costs,
                        previous=a,new=b,change=b-a,regret_bound=s['upper_regret']))
    return out
def inspect_data(folder):
    found=[]
    for i,(n,h) in enumerate(SOURCES):
        p=folder/(str(i)+'.csv')
        check(p.resolve()==p and p.is_file() and p.stat().st_size==n,'input length')
        b=p.read_bytes()
        check(sha(b)==h,'input')
        found.append(b.replace(b'\r',b''))
    check(found[0]==found[1],'mirror')
    lines=found[0].splitlines()
    fields=next(csv.reader([lines[0].decode('utf-8-sig')]))
    check(len(lines)==19736 and len(set(fields))==len(fields) and fields[0]=='date','header')
    return fields,lines[1:]
def packet(source,domain,lo):
    fields,lines=source
    cols=[fields.index(domain+str(t)) for t in range(3,7)]
    result=[bytearray() for _ in cols]
    before=None
    for line in lines[lo:lo+ROWS]:
        r=next(csv.reader([line.decode('ascii')],strict=True))
        stamp=datetime.fromisoformat(r[0])
        if before is not None:check(stamp-before==timedelta(minutes=10),'cadence')
        before=stamp
        for a,j in zip(result,cols,strict=True):
            a.append(min(255,max(0,round(float(r[j])*255/(40 if domain=='T' else 100)))))
    check(all(len(q)==ROWS for q in result),'row count')
    return tuple(bytes(q) for q in result)
def twice(v,n):
    return 2*((v>>(8-n))<<(8-n))+(1<<(8-n))-1
def losses(packet):
    return [[sum((2*v-twice(v,n))**2 for v in row) for n in range(9)] for row in packet]
def reserve(k,cost,balanced):
    # Exhaust every feasible early vector; each branch minimizes its own
    # suffix cost, including the option to keep the paid prefix unchanged.
    @lru_cache(None)
    def late(i,x,left):
        return min((cost[i][x+j],j) for j in range(min(left,8-x)+1))
    def eval_x(x):
        m=sum(x)
        return (sum(407*cost[i][a]+593*late(i,a,k-m)[0] for i,a in enumerate(x)),m,x)
    if balanced:
        xs=[tuple((m+3-i)//4 for i in range(4)) for m in range(k+1)]
    else:xs=(x for x in itertools.product(range(9),repeat=4) if sum(x)<=k)
    score,m,x=min(map(eval_x,xs))
    return x,[[late(i,a,z)[1] for z in range(k+1)] for i,a in enumerate(x)]
def decide(k,row,costs):
    q=row['solution']
    x=tuple(min(8,t) for t in q['early'])
    def table(xs,limit):
        return xs,[[min(n,8-t,max(0,limit-t)) for n in range(k+1)] for t in xs]
    return dict(wait=table((0,0,0,0),8),
                early=table(tuple((k+3-i)//4 for i in range(4)),8),
                saved=table(x,q['target']),
                uniform=reserve(k,[[(4**(8-n)-1)//3 for n in range(9)]]*4,False),
                balanced=reserve(k,costs,True),
                calibrated=reserve(k,costs,False))
def send(row,begin,end):
    # Each transmitted byte packs one bit from each of 8 original observations.
    n=len(row)
    mask=int.from_bytes(b'\x01'*n,'little')
    src=int.from_bytes(row,'little')
    out=[]
    for shift in range(begin,end):
        v=(src>>(7-shift))&mask
        packed=v
        for j in range(1,8):
            packed|=v>>(7*j)
        out.append(packed.to_bytes(n,'little')[::8])
    return b''.join(out)
LOOKUP=[bytes((i>>j)&1 for j in range(8)) for i in range(256)]
def receive(raw):
    check(len(raw)%BLOCK==0 and len(raw)<=BLOCK*8,'wire size')
    n=len(raw)//BLOCK
    answer=0
    for j in range(n):
        plane=b''.join(LOOKUP[c] for c in raw[j*BLOCK:j*BLOCK+BLOCK])
        answer|=int.from_bytes(plane,'little')<<(7-j)
    return answer.to_bytes(ROWS,'little')
def test_wire():
    row=bytes(range(256))*(ROWS//256)
    for n in range(9):
        raw=send(row,0,n)
        check(len(raw)==BLOCK*n and receive(raw)==bytes((v>>(8-n))<<(8-n) for v in row),'wire')
        for split in range(n+1):
            check(send(row,0,split)+send(row,split,n)==raw,'split')
def episode(owner,guard,idx,arm,k,plan,domain,branch,stream,support):
    bt,bank=owner
    x,decision=plan
    check(len(x)==4 and sum(x)<=k and min(x)>=0 and max(x)<=8,'early schedule')
    key='e'+str(idx)
    objective=digest(['reconstruction',domain,k,MIX])
    bank.create_run(key,bt.Cost(events=k,output_bytes=k*BLOCK),objective,maximum_operations=2)
    binding=bt.Binding(digest([arm,plan]),objective,bt.action_set_digest(['emit']),support,digest([BLOCK,ROWS,'planes']))
    p,q=[bank.register(key,part,binding,digest([part,k]),['emit']) for part in ('first','second')]
    def emit(handle,op,starts,counts):
        amount=sum(counts)
        bill=bt.Cost(events=amount,output_bytes=amount*BLOCK)
        ticket=bank.admit(handle,op,'emit',bill)
        try:
            payload=[send(channel,s,s+n) if n else b'' for channel,s,n in zip(stream,starts,counts,strict=True)]
            check(sum(map(len,payload))==ticket.cost.output_bytes and sum(counts)==ticket.cost.events,'payload')
        except Exception:
            bank.complete(ticket,digest('failed'),'failed')
            raise
        bank.complete(ticket,digest([sha(b) for b in payload]),'stopped')
        return payload
    # Neither role consults the revealed target before this payload and balance.
    first=emit(p,'early',[0]*4,x)
    paid=tuple(len(t)//BLOCK for t in first)
    available=guard(k,paid)
    check(bank.inspect(key)['run']['remaining']==asdict(bt.Cost(events=available,output_bytes=available*BLOCK)),'early owner')
    y=[0]*4
    limited=False
    if branch<4:
        y[branch]=decision[branch][available]
        limited=y[branch]<decision[branch][k]
    second=emit(q,'after',paid,y)
    balance=guard(available,[len(t)//BLOCK for t in second])
    receipts=bank.inspect(key)
    summary_sha=digest(receipts)
    offset=receipts['events'][0]['sequence']-1
    for event in receipts['events']:event['sequence']-=offset
    reconstructed=ledger(receipts)
    check(reconstructed['operations']==2 and reconstructed['outcomes']['stopped']==2 and
          reconstructed['remaining']==asdict(bt.Cost(events=balance,output_bytes=balance*BLOCK)),'owner')
    error=0
    for i in range(4) if branch==4 else (branch,):
        wire=first[i]+second[i]
        decoded=receive(wire)
        n=len(wire)//BLOCK
        delta=(1<<(8-n))-1
        error+=sum((2*(a-b)-delta)**2 for a,b in zip(stream[i],decoded,strict=True))
    return [available,balance,y,error,limited,summary_sha,digest([sha(t) for t in first])]
def trial(owner,guard,source,cell,out):
    saved=read(cell/'U32_HIA_RECEIPT.json')
    rows=json.loads(lzma.decompress(base64.b85decode(saved['rows_b85'])))
    fixed={r['k']:r for r in rows if r['i']==57}
    check(sorted(fixed)==list(KSET),'saved budgets')
    arms={}
    for domain in DOMAINS:
        # All plans frozen while only the calibration partition is parsed.
        costs=losses(packet(source,domain,0))
        arms[domain]=[decide(k,fixed[k],costs) for k in KSET]
    sealed=json.dumps(arms,sort_keys=True,separators=(',',':')).encode()
    with (out/'actions.json').open('xb') as f:f.write(sealed)
    episodes=[]
    scores={}
    signals=0
    for domain in DOMAINS:
        stream=packet(source,domain,len(source[1])-ROWS)
        support=digest([sha(b) for b in stream])
        scores[domain]={}
        oracle=losses(stream)
        for k,plans in zip(KSET,arms[domain],strict=True):
            results={}
            for name in ARMS:
                x,f=plans[name]
                record=[]
                for j in range(5):
                    row=episode(owner,guard,len(episodes)*5+j,name,k,(x,f),domain,j,stream,support)
                    record.append(row)
                    signals+=int(row[4])
                    expect=sum(oracle[i][x[i]+row[2][i]] for i in (range(4) if j==4 else (j,)))
                    check(row[3]==expect,'independent distortion')
                check(len({r[6] for r in record})==1 and len({r[0] for r in record})==1,'pre-reveal invariance')
                total=407*record[4][3]+593*sum(r[3] for r in record[:4])
                results[name]=total
                episodes.append([domain,k,name,list(x),record])
            scores[domain][k]=results
    check(blob(out/'actions.json')==sealed and len(episodes)==96,'workload count')
    outcome={}
    for task,by in scores.items():
        outcome[task]={}
        for arm in ARMS:
            diff=[d[arm]-d['calibrated'] for d in by.values()]
            outcome[task][arm]=dict(better=sum(x<0 for x in diff),tied=diff.count(0),
                                    worse=sum(x>0 for x in diff),signed_total=sum(diff))
    return dict(plans_sha256=sha(sealed),scores=scores,observations=episodes,relative_to_calibrated=outcome,
                guard_limited=signals,denominator=4*1000*4*ROWS,trajectories=480,abi_calls=960,owner_tickets=960)
def main(u,v,cell,data,out):
    start=time.monotonic()
    os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    token=verify()
    check(not out.exists() and not out.is_symlink() and out.resolve()==out,'exclusive run')
    out.mkdir(mode=0o700)
    check(carry(u)['native_returns']==200,'prior')
    subset=profiles(cell,HERE/'CONTEXT_PROTOCOL.json')['source_subset']
    owner,guard,solver=setup(v,cell,out)
    original=redo(u,subset,solver,guard)
    test_wire()
    quality=trial(owner,guard,inspect_data(data),cell,out)
    check(verify()==token,'source drift')
    result=dict(schema='cell-budget-transfer.v1',frozen=token,elf=ELF,integer_comparison=original,
              abi_calls_recompute=200,transfer=quality,seconds=time.monotonic()-start,
              peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              training_steps=0,macs=0,neural_calls=0,new_agentd_runs=0,qualification=False)
    b=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    with (out/'RECEIPT.json').open('xb') as f:f.write(b)
    print(json.dumps(dict(sha256=sha(b),bytes=len(b),seconds=result['seconds'],peak_kib=result['peak_kib'])))
if __name__=='__main__':
    main(*(Path(p).absolute() for p in sys.argv[1:]))

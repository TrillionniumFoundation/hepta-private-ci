"""Independent review. No solver, generator, HIA imports or adapter executions."""
from pathlib import Path
from hashlib import sha256
from itertools import product
from collections import Counter
import base64,csv,json,lzma,math,sqlite3,sys

K=(1,3,5,8,12,17,24,31)
ARMS=('wait','early','saved','uniform','balanced','calibrated')
TASKS=('T','RH_')
HIA='e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d'
def check(q,s):
    if not q:raise ValueError(s)
def sha(b):return sha256(b).hexdigest()
def wire(o):return json.dumps(o,separators=(',',':'),sort_keys=True).encode()
def token(o):return sha(wire(o))
def load(p):return json.loads(p.read_bytes())
def utility(profile,k,rows):
    b,d,p=profile
    cost=b*p/k
    def inv(x):
        z=x
        for i in range(12):
            z-=(1.2*z+.075*math.log(math.cosh(z))-x)/(1.2+.075*math.tanh(z))
        return z
    def g(n):return (1-math.exp(-.31875*b*n/k))/(1-math.exp(-.31875*b))
    def score(vec,j):
        return 2*g(vec[j])-1-sum(g(a)**2 for a in vec)
    first=rows[0]
    values=[]
    for j in range(4):
        extra=rows[j+1]
        end=[a+q for a,q in zip(first,extra,strict=True)]
        values.extend([(score(first,j),d/4),(inv(score(end,j)-cost*sum(extra)),(1-d)/4)])
    mean=sum(a*q for a,q in values)
    sigma=sum(a*a*q for a,q in values)-mean**2
    return inv(mean-cost*sum(first)-.3*sigma/(1+math.sqrt(1+2*sigma)))
def integer(source,rows):
    grid=((.25,.2,0),(.25,.2,1),(1.125,.6,.24),(2,.8,0),(2,.8,1))
    cases=load(source/'inputs/HIA_WORKLOAD.json')['cases']
    caseset=load(source/'inputs/HIA_CASE_MAP.json')
    change={}
    for i,(old,r) in enumerate(zip(caseset,rows,strict=True)):
        k=old['units']
        check(r['i']==i and k==r['k'] and r['policy']==old['policy_index'],'policy')
        plans=[[c['arguments'][1:] for c in cases[5*i:5*i+5]],r['actions']]
        s=[]
        for plan,cost in zip(plans,r['balances'],strict=True):
            check(len(plan)==5 and all(len(row)==4 and all(type(a) is int and 0<=a<=k for a in row) for row in plan),'action')
            carry=k-sum(plan[0])
            check(cost==[carry,*[carry-sum(q) for q in plan[1:]]] and min(cost)>=0,'HIA balance')
            s.append(utility(grid[i//4],k,plan))
        err=s[1]-s[0]
        check(abs(s[0]-r['previous'])<1e-11 and abs(s[1]-r['new'])<1e-11 and
              abs(err-r['change'])<1e-11 and float(r['regret_bound'])<1e-34,'utility')
        change.setdefault(str(k),[]).append(err)
    check(len(rows)==20,'20 plans')
    by={k:dict(reference_count=len(d),strict=sum(x>1e-11 for x in d),worse=sum(x<-1e-11 for x in d),
               changed_utility=sum(d),delta=d) for k,d in change.items()}
    return dict(budgets=by,passes_fixed_rule=all(r['worse']==0 for r in by.values())
                                  and sum(r['strict']>0 for r in by.values())>=2)
def packets(csvdir):
    p=(csvdir/'0.csv').read_bytes()
    q=(csvdir/'1.csv').read_bytes()
    check(sha(p)=='2820bf712ad0275cb18b85a05250926100d8e65ebb9f4d2d016ca91ea152a25d' and
          sha(q)=='e7601453ceb2f346d6d721480d74438422705ce5ac5c504c1addfac540dff413' and
          p.replace(b'\r',b'')==q.replace(b'\r',b''),'data')
    table=list(csv.reader(p.decode('utf-8-sig').splitlines()))
    check(len(table)==19736,'UCI rows')
    def four(task,rows):
        cols=[table[0].index(task+str(i)) for i in (3,4,5,6)]
        cap=40 if task=='T' else 100
        return [bytes(min(255,max(0,round(float(row[j])*255/cap))) for row in rows) for j in cols]
    return {t:(four(t,table[1:8193]),four(t,table[-8192:])) for t in TASKS}
def planes(row):
    # Straight grouping by eight adjacent observations, LSB first within each packet byte.
    parts=[]
    for bit in reversed(range(8)):
        parts.append(bytes(sum(((row[i+j]>>bit)&1)<<j for j in range(8)) for i in range(0,8192,8)))
    return parts
def costs(data):
    out=[]
    for row in data:
        c=Counter(row)
        out.append([sum((2*(x%width)+1-width)**2*n for x,n in c.items())
                    for width in [256,128,64,32,16,8,4,2,1]])
    return out
def optimal(losses,k,balanced=False):
    # Enumerate total m; a four-stage integer DP minimizes additive losses.
    best=None
    for m in range(k+1):
        tables=[[(407*losses[i][a]+593*min(losses[i][a:a+1+k-m])) for a in range(9)] for i in range(4)]
        dp={0:(0,[])}
        for i in range(4):
            nxt={}
            for count,(value,pref) in dp.items():
                for a in ([m//4+int(i<m%4)] if balanced else range(9)):
                    if count+a>m:continue
                    new=(value+tables[i][a],pref+[a])
                    if count+a not in nxt or nxt[count+a]>new:nxt[count+a]=new
            dp=nxt
        value,pref=dp[m]
        if best is None or (value,m,pref)<best:best=value,m,pref
    x=best[2]
    actions=[[min(range(min(h,8-x[i])+1),key=lambda j:losses[i][x[i]+j]) for h in range(k+1)] for i in range(4)]
    return [x,actions]
def actionbook(calibration,k,row):
    def fixed(x,n=8):
        suffix=[[min(max(0,min(8,n)-a),i) for i in range(k+1)] for a in x]
        return [x,suffix]
    saved=row['solution']
    uniform=costs([bytes(range(256))]*4)
    return dict(wait=fixed([0]*4),early=fixed([k//4+int(i<k%4) for i in range(4)]),
                saved=fixed([min(8,t) for t in saved['early']],saved['target']),
                uniform=optimal(uniform,k),calibrated=optimal(calibration,k),
                balanced=optimal(calibration,k,True))
def axes(n):
    return dict(events=n,output_bytes=n*1024,dense_macs=0,neural_calls=0)
class Log:
    def __init__(self,path):
        check(path.resolve()==path and path.is_file(),'owner path')
        self.conn=sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)
        self.conn.row_factory=sqlite3.Row
        self.layers=0
        for table,count in (('runs',480),('processes',960),('operations',960),('events',3360)):
            check(self.conn.execute('SELECT count(*) FROM '+table).fetchone()[0]==count,'DB inventory')
    def row(self,index,k,x,y,streams,task,arm,plan,signal,expected):
        run_id='e'+str(index)
        def table(name,order,fields):
            sql='SELECT * FROM '+name+' WHERE run_id=? ORDER BY '+order
            rows=[dict(t) for t in self.conn.execute(sql,(run_id,))]
            for r in rows:
                for k in fields:r[k]=json.loads(r[k])
            return rows
        [run]=table('runs','run_id',['initial','remaining'])
        processes=table('processes','process_id',['binding','actions'])
        operations=table('operations','operation_id',['ticket'])
        events=table('events','sequence',['payload'])
        check(token(dict(run=run,processes=processes,operations=operations,events=events))==expected,'inspected state')
        obj=token(['reconstruction',task,k,[407,593]])
        check(run['objective']==obj and run['used_operations']==run['maximum_operations']==2
              and run['initial']==axes(k) and run['remaining']==axes(k-sum(x)-sum(y)),'run')
        check([e['kind'] for e in events]==['create_run','register','register','admit','complete','admit','complete']
              and [e['sequence'] for e in events]==list(range(7*index+1,7*index+8)),'events chronology')
        for i,(proc,op) in enumerate(zip(processes,operations[::-1],strict=True)):
            key=('early','after')[i]
            name=('first','second')[i]
            check(proc['process_id']==op['process_id']==name and proc['status']==op['outcome']=='stopped'
                  and proc['revision']==1 and proc['epoch']==0 and proc['pending_operation'] is None,'terminal state')
            check(proc['binding']==dict(model_generation=token([arm,plan]),objective_digest=obj,
                legal_actions_digest=token(['emit']),support_digest=signal,
                resource_profile_digest=token([1024,8192,'planes'])),'binding')
            receipt=op['ticket']
            count=sum((x,y)[i])
            check(receipt==dict(action='emit',operation_id=key,cost=axes(count),
                frontier=dict(run_id=run_id,process_id=name,revision=1,epoch=0,state_digest=token([name,k])))
                and op['operation_id']==key and events[3+2*i]['payload']==receipt,'admission')
            self.layers+=count
            starts=([0]*4,x)[i]
            payload=[b''.join(planes[begin:begin+n]) for planes,begin,n in zip(streams,starts,(x,y)[i],strict=True)]
            check(sum(map(len,payload))==1024*count and token(list(map(sha,payload)))==proc['state_digest']
                  ==op['result_digest']==events[4+2*i]['payload']['frontier']['state_digest'],'encoded payload')
def main(folder,source,cell,csvdir,archive=None):
    h=load(folder/'RECEIPT.json')
    check(h['frozen']=='f07bce40c3d6eb2e9c4fd2a5ddb013a3c2a7846f795dc5e7e333b846ed2a2182' and
          h['elf']==HIA and h['abi_calls_recompute']==200 and h['qualification'] is False,'freeze')
    review=integer(source,h['integer_comparison'])
    t=h['transfer']
    check(t['owner_tickets']==t['abi_calls']==960 and t['trajectories']==480 and t['denominator']==131072000,'resources')
    book=load(folder/'actions.json')
    check(token(book)==t['plans_sha256'],'actions')
    prior=cell/'U32_HIA_RECEIPT.json'
    check(sha(prior.read_bytes())=='689a24f3874d4266251e7102f40fb6e592d72f229e72d4987e24143d54b4c53c','old plans')
    saved={r['k']:r for r in json.loads(lzma.decompress(base64.b85decode(load(prior)['rows_b85']))) if r['i']==57}
    check(sorted(saved)==list(K),'old rows')
    data=packets(csvdir)
    db=None
    if archive is not None:
        check(sha((archive/'guard.so').read_bytes())==HIA,'native guard')
        db=Log(archive/'owner.sqlite')
    signal_count=0
    totals={}
    index=0
    traffic={k:0 for k in ARMS}
    for task in TASKS:
        learn,hold=data[task]
        support=token(list(map(sha,hold)))
        frames=[planes(z) for z in hold]
        oracle=costs(hold)
        totals[task]={}
        for m,k in enumerate(K):
            check(actionbook(costs(learn),k,saved[k])==book[task][m],'independent DP')
            scores={}
            for a in ARMS:
                plan=book[task][m][a]
                x,f=plan
                task0,k0,a0,x0,path=t['observations'][index]
                check([task0,k0,a0,x0]==[task,k,a,x] and len(path)==5,'coverage')
                first=[b''.join(z[:n]) for z,n in zip(frames,x,strict=True)]
                pre=token(list(map(sha,first)))
                score=0
                for j,(remaining,balance,delta,error,clipped,receipt,front) in enumerate(path):
                    check(remaining==k-sum(x) and front==pre,'prefix')
                    y=[0]*4
                    if j<4:y[j]=f[j][remaining]
                    reduced=j<4 and y[j]<f[j][k]
                    check(delta==y and clipped is reduced and balance==remaining-sum(y)>=0,'carry')
                    signal_count+=reduced
                    traffic[a]+=(k-balance)*1024
                    loss=sum(oracle[i][x[i]+y[i]] for i in (range(4) if j==4 else [j]))
                    check(loss==error,'distortion')
                    score+=loss*(407 if j==4 else 593)
                    if db:db.row(index*5+j,k,x,y,frames,task,a,plan,support,receipt)
                scores[a]=score
                index+=1
            check(scores==t['scores'][task][str(k)],'score totals')
            totals[task][str(k)]=scores
    check(len(t['observations'])==index==96 and signal_count==t['guard_limited'],'coverage')
    if db:
        check(db.layers*1024==sum(traffic.values()),'aggregate bytes')
        db.conn.close()
    comparisons={}
    for name in ['saved','calibrated']:
        rows={}
        for rival in ARMS:
            if name==rival:continue
            change={}
            for task in TASKS:
                d=[row[rival]-row[name] for row in totals[task].values()]
                change[task]=dict(wins=sum(z>0 for z in d),ties=d.count(0),losses=sum(z<0 for z in d),
                                  summed_drop=sum(d),mean_mse_drop=sum(d)/(len(K)*t['denominator']),
                                  by_budget=d)
            passes=all(v['wins']>=2 and v['summed_drop']>0 for v in change.values())
            rows[rival]=dict(change=change,passes_fixed_rule=passes)
        comparisons[name]=rows
    return dict(qualified=False,scope='UCI 374 quantized reconstruction',receipt_sha256=sha((folder/'RECEIPT.json').read_bytes()),
               controller=review,budgets=K,encoded_bytes=traffic,limiting_reveals=signal_count,
               all_integer_scores=totals,denominator=t['denominator'],comparisons=comparisons,
               archived_tickets_verified=960 if db else 0,expected_runs=480,new_workloads=0)
if __name__=='__main__':
    print(json.dumps(main(*[Path(x).absolute() for x in sys.argv[1:]]),sort_keys=True,indent=2))

"""Seven-coordinate interval-gated updates; graph evaluation is explicit.

This module does not import the graph, an old inverse solver, or a numerical
library. The actual binding establishes the fixed graph's contraction bound.
"""
from fractions import Fraction as F
import hashlib,json,time,sys

N=7;RHO=F(1,100000);Q=F(3,10);EPS=F(1,10**14)
BITS=48;B=7;TAU=6;L=B+TAU;MAX_EVENTS=130;MAX_OBSERVATIONS=141
ROOT_TOL=F(1,10**10);E0=F(1,140000)
class Rejected(ValueError):pass
def need(ok,message):
    if not ok:raise Rejected(message)
def encode(x):
    if type(x)is F:return [str(x.numerator),str(x.denominator)]
    if type(x)in (list,tuple):return [encode(v)for v in x]
    if type(x)is dict:return {k:encode(v)for k,v in x.items()}
    return x
def canonical(x):return json.dumps(encode(x),sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()

class Arithmetic:
    def __init__(self):self.counts=dict(attempted=0,executed=0,completed=0,number_checks=0,max_bits=0,rounds=0)
    def number(self,x):
        self.counts['number_checks']+=1;need(type(x)is F,'exact rational required')
        bits=max(abs(x.numerator).bit_length(),x.denominator.bit_length())
        self.counts['max_bits']=max(self.counts['max_bits'],bits);need(bits<=8192,'rational bit budget');return x
    def op(self,kind,a,b):
        self.counts['attempted']+=1;need(self.counts['attempted']<=500000,'rational operation budget')
        self.number(a);self.number(b);self.counts['executed']+=1
        if kind=='add':v=a+b
        elif kind=='sub':v=a-b
        elif kind=='mul':v=a*b
        elif kind=='div':v=a/b
        else:raise Rejected('unknown arithmetic rule')
        self.number(v);self.counts['completed']+=1;return v
    def quantize(self,x):
        self.number(x);self.counts['rounds']+=1
        k,r=divmod(x.numerator*(1<<BITS),x.denominator)
        if 2*r>x.denominator or (2*r==x.denominator and k%2):k+=1
        return self.number(F(k,1<<BITS))
def unique(pairs):
    result={}
    for k,v in pairs:need(k not in result,'duplicate JSON field');result[k]=v
    return result
def parse_fraction(x,work):
    need(type(x)is list and len(x)==2 and all(type(v)is str and len(v)<=2500 for v in x),'rational wire')
    v=work.number(F(int(x[0]),int(x[1])));need(encode(v)==x,'canonical rational');return v
def parse_packet(raw,limit):
    need(type(raw)is bytes and len(raw)<=limit,'packet size')
    value=json.loads(raw,object_pairs_hook=unique,parse_constant=lambda s:(_ for _ in ()).throw(Rejected(s)))
    need(canonical(value)==raw,'canonical packet');return value
def validate_query(raw,context,event,owner,history,work):
    p=parse_packet(raw,32768)
    need(type(p)is dict and set(p)=={'schema','context','event','owner','reads'},'query fields')
    need(p['schema']=='hepta.hcsn.async.query.v1' and p['context']==context,'query context')
    need(type(p['event'])is int and p['event']==event and type(p['owner'])is int and p['owner']==owner,'query event owner')
    need(type(p['reads'])is list and len(p['reads'])==N,'complete read vector');x=[]
    for j,r in enumerate(p['reads']):
        need(type(r)is dict and set(r)=={'coordinate','state_index','value'},'read fields')
        s=r['state_index'];need(type(s)is int and max(0,event-TAU)<=s<=event,'bounded read age')
        need(type(r['coordinate'])is int and r['coordinate']==j,'coordinate ownership')
        v=parse_fraction(r['value'],work);need(v==history[s][j] and abs(v)<=RHO,'read history binding');x.append(v)
    return tuple(x)
def residual_row(coefficients,target,observed,work):
    lo=hi=F(0)
    for a,y,(left,right) in zip(coefficients,target,observed):
        lower=work.op('sub',y,right);upper=work.op('sub',y,left)
        x=work.op('mul',a,lower if a>=0 else upper);z=work.op('mul',a,upper if a>=0 else lower)
        lo=work.op('add',lo,x);hi=work.op('add',hi,z)
    need(lo<=hi,'residual enclosure order');return lo,hi
def upper_abs(interval):return max(abs(interval[0]),abs(interval[1]))

def run(matrix,target,oracle,source_context,progress,journal=lambda x:None):
    """One fixed schedule, no retry; caller owns all partial evidence."""
    need(type(progress)is dict and not progress,'fresh progress required')
    work=Arithmetic();started=time.perf_counter();cpu=time.process_time()
    counts=dict(observation_attempts=0,oracle_attempted=0,oracle_returned=0,
                observations_completed=0,events_attempted=0,events_committed=0,
                query_bytes=0,reply_bytes=0,commit_bytes=0)
    history=[tuple(F(0)for _ in range(N))];events=[];observations=[];diagnostics=[]
    progress.update(schema='hepta.hcsn.async.result.v1',status='started',counts=counts,
                    arithmetic=work.counts,history=history,events=events,
                    observations=observations,diagnostics=diagnostics,
                    physical_workers=1,logical_owners=N,physical_network_measured=False)
    def emit_journal(payload):
        primary_active=sys.exc_info()[0] is not None
        try:journal(payload)
        except BaseException as exc:
            progress.setdefault('journal_errors',[]).append(dict(
                kind=payload.get('kind'),error_type=type(exc).__name__,error=str(exc),
                primary_exception_already_active=primary_active))
            if not primary_active:raise
    def deadline():need(time.perf_counter()-started<180,'internal wall budget')
    try:
        need(type(matrix)in(list,tuple)and len(matrix)==N,'matrix rows')
        need(all(type(row)in(list,tuple)and len(row)==N for row in matrix),'matrix columns')
        need(type(target)in(list,tuple)and len(target)==N,'target length')
        for row in matrix:
            for a in row:work.number(a)
        for y in target:work.number(y)
        need(type(source_context)is dict and source_context,'source context')
        profile=dict(schema='hepta.hcsn.async.context.v1',sources=source_context,
                     matrix=matrix,target=target,rho=RHO,q=Q,epsilon=EPS,grid_bits=BITS,
                     B=B,tau=TAU,initial_state=history[0],ownership=list(range(N)),
                     schedule='owner=k%7; stamps[j]=max(0,k-((k+j)%7))',
                     max_events=MAX_EVENTS,max_observations=MAX_OBSERVATIONS,
                     root_tolerance=ROOT_TOL,initial_envelope=E0,internal_wall_seconds=180)
        context=digest(profile);progress.update(context=context,profile=profile)
        initial_packet=canonical(dict(context=context,profile=profile))
        progress['initial_distribution']=dict(per_recipient_bytes=len(initial_packet),
                                               recipients=N,total_bytes=N*len(initial_packet),
                                               sha256=hashlib.sha256(initial_packet).hexdigest())
        def observe(x,purpose):
            deadline();counts['observation_attempts']+=1
            need(counts['observation_attempts']<=MAX_OBSERVATIONS,'observation budget')
            need(type(x)is tuple and len(x)==N and all(type(v)is F and abs(v)<=RHO for v in x),'observer input box')
            rec=dict(index=len(observations),purpose=purpose,input=x,input_digest=digest(x),status='started')
            observations.append(rec)
            t=time.perf_counter();c=time.process_time()
            try:
                emit_journal(dict(kind='observation_started',index=rec['index'],purpose=purpose))
                counts['oracle_attempted']+=1
                values=oracle(x,purpose);counts['oracle_returned']+=1
                need(type(values)in(list,tuple)and len(values)==N,'seven observations required')
                for pair in values:
                    need(type(pair)in(list,tuple)and len(pair)==2,'interval pair')
                    work.number(pair[0]);work.number(pair[1]);need(pair[0]<=pair[1],'interval order')
                packet=canonical(dict(schema='hepta.hcsn.async.reply.v1',context=context,
                    input_digest=rec['input_digest'],observation_index=rec['index'],
                    intervals=[dict(observation=j,bounds=pair)for j,pair in enumerate(values)]))
                counts['reply_bytes']+=len(packet);p=parse_packet(packet,262144)
                need(set(p)=={'schema','context','input_digest','observation_index','intervals'},'reply fields')
                need(p['schema']=='hepta.hcsn.async.reply.v1'and p['context']==context and
                     p['input_digest']==rec['input_digest']and type(p['observation_index'])is int and
                     p['observation_index']==rec['index'],'reply binding')
                need(type(p['intervals'])is list and len(p['intervals'])==N,'reply observation count')
                decoded=[]
                for j,r in enumerate(p['intervals']):
                    need(type(r)is dict and set(r)=={'observation','bounds'}and type(r['observation'])is int and r['observation']==j,'reply observation binding')
                    need(type(r['bounds'])is list and len(r['bounds'])==2,'reply interval shape')
                    pair=tuple(parse_fraction(a,work)for a in r['bounds'])
                    need(pair[0]<=pair[1],'reply interval order');decoded.append(pair)
                counts['observations_completed']+=1
                rec.update(status='completed',intervals=decoded,reply_utf8=packet.decode(),reply_bytes=len(packet))
                return tuple(decoded)
            except BaseException as exc:
                rec.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
            finally:
                rec.update(cpu_seconds=time.process_time()-c,wall_seconds=time.perf_counter()-t)
                emit_journal(dict(kind='observation_finished',index=rec['index'],status=rec['status']))

        initial_values=observe(history[0],'center_admission')
        center_residual=[residual_row(row,target,initial_values,work)for row in matrix]
        center_bound=max(map(upper_abs,center_residual))
        progress['center_admission']=dict(transformed_intervals=center_residual,upper=center_bound)
        need(center_bound<=F(5,10**6),'center admission failed')
        envelope=E0
        for k in range(MAX_EVENTS):
            deadline();counts['events_attempted']+=1;owner=k%N
            stamps=[max(0,k-((k+j)%N))for j in range(N)]
            query=canonical(dict(schema='hepta.hcsn.async.query.v1',context=context,event=k,owner=owner,
                reads=[dict(coordinate=j,state_index=stamps[j],value=history[stamps[j]][j])for j in range(N)]))
            counts['query_bytes']+=len(query)
            event=dict(event=k,owner=owner,stamps=stamps,status='started',query_utf8=query.decode(),query_bytes=len(query),
                       before_digest=digest(history[-1]))
            events.append(event);t=time.perf_counter();c=time.process_time()
            try:
                x=validate_query(query,context,k,owner,history,work)
                observed=observe(x,'coordinate_'+str(k));event['observation_index']=len(observations)-1
                r=residual_row(matrix[owner],target,observed,work)
                interval=(work.op('add',x[owner],r[0]),work.op('add',x[owner],r[1]))
                midpoint=work.op('div',work.op('add',interval[0],interval[1]),F(2))
                stored=work.quantize(midpoint)
                error=max(abs(work.op('sub',stored,interval[0])),abs(work.op('sub',stored,interval[1])))
                event.update(input=x,T_interval=interval,midpoint=midpoint,stored=stored,total_error_upper=error)
                need(error<=EPS,'total coordinate error gate');need(abs(stored)<=RHO,'stored coordinate box')
                state=list(history[-1]);state[owner]=stored;state=tuple(state)
                commit=canonical(dict(schema='hepta.hcsn.async.commit.v1',context=context,event=k,
                    owner=owner,before_digest=event['before_digest'],after_digest=digest(state),stored=stored))
                counts['commit_bytes']+=len(commit)
                history.append(state);counts['events_committed']+=1
                event.update(status='committed',after_digest=digest(state),commit_utf8=commit.decode(),commit_bytes=len(commit))
            except BaseException as exc:
                event.update(status='failed',error_type=type(exc).__name__,error=str(exc));raise
            finally:
                event.update(cpu_seconds=time.process_time()-c,wall_seconds=time.perf_counter()-t)
                emit_journal(dict(kind='event_finished',event=k,status=event['status'],committed=counts['events_committed']))
            if (k+1)%L==0:
                envelope=work.op('add',work.op('mul',Q,envelope),EPS)
                values=observe(history[-1],'epoch_diagnostic_'+str((k+1)//L))
                intervals=[residual_row(row,target,values,work)for row in matrix]
                residual=max(map(upper_abs,intervals))
                posterior=work.op('div',residual,work.op('sub',F(1),Q))
                raw=[(work.op('sub',v[0],y),work.op('sub',v[1],y))for y,v in zip(target,values)]
                diagnostic=dict(epoch=(k+1)//L,committed=k+1,state=history[-1],observation_index=len(observations)-1,
                    raw_observation_residuals=raw,transformed_intervals=intervals,transformed_residual_upper=residual,
                    posterior_root_distance_upper=posterior,apriori_root_distance_upper=envelope,
                    root_tolerance_met=posterior<=ROOT_TOL)
                diagnostics.append(diagnostic)
                if posterior<=ROOT_TOL:
                    progress.update(status='target_reached',root_tolerance_met=True);break
        else:progress.update(status='budget_exhausted',root_tolerance_met=False)
        progress['final_state']=history[-1]
        progress['logical_encoded_bytes']=progress['initial_distribution']['total_bytes']+sum(counts[key]for key in ('query_bytes','reply_bytes','commit_bytes'))
        return progress
    except BaseException as exc:
        progress.update(status='failed',root_tolerance_met=False,error_type=type(exc).__name__,error=str(exc),final_state=history[-1]);raise
    finally:
        progress['body_cost']=dict(cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-started,
                                   scope='core body including oracle and journal; excludes imports, outer binding and final artifacts')

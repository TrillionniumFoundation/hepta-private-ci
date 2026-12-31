"""Exact column-partitioned point oracle; logical messages, no physical network."""
from fractions import Fraction as F
import hashlib
import json
import math
import re

CAPS = {'columns':768, 'workers':8, 'input_lines':8192, 'fraction_bits':8192,
        'arithmetic':5000000, 'rounds':128, 'response_bytes':32768}
ZERO, ONE, TWO = F(0), F(1), F(2)


class LimitError(ValueError):
    pass


class ProtocolError(ValueError):
    pass


class Arithmetic:
    def __init__(self, trace, limits):
        self.trace, self.work = trace, {}
        trace.update(status='preparing', completed=False, work=self.work,
                     queries=[], responses=[], received_responses=[])
        self.caps = dict(CAPS)
        if limits is not None:
            self.need(type(limits) is dict and set(limits)<=set(CAPS), 'unknown cap')
            for k,v in limits.items():
                self.need(type(v) is int and 1<=v<=CAPS[k], 'cap may only decrease')
                self.caps[k]=v
        trace['caps']=dict(self.caps)

    def inc(self, key, amount=1):
        self.work[key]=self.work.get(key,0)+amount

    def need(self, condition, message):
        self.inc('checks_attempted')
        if not condition: raise ProtocolError(message)
        self.inc('checks_completed')

    def check(self, value):
        self.inc('fraction_checks_attempted')
        if type(value) not in (int,F): raise ProtocolError('exact integer/Fraction required')
        q=F(value)
        bits=max(abs(q.numerator).bit_length(),q.denominator.bit_length())
        self.work['max_fraction_bits_observed']=max(bits,self.work.get('max_fraction_bits_observed',0))
        if bits>self.caps['fraction_bits']: raise LimitError('fraction bit cap')
        self.inc('fraction_checks_completed')
        return q

    def op(self, kind, x, y=None):
        self.inc('arithmetic_attempted')
        if self.work['arithmetic_attempted']>self.caps['arithmetic']: raise LimitError('arithmetic cap')
        if kind=='add': z=x+y
        elif kind=='sub': z=x-y
        elif kind=='mul': z=x*y
        elif kind=='div': z=x/y
        elif kind=='ceil': z=F(-(-x.numerator//x.denominator))
        else: raise ValueError('unknown arithmetic')
        z=self.check(z); self.inc('arithmetic_completed'); return z

    def add(self,x,y): return self.op('add',x,y)
    def sub(self,x,y): return self.op('sub',x,y)
    def mul(self,x,y): return self.op('mul',x,y)
    def div(self,x,y): return self.op('div',x,y)
    def sq(self,x): return self.mul(x,x)
    def total(self,items):
        out=ZERO
        for x in items: out=self.add(out,x)
        return out


def operation(name):
    def decorate(method):
        def wrapped(self,*args,**kwargs):
            self.a.inc(name+'_attempted')
            try: result=method(self,*args,**kwargs)
            except BaseException as error:
                self.trace.update(status='failed',completed=False,error_type=type(error).__name__,
                                  error=str(error),failure_stage=name)
                raise
            self.a.inc(name+'_completed')
            return result
        return wrapped
    return decorate


def _dump(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')


def _load(raw, a):
    a.need(type(raw) is bytes, 'message must be bytes')
    a.need(len(raw)<=a.caps['response_bytes'], 'message byte cap')
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise ProtocolError('duplicate JSON key')
            result[key]=value
        return result
    def invalid(_): raise ProtocolError('nonfinite JSON constant')
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
    a.need(type(value) is dict and _dump(value)==raw, 'canonical JSON required')
    return value


def _out(q,a):
    q=a.check(q)
    return {'n':hex(q.numerator),'d':hex(q.denominator)}


def _in(record,a):
    a.need(type(record) is dict and set(record)=={'n','d'}, 'fraction roster')
    ns,ds=record['n'],record['d']
    cap=(a.caps['fraction_bits']+3)//4+3
    a.need(all(type(s) is str and len(s)<=cap and re.fullmatch(r'-?0x[0-9a-f]+',s)
               for s in (ns,ds)), 'bounded hex fraction required')
    n,d=int(ns,16),int(ds,16)
    a.need(d>0 and hex(n)==ns and hex(d)==ds and math.gcd(n,d)==1, 'canonical reduced fraction required')
    return a.check(F(n,d))


class PointOracle:
    """A complete logical replica. Context identity does not establish honesty."""
    def __init__(self,G,columns,ownership,context,*,limits=None,trace=None):
        if trace is not None and (type(trace) is not dict or trace):
            raise ValueError('trace must be an empty ordinary dict')
        self.trace={} if trace is None else trace
        try:
            self.a=Arithmetic(self.trace,limits); a=self.a
            a.need(type(context) is str and re.fullmatch('[0-9a-f]{64}',context) is not None,'context must be 64 lowercase hex')
            self.context=context
            a.need(type(G) in (list,tuple) and len(G)==3 and all(type(r) in (list,tuple) and len(r)==3 for r in G),'Gram shape')
            self.G=tuple(tuple(a.check(x) for x in row) for row in G); g=self.G
            a.need(all(g[i][j]==g[j][i] for i in range(3) for j in range(3)), 'Gram symmetry')
            minors=[g[i][i] for i in range(3)]
            minors += [a.sub(a.mul(g[i][i],g[j][j]),a.sq(g[i][j])) for i,j in ((0,1),(0,2),(1,2))]
            det=a.add(a.sub(a.mul(g[0][0],a.sub(a.mul(g[1][1],g[2][2]),a.mul(g[1][2],g[2][1]))),
                            a.mul(g[0][1],a.sub(a.mul(g[1][0],g[2][2]),a.mul(g[1][2],g[2][0])))),
                      a.mul(g[0][2],a.sub(a.mul(g[1][0],g[2][1]),a.mul(g[1][1],g[2][0]))))
            minors.append(det)
            for minor in minors: a.need(minor>=0,'Gram principal minor is negative')
            a.need(g[2][2]>0,'positive v norm required')
            a.need(type(columns) in (list,tuple) and 1<=len(columns)<=a.caps['columns'],'column cap')
            self.columns=[]; raw_lines=0
            for j,column in enumerate(columns):
                a.inc('columns_prepared_attempted')
                a.need(type(column) in (tuple,list) and len(column)==3,'column roster')
                index,w,lines=column
                a.need(type(index) is int and index==j,'columns must have unique consecutive indices')
                w=a.check(w)
                a.need(type(lines) in (tuple,list),'affine line tuple required')
                raw_lines+=len(lines); self.trace['raw_input_lines_observed']=raw_lines
                if raw_lines>a.caps['input_lines']: raise LimitError('input line cap')
                frozen=[]
                for line in lines:
                    a.inc('input_lines_attempted')
                    a.need(type(line) in (tuple,list) and len(line)==2,'affine shape')
                    frozen.append(tuple(a.check(x) for x in line)); a.inc('input_lines_completed')
                ell=tuple(a.div(a.sub(ZERO,a.mul(w,g[i][2])),g[2][2]) for i in (0,1))
                self.columns.append((j,w,a.sq(w),tuple(frozen)+(ell,)))
                a.inc('columns_prepared_completed')
            self.columns=tuple(self.columns)
            self.c=a.total(column[2] for column in self.columns)
            a.need(self.c>0,'positive sum of squared w required')
            a.need(type(ownership) is dict and 1<=len(ownership)<=a.caps['workers'],'worker cap')
            own={}; seen=set()
            for worker,indices in ownership.items():
                a.need(type(worker) is str and re.fullmatch('[A-Za-z0-9_.-]{1,64}',worker) is not None,'worker identity')
                a.need(type(indices) in (tuple,list) and len(indices)>0,'nonempty worker partition required')
                local=[]
                for j in indices:
                    a.need(type(j) is int and 0<=j<len(self.columns) and j not in seen,'duplicate or invalid column ownership')
                    seen.add(j); local.append(j)
                own[worker]=tuple(sorted(local))
            a.need(seen==set(range(len(self.columns))),'missing column ownership')
            self.ownership={k:own[k] for k in sorted(own)}
            self.trace.update(status='ready',preparation_completed=True)
        except BaseException as error:
            self.trace.update(status='failed',completed=False,error_type=type(error).__name__,error=str(error),failure_stage='preparation')
            raise

    def _header(self,obj,schema,roster):
        a=self.a
        a.need(set(obj)==roster and obj['schema']==schema,'message roster/schema')
        a.need(obj['context']==self.context,'context mismatch')
        a.need(type(obj['round']) is int and 0<=obj['round']<=a.caps['rounds'],'round identity')
        u=_in(obj['u'],a); a.need(ZERO<u<=ONE,'query domain')
        return u,obj['round']

    @operation('query_encode')
    def encode_query(self,u,round_number):
        a=self.a; u=a.check(u)
        a.need(ZERO<u<=ONE and type(round_number) is int and 0<=round_number<=a.caps['rounds'],'query identity')
        raw=_dump({'schema':'hepta.point-query.v1','context':self.context,'round':round_number,'u':_out(u,a)})
        a.need(len(raw)<=a.caps['response_bytes'],'query byte cap')
        return raw

    @operation('query_decode')
    def decode_query(self,raw):
        return self._header(_load(raw,self.a),'hepta.point-query.v1',{'schema','context','round','u'})

    @operation('worker_reply')
    def worker_reply(self,worker,query):
        a=self.a; a.need(worker in self.ownership,'unknown worker')
        u,round_number=self.decode_query(query); g=self.G
        q=a.total((g[0][0],a.mul(TWO,a.mul(u,g[0][1])),a.mul(a.sq(u),g[1][1])))
        d=a.add(g[0][2],a.mul(u,g[1][2])); aq=a.add(g[0][1],a.mul(u,g[1][1]))
        energy,left,right=ZERO,ZERO,ZERO
        for j in self.ownership[worker]:
            a.inc('column_queries_attempted')
            _,w,w2,lines=self.columns[j]
            k,minus,plus=ZERO,ZERO,ZERO
            for alpha,beta in lines:
                a.inc('affine_queries_attempted')
                value=a.add(alpha,a.mul(beta,u))
                if value>k: k,minus,plus=value,beta,beta
                elif value==k: minus,plus=min(minus,beta),max(plus,beta)
                a.inc('affine_queries_completed')
            wd=a.mul(w,d)
            e=a.total((a.mul(w2,q),a.mul(TWO,a.mul(wd,k)),a.mul(g[2][2],a.sq(k))))
            b=a.mul(TWO,a.add(a.mul(w2,aq),a.mul(a.mul(w,g[1][2]),k)))
            t=a.mul(TWO,a.add(wd,a.mul(g[2][2],k)))
            a.need(e>=ZERO and t>=ZERO,'PSD/optimal-kappa invariant')
            energy=a.add(energy,e); left=a.add(left,a.add(b,a.mul(t,minus)))
            if u<ONE: right=a.add(right,a.add(b,a.mul(t,plus)))
            a.inc('column_queries_completed')
        response={'schema':'hepta.point-reply.v1','context':self.context,'round':round_number,
                  'u':_out(u,a),'worker':worker,'energy':_out(energy,a),'left':_out(left,a),
                  'right':None if u==ONE else _out(right,a)}
        raw=_dump(response); a.inc('response_serialized_bytes',len(raw))
        a.need(len(raw)<=a.caps['response_bytes'],'response byte cap')
        a.inc('response_payload_bytes',len(raw))
        self.trace['responses'].append({'worker':worker,'round':round_number,'u':response['u'],
                                       'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        return raw

    @operation('reply_decode')
    def decode_reply(self,raw,query):
        a=self.a
        if type(raw) is bytes:
            a.inc('response_bytes_received',len(raw))
            self.trace['received_responses'].append({'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
        obj=_load(raw,a)
        u,round_number=self._header(obj,'hepta.point-reply.v1',{'schema','context','round','u','worker','energy','left','right'})
        qu,qr=self.decode_query(query)
        a.need((u,round_number)==(qu,qr),'reply query mismatch')
        a.need(type(obj['worker']) is str and obj['worker'] in self.ownership,'unknown reply worker')
        e,left=_in(obj['energy'],a),_in(obj['left'],a)
        if u==ONE:
            a.need(obj['right'] is None,'endpoint right derivative must be null'); right=None
        else:
            right=_in(obj['right'],a); a.need(left<=right,'one-sided derivative order')
        a.need(e>=ZERO,'negative worker energy')
        return obj['worker'],e,left,right

    @operation('aggregate')
    def aggregate(self,query,replies):
        a=self.a; u,_=self.decode_query(query)
        a.need(type(replies) in (tuple,list) and len(replies)==len(self.ownership),'complete response count required')
        values={}
        for raw in replies:
            worker,e,left,right=self.decode_reply(raw,query)
            a.need(worker not in values,'duplicate worker response')
            values[worker]=(e,left,right)
        a.need(set(values)==set(self.ownership),'complete worker identities required')
        reciprocal=a.div(ONE,u)
        head=a.mul(self.c,a.sq(a.sub(reciprocal,ONE)))
        derivative=a.div(a.mul(TWO,a.mul(self.c,a.sub(u,ONE))),a.mul(a.sq(u),u))
        energy=a.add(head,a.total(values[k][0] for k in sorted(values)))
        left=a.add(derivative,a.total(values[k][1] for k in sorted(values)))
        right=None if u==ONE else a.add(derivative,a.total(values[k][2] for k in sorted(values)))
        return {'u':u,'energy':energy,'left':left,'right':right}

    @operation('queries')
    def query(self,u,round_number):
        raw=self.encode_query(u,round_number); a=self.a
        a.inc('logical_query_broadcast_bytes',len(raw)*len(self.ownership))
        self.trace['queries'].append({'round':round_number,'u':_out(u,a),'bytes_per_recipient':len(raw),
             'recipients':len(self.ownership),'sha256':hashlib.sha256(raw).hexdigest()})
        replies=[self.worker_reply(k,raw) for k in self.ownership]
        return self.aggregate(raw,replies)


def _support(point,lo,hi,c,a):
    a.inc('supports_attempted')
    left,right=point['left'],point['right']
    s=left if right is None or left>ZERO else right if right<ZERO else ZERO
    t=a.div(a.sub(ZERO,s),a.mul(TWO,c))
    t=max(a.sub(lo,point['u']),min(a.sub(hi,point['u']),t))
    lower=max(ZERO,a.total((point['energy'],a.mul(s,t),a.mul(c,a.sq(t)))))
    a.inc('supports_completed')
    return lower


def solve(G,columns,ownership,context,*,target_gap=F(1,2**100),max_rounds=96,limits=None,trace=None):
    """Full positive-u, all feasible-kappa ideal bounds; no stored edit construction."""
    oracle=PointOracle(G,columns,ownership,context,limits=limits,trace=trace)
    a,trace=oracle.a,oracle.trace
    trace.update(api='solve',status='running')
    try:
        gap_target=a.check(target_gap)
        a.need(gap_target>=ZERO and type(max_rounds) is int and 0<=max_rounds<=a.caps['rounds'],'solve budget')
        first=oracle.query(ONE,0); upper,best=first['energy'],ONE
        termination='round_budget'; rounds=0; cutoff=None
        if first['left']<=ZERO:
            lower=upper; lo=hi=ONE; termination='endpoint_optimum'
        else:
            n=a.add(ONE,a.op('ceil',a.div(upper,oracle.c)))
            lo=a.div(ONE,a.add(ONE,n)); hi=ONE
            head_cutoff=a.mul(oracle.c,a.sq(n))
            a.need(head_cutoff>upper,'strict head truncation')
            cutoff={'u_min':lo,'N':n,'head_lower':head_cutoff,'f_at_1':upper}
            lower=_support(first,lo,hi,oracle.c,a)
            a.need(lower<=upper,'support exceeds feasible upper')
            if a.sub(upper,lower)<=gap_target: termination='target_gap'
            else:
                for round_number in range(1,max_rounds+1):
                    a.inc('midpoint_rounds_attempted')
                    point=oracle.query(a.div(a.add(lo,hi),TWO),round_number)
                    if point['energy']<upper: upper,best=point['energy'],point['u']
                    if point['left']<=ZERO<=point['right']:
                        lower=upper=point['energy']; best=lo=hi=point['u']; termination='subgradient_optimum'
                    else:
                        if point['right']<ZERO: lo=point['u']
                        else: hi=point['u']
                        lower=max(lower,_support(point,lo,hi,oracle.c,a))
                    a.need(lower<=upper,'global enclosure inconsistent')
                    rounds+=1; a.inc('midpoint_rounds_completed')
                    if termination=='subgradient_optimum': break
                    if a.sub(upper,lower)<=gap_target: termination='target_gap'; break
        gap=a.sub(upper,lower)
        answer={'schema':'hepta.distributed-point-oracle.solve.v1','status':'bounded_all_feasible_kappa_ideal_family',
            'lower':lower,'upper':upper,'gap':gap,'best_u':best,'bracket':(lo,hi),'c':oracle.c,
            'cutoff':cutoff,'full_positive_domain_covered':True,'all_feasible_kappa':True,
            'target_gap':gap_target,'target_gap_met':gap<=gap_target,'termination':termination,
            'midpoint_rounds_completed':rounds,'query_count':a.work.get('queries_completed',0),
            'squared_distance_to_unique_u_minimizer_upper':a.div(gap,oracle.c),
            'endpoint_right_derivative_semantics':'null; only left derivative used',
            'conditional_on_correct_worker_computation':True,'node_honesty_proven':False,
            'initial_distribution_measured':False,'physical_network_measured':False,
            'communication_scope':'logical canonical query payload times recipients plus actual serialized reply payload',
            'model_forwards':0,'NPZ_reads':0,'candidate_constructions':0,'stored_weight_optimality':False,
            'caps':dict(a.caps),'work':dict(a.work)}
        trace.update(status='completed',completed=True)
        return answer
    except BaseException as error:
        trace.update(status='failed',completed=False,error_type=type(error).__name__,error=str(error),failure_stage='solve')
        raise


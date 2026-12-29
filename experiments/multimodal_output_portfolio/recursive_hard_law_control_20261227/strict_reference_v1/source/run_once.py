"""Outward rational verification; no model, encoder or native worker run."""
from fractions import Fraction as F
from pathlib import Path
import hashlib, json, math, resource, struct, sys, time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import rational_intervals as R
from dependencies import action_ce_intervals as A
from dependencies import strict_c0 as C
HERE=Path(__file__).resolve().parent.parent
BASE=HERE.parent/'hepta-private-ci/experiments/multimodal_output_portfolio'
BOX=(F(-7,20),F(1));ETA=F(4)
def exact(x):
    if type(x) is not float or not math.isfinite(x):raise TypeError('Finite binary64 word required')
    return A.decode_binary64_word(struct.pack('>d',x).hex())
def dump(path,value):
    with path.open('x') as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
class Trace:
    def __init__(self,limits):
        self.stream=(HERE/'EVENTS.jsonl').open('xb');self.sha=hashlib.sha256()
        self.bytes=0;self.events=0;self.exp_calls=0;self.log_calls=0;self.c0_calls=0;self.limits=limits
    def emit(self,label,value):
        raw=(json.dumps({'label':label,'value':R.project(value)},sort_keys=True,separators=(',',':'))+'\n').encode()
        self.bytes+=len(raw);self.events+=1
        if self.bytes>self.limits['retained_jsonl_bytes']:raise ValueError('Fixed retention budget')
        self.stream.write(raw);self.stream.flush();self.sha.update(raw)
    def exp_point(self,x):
        self.exp_calls+=1
        if self.exp_calls>self.limits['max_exp_point_calls']:raise ValueError('Fixed exp count')
        y=A.exp_point(x);self.emit('exp_point',{'input':x,'return':y});return y
    def exp(self,x):
        x=R.box(x)
        if x.lo==x.hi:return self.exp_point(x.lo)
        return R.interval(self.exp_point(x.lo).lo,self.exp_point(x.hi).hi)
    def log_point(self,x):
        self.log_calls+=1
        if self.log_calls>self.limits['max_log_point_calls']:raise ValueError('Fixed log count')
        y=A.log_point(x);self.emit('log_point',{'input':x,'return':y});return y
    def log(self,x):
        x=R.box(x)
        if x.lo==x.hi:return self.log_point(x.lo)
        return R.interval(self.log_point(x.lo).lo,self.log_point(x.hi).hi)
    def sigmoid(self,x):return R.reciprocal(R.add(F(1),self.exp(R.neg(x))))
    def c0(self,children,law,label):
        result=[]
        for side in ('lo','hi'):
            request={'weights':tuple(exact(x) for x in law['weights']),
                'increments':tuple(exact(x) for x in law['increments']),
                'coefficients':tuple(exact(x) for x in law['coefficients']),
                'children':tuple(getattr(R.box(x),side) for x in children),'box':BOX}
            self.c0_calls+=1
            if self.c0_calls>self.limits['max_strict_c0_calls']:raise ValueError('Fixed C0 count')
            output=C.forward(request,exp=self.exp_point,emit=lambda name,obj:self.emit(label+'.'+side+'.'+name,obj))
            result.append(output['root_interval'])
        return R.interval(result[0][0],result[1][1])
def abs_interval(x):
    x=R.box(x)
    return R.interval(F() if x.lo<=0<=x.hi else min(abs(x.lo),abs(x.hi)),max(abs(x.lo),abs(x.hi)))
def product_law(bits,marginals):
    result=[]
    for row in bits:
        mass=R.box(F(1))
        for bit,p in zip(row,marginals):mass=R.mul(mass,p if bit else R.sub(F(1),p))
        result.append(mass)
    total=R.total(result)
    assert all(q.lo>0 for q in result) and total.lo<=1<=total.hi
    return tuple(result)
def affine_heads(theta,features,trace):
    return tuple(trace.sigmoid(exact(theta[30+m])+sum((exact(theta[18+3*m+j])*features[j]
                  for j in range(3)),F())) for m in range(4))
def normalized(values):
    raw=tuple(exact(x) for x in values);total=sum(raw,F())
    assert min(raw)>0 and total>0
    law=tuple(q/total for q in raw);assert sum(law,F())==1
    return raw,total,law
def terminal(law,risks,trace):
    moment=R.total(R.mul(q,r) for q,r in zip(law,risks))
    return R.mul(trace.log(moment),-F(1,4)),moment
def fee(record):
    return exact(float(F(int(record['numerator']),int(record['denominator']))))
def ce(values,logits,trace):
    mass=R.total(trace.exp(l) for l in logits)
    tilted=R.total(trace.exp(R.sub(l,R.mul(ETA,v))) for l,v in zip(logits,values))
    return R.mul(R.sub(trace.log(mass),trace.log(tilted)),F(1,4))
def graph(terminals,fixture,policy,trace,label):
    rows=[]
    for c,row in enumerate(fixture['rows']):
        fees=row['fees'];start=9*c
        values=[R.sub(terminals[start],fee(fees['static_total'][15]))]
        for m,law in enumerate(row['laws']):
            pair=tuple(R.sub(terminals[start+1+2*m+k],fee(fees['terminal'][m])) for k in (0,1))
            value=trace.c0(pair,law,label+'.row%d.modal%d'%(c,m))
            values.append(R.sub(R.sub(value,fee(fees['current'][m])),fee(fees['dynamic_root'])))
        row_value=R.sub(ce(values,policy[c],trace),fee(fees['critic']));rows.append(row_value)
        trace.emit(label+'.row_return',{'row':c,'action_values':tuple(values),'logits':policy[c],'value':row_value})
    value=ce(rows,(F(),F()),trace)
    trace.emit(label+'.graph_return',{'terminals':tuple(terminals),'rows':tuple(rows),'value':value})
    return value
def main():
    started=time.monotonic();protocol=json.loads((HERE/'PROTOCOL.json').read_text());limits=protocol['limits']
    resource.setrlimit(resource.RLIMIT_AS,(limits['address_space_bytes'],limits['address_space_bytes']))
    resource.setrlimit(resource.RLIMIT_CPU,(limits['cpu_seconds_soft'],limits['cpu_seconds_hard']))
    for path,pin in protocol['input_files'].items():
        data=Path(path).read_bytes();assert len(data)==pin['bytes'] and hashlib.sha256(data).hexdigest()==pin['sha256']
    files=sorted((HERE/'source').rglob('*.py'))+[HERE/'PROTOCOL.json']
    hashes={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    dump(HERE/'RUN.json',{'schema':protocol['schema'],'protocol':protocol,'source_sha256':hashes,'status':'started'})
    trace=Trace(limits)
    try:
        assert R.ROUND_BITS==A.ROUND_BITS==protocol['round_bits']==192
        assert A.SERIES_TERMS==protocol['series_terms']==64 and C.BISECTIONS==192
        fixture=json.loads((BASE/'hard_output_gradient_20261227/fixture.json').read_text())
        parent=json.loads((BASE/'hard_output_gradient_20261227/RESULT.json').read_text())
        result=json.loads((BASE/'recursive_hard_law_control_20261227/RESULT.json').read_text())
        nodes=result['nodes'];assert len(nodes)==18
        old_theta=parent['baseline_parameters'];theta=result['candidates']['shared_head_projection']['theta']
        assert len(old_theta)==len(theta)==54
        assert all(theta[k]==old_theta[k] for k in (*range(18),*range(34,54)))
        terminals={name:[] for name in protocol['graphs']};normalizations=[];leaves=[]
        policy=[]
        for c in range(2):
            features=tuple(exact(x) for x in nodes[9*c]['features'][:3])
            policy.append(tuple(R.mul(F(4),trace.sigmoid(exact(old_theta[49+a])+
                sum((exact(old_theta[34+3*a+j])*features[j] for j in range(3)),F()))) for a in range(5)))
        trace.emit('policy.return',{'logits':tuple(policy),'baseline_theta':tuple(exact(x) for x in old_theta),
            'projected_theta':tuple(exact(x) for x in theta)})
        for i,node in enumerate(nodes):
            bits=tuple(tuple(row) for row in node['bits']);assert len(bits)==16 and len(set(bits))==16
            features=tuple(exact(x) for x in node['features'][:3]);risks=tuple(exact(x) for x in node['risks'])
            assert min(risks)>0
            raw0,sum0,q0=normalized(node['q']);rawt,sumt,qt=normalized(node['product_q'])
            projected=product_law(bits,affine_heads(theta,features,trace))
            base_head=product_law(bits,affine_heads(old_theta,features,trace))
            h0,m0=terminal(q0,risks,trace);ht,mt=terminal(qt,risks,trace)
            hp,mp=terminal(projected,risks,trace);hb,mb=terminal(base_head,risks,trace)
            tv=R.mul(F(1,2),R.total(abs_interval(R.sub(a,b)) for a,b in zip(qt,projected)))
            tv=R.intersect(tv,R.interval(F(),F(1)))
            epsilon=R.mul(trace.log(R.add(F(1),R.div(R.mul(max(risks)-min(risks),tv),mt))),F(1,4))
            lower=R.sub(ht,epsilon)
            for name,value in zip(protocol['graphs'],(h0,ht,hp,lower,hb)):terminals[name].append(value)
            exact_product=product_law(bits,tuple(exact(p) for p in node['product_p']))
            assert all(q.lo==q.hi for q in exact_product)
            drift=sum((abs(q-r.lo) for q,r in zip(qt,exact_product)),F())/2
            norm={'node':i,'raw_base':raw0,'raw_base_sum':sum0,'normalized_base':q0,
                'raw_target':rawt,'raw_target_sum':sumt,'normalized_target':qt,
                'target_TV_to_exact_product_of_saved_marginals':drift}
            normalizations.append(norm);trace.emit('normalization.return',norm)
            leaf={'node':i,'features':features,'risks':risks,'baseline_ce':h0,'target_ce':ht,
                'projected_ce':hp,'baseline_head_ce':hb,'TV':tv,'CE_loss_bound':epsilon,
                'TV_lower_envelope':lower,'projected_minus_envelope':R.sub(hp,lower),
                'target_minus_base':R.sub(ht,h0)}
            assert leaf['projected_minus_envelope'].lo>=0
            leaves.append(leaf);trace.emit('terminal.return',leaf)
        print(json.dumps({'phase':'terminal_bounds_complete','nodes':len(leaves),'elapsed':time.monotonic()-started}),flush=True)
        values={}
        for name in protocol['graphs']:
            values[name]=graph(terminals[name],fixture,policy,trace,name)
            print(json.dumps({'phase':'graph_complete','name':name,'elapsed':time.monotonic()-started}),flush=True)
        gaps={name:R.sub(values[name],values['normalized_saved_baseline']) for name in protocol['graphs'] if name!='normalized_saved_baseline'}
        secondary=R.sub(values['TV_lower_envelope'],values['baseline_exact_shared_head'])
        required_width=F(protocol['required_gap_width'])
        assert gaps['TV_lower_envelope'].lo>0 and secondary.lo>0
        assert all(x.hi-x.lo<=required_width for x in (*gaps.values(),secondary))
        assert trace.c0_calls==80
        after={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        assert hashes==after
        for path,pin in protocol['input_files'].items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==pin['sha256']
        exact_result={'root_intervals':values,'gaps_to_normalized_saved_baseline':gaps,
            'TV_gap_to_exact_shared_head_baseline':secondary,'terminal_bounds':tuple(leaves),
            'probability_normalizations':tuple(normalizations),
            'max_raw_probability_sum_error':max(abs(n[k]-1) for n in normalizations for k in ('raw_base_sum','raw_target_sum')),
            'max_target_drift_to_exact_product_marginals':max(n['target_TV_to_exact_product_of_saved_marginals'] for n in normalizations)}
        trace.emit('final_exact_return',exact_result)
        trace.stream.close()
        event_data=(HERE/'EVENTS.jsonl').read_bytes()
        assert len(event_data)==trace.bytes and hashlib.sha256(event_data).hexdigest()==trace.sha.hexdigest()
        summary={'roots':{k:[float(v.lo),float(v.hi)] for k,v in values.items()},
            'TV_gain_over_normalized_saved_baseline':[float(gaps['TV_lower_envelope'].lo),float(gaps['TV_lower_envelope'].hi)],
            'TV_gain_over_exact_shared_head_baseline':[float(secondary.lo),float(secondary.hi)],
            'max_gap_interval_width':float(max(x.hi-x.lo for x in (*gaps.values(),secondary))),
            'max_raw_probability_sum_error':float(exact_result['max_raw_probability_sum_error']),
            'max_target_drift_to_exact_product_marginals':float(exact_result['max_target_drift_to_exact_product_marginals'])}
        output={'schema':protocol['schema'],'validated':True,'source_sha256':hashes,
            'exact':R.project(exact_result),'display_only_binary64':summary,
            'trace':{'events':trace.events,'bytes':trace.bytes,'sha256':trace.sha.hexdigest(),
                'exp_point_calls':trace.exp_calls,'log_point_calls':trace.log_calls,'strict_C0_calls':trace.c0_calls},
            'elapsed_seconds':time.monotonic()-started,'new_scientific_model_calls':0,
            'input_law_normalization_explicit':True,'IEEE_execution_error_validated':False,
            'full_encoder_pipeline_validated':False,'new_candidate_or_step_search':False}
        dump(HERE/'RESULT.json',output)
        print(json.dumps({'validated':True,**summary,'trace':output['trace'],'elapsed_seconds':output['elapsed_seconds']}),flush=True)
    except BaseException as error:
        try:trace.stream.close()
        finally:dump(HERE/'FAILURE.json',{'exception':type(error).__name__,'message':str(error),'source_sha256':hashes,'elapsed_seconds':time.monotonic()-started})
        raise
if __name__=='__main__':main()

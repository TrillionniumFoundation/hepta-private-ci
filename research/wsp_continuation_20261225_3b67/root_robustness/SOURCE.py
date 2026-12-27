"""Exact consequences of two previously exposed source-law root mixtures.

No optimization, simulation, model invocation, new policy choice or PMF rebuild.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import time

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT.parent/'coin_qualification_v1/results'


def need(value,message):
    if not value:raise AssertionError(message)


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def identity(q):
    a,b=abs(q.numerator),q.denominator
    x=a.to_bytes(max(1,(a.bit_length()+7)//8),'big');y=b.to_bytes(max(1,(b.bit_length()+7)//8),'big')
    return hashlib.sha256(struct.pack('>BII',int(q<0),len(x),len(y))+x+y).hexdigest()


def record(q):return {'fraction':str(q),'display':float(q),'sha256':identity(q)}


def main():
    start=time.monotonic();cpu=time.process_time()
    protocol_raw=(ROOT/'PROTOCOL.json').read_bytes();p=json.loads(protocol_raw)
    need(pin(Path(__file__).read_bytes())==p['source'],'frozen source differs')
    data={}
    for name,expected in p['inputs'].items():
        raw=(SOURCE/name).read_bytes();need(pin(raw)==expected,'changed '+name);data[name]=json.loads(raw)
    result=data['RESULT.json'];fractions=data['FRACTIONS.private.json']['fractions'];checked=set()
    def exact(value):
        key=value['sha256'];item=fractions[key]
        q=F((-1 if item['negative'] else 1)*int(item['numerator_hex'],16),int(item['denominator_hex'],16))
        need(identity(q)==key,'exact rational identity mismatch')
        floor=q.numerator*2**64//q.denominator;ceil=-((-q.numerator*2**64)//q.denominator)
        need(value['Q64']==[floor,ceil],'source outward interval mismatch')
        checked.add(key);return q
    laws={};qmax=[]
    for law in ('primary','secondary'):
        row=result['laws'][law];geo=row['risk_geometry']
        need(len(geo['exact_risk_feasible_intervals'])==1,'not a single feasible interval')
        left,right=map(exact,geo['exact_risk_feasible_intervals'][0]);need(left==0 and right>0,'source feasible range')
        segment=geo['segments'][0]
        need(exact(segment['left'])==0 and right<=exact(segment['right']),'feasible ray crosses a risk kink')
        need(row['endpoint_budget_checks']=={'calls_all_q':True,'mean_all_q':True},'source remaining budgets')
        mean_slope=exact(row['mean_slope']);risk_slope=exact(segment['slope']);call_slope=exact(row['calls_slope'])
        slope=mean_slope-risk_slope/4-call_slope/100
        need(slope==exact(row['J_slope_on_selected_segment']),'utility coefficient identity')
        stop=row['stop_metrics'];stop_J=exact(stop['mean'])-exact(stop['CVaR'])/4-exact(stop['calls'])/100
        need(stop_J==exact(stop['J']),'stop utility identity')
        need(exact(segment['intercept'])==exact(stop['CVaR']),'risk zero-probability endpoint')
        qmax.append(right)
        laws[law]={'feasible_right':record(right),'J_slope':record(slope),'stop_J':record(stop_J),
                   'call_slope':record(call_slope),'gain_at_K32':record(slope*F(result['native_K32'],2**32))}
    joint=min(qmax);a=F(laws['primary']['J_slope']['fraction']);b=F(laws['secondary']['J_slope']['fraction'])
    need(a>0 and b<0,'opposite strict slope signs absent')
    q32=F(result['native_K32'],2**32);need(0<q32<=joint,'chosen integer threshold outside source budgets')
    calls=F(laws['primary']['call_slope']['fraction']);need(calls==6,'logical additional-call coefficient')
    output={'schema':'hepta.two-law-root-ray-consequence.v1','source':p['source'],'protocol':pin(protocol_raw),
            'inputs':p['inputs'],'new_model_LP_DP_PMF_calls':0,'new_backward_calls':0,'new_worlds':0,
            'source_laws_previously_exposed':True,'previous_selected_policy_changed':False,
            'laws':laws,'joint_risk_feasible_probability_interval':['0',str(joint)],
            'joint_u32_threshold_interval':[0,result['native_K32']],
            'consequences':{
                'strict_secondary_nonregression_forces_q_zero':True,
                'proof':'Throughout the feasible ray, J_secondary(q)-J_secondary(0)=b*q with exact b<0 and q>=0. Nonnegative difference iff q=0.',
                'no_positive_simultaneous_gain_on_this_ray':True,
                'maximin_improvement_over_each_own_stop':{'unique_q':'0','objective':'0','proof':'min(a*q,b*q)=b*q for q>=0, since b<0<a.'},
                'primary_extra_logical_call_price_threshold':record(a/calls),
                'price_scope':'An extra hypothetical objective charge delta per additional logical call N(q)-N(0)=6q changes primary gain to q*(a-6delta). Not measured runtime, currency fees or deployment costs.'},
            'limitations':['Only the frozen continuation and two source distributions. Other continuation weights, state, information, actions or dynamics require a new problem.',
                           'This nonregression rule is a post-hoc design implication; neither source law is unseen.',
                           'No new policy was selected or installed; K and published candidate results remain unchanged.'],
            'exact_rational_records_checked':len(checked),'wall_seconds':time.monotonic()-start,'CPU_seconds':time.process_time()-cpu}
    raw=(json.dumps(output,indent=2,sort_keys=True)+'\n').encode()
    with (ROOT/'RESULT.json').open('xb') as stream:stream.write(raw)
    print(json.dumps({'status':'passed','result':pin(raw),'J_slopes':[float(a),float(b)],'extra_call_price_threshold':float(a/calls)}))


if __name__=='__main__':main()

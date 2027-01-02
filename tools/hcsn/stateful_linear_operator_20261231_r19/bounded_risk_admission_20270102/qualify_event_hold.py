"""Frozen event-ledger qualification; no physical clock or owner execution.

The original outward floor/integral kernels are an explicit shared trust
boundary. The ledger model, root contract, KKT, rounding and debit checks below
do not call EventHoldBudget internals or its transition helpers.
"""
import argparse
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import traceback


def f(value):
    return Fraction(value)


def problem(profile):
    names=('beta','diffusion','reset','refractory','kind','coordinate')
    return dict(cells=[{k:(v if k=='kind' else f(v)) for k,v in zip(names,row)}
                       for row in profile['cells']],
                duration=f(profile['duration']),
                resource_weights=profile['weights'].copy(),
                resource_initial=profile['initial'],resource_budget=profile['budget'])


class ExactLedger:
    """Independent state arithmetic using previously qualified field bounds."""
    def __init__(self, audit, profile, max_segments):
        self.audit=audit
        self.profile=deepcopy(profile)
        self.physical=problem(profile)
        self.caps=[f(v) for v in profile['caps']]
        self.start=f(profile['grid'][0])
        self.duration=f(profile['duration'])
        self.end=self.start+self.duration
        self.epsilon=f(profile['epsilon'])
        floor=audit.floor(self.physical,self.caps,precision=100)
        audit.counters['reference_floor_calls']+=1
        self.initial=self.epsilon-f(Decimal(floor['risk_minimum'][1]))
        self.balance=self.initial
        self.cursor=self.start
        self.issued=self.closed=0
        self.pending=None
        self.max_segments=max_segments
        self.contract=dict(
            cells=[dict(kind=c['kind'],**{k:str(c[k]) for k in
                   ('beta','diffusion','reset','refractory','coordinate')})
                   for c in self.physical['cells']],
            duration_exact=str(self.duration),root_start_exact=str(self.start),
            deadline_exact=str(self.end),caps_exact=[str(v) for v in self.caps],
            resource_weights=profile['weights'].copy(),
            resource_initial=profile['initial'],resource_budget=profile['budget'],
            epsilon_exact=str(self.epsilon),root_delta_exact=str(f(profile['delta'])),
            precision=100,max_segments=max_segments,
            minimum_risk_interval=floor['risk_minimum'].copy())

    def expected_snapshot(self):
        return dict(root_contract=deepcopy(self.contract),cursor_exact=str(self.cursor),
                    balance_exact=str(self.balance),initial_balance_exact=str(self.initial),
                    prepaid_spent_exact=str(self.initial-self.balance),
                    issued_segments=self.issued,closed_segments=self.closed,
                    pending=deepcopy(self.pending),completed=self.cursor==self.end,
                    physical_execution_observed=False,owner_writes=0)

    def verify_snapshot(self, actual, label):
        self.audit.check(actual==self.expected_snapshot(),label+':complete_snapshot')
        self.audit.check(0<=self.balance<=self.initial,label+':nonreplenishing_balance')
        self.audit.check(self.closed<=self.issued<=self.max_segments,
                         label+':finite_segment_count')
        self.audit.check(self.issued-self.closed==(self.pending is not None),
                         label+':single_pending_count')

    def accept_prepare(self, row, start, latest, nominal, allowance, label):
        ck=self.audit.check
        start,latest,allowance=map(f,(start,latest,allowance))
        wanted=list(map(f,nominal))
        ck(self.pending is None and self.cursor<=start<latest<=self.end,
           label+':admissible_interval')
        ck(self.cursor<self.end and self.issued<self.max_segments,
           label+':admissible_finite_root')
        ck(0<=allowance<=self.balance,label+':admissible_allowance')
        keys={'segment','start_exact','latest_stop_exact','action','action_exact',
              'nominal_exact','allowance_exact','coefficient_upper_exact',
              'charge_exact','balance_before_exact','balance_after_exact','projection',
              'execution_semantics','early_close_refund_exact',
              'physical_execution_observed','owner_writes'}
        ck(set(row)==keys,label+':record_fields')
        ck(row['segment']==self.issued and type(row['segment']) is int,
           label+':segment_identity')
        ck(row['start_exact']==str(start) and row['latest_stop_exact']==str(latest),
           label+':maximum_interval_identity')
        ck(row['nominal_exact']==[str(v) for v in wanted]
           and row['allowance_exact']==str(allowance),label+':original_request_identity')
        coefficients=[]
        for cell,cap,weight in zip(self.physical['cells'],self.caps,self.profile['weights']):
            reference=self.audit.gradient(cell['beta'],cell['diffusion'],cell['reset'],
                cell['refractory'],cap,self.duration,self.end-start,self.end-latest,
                resource_weight=weight,precision=100)
            self.audit.counters['reference_gradient_calls']+=1
            coefficients.append(f(Decimal(reference['interval'][1])))
        ck(row['coefficient_upper_exact']==[str(v) for v in coefficients],
           label+':unchanged_qualified_gradient_bound')
        ck(all(v>=0 for v in coefficients),label+':nonnegative_coefficients')
        projection=row['projection']
        ck(set(projection)=={'status','action','multiplier','risk_dot','bound',
                            'objective','minimum_dot','exact_kkt_verified'},
           label+':projection_fields')
        ck(projection['status']=='optimal' and projection['exact_kkt_verified'] is True,
           label+':projection_status')
        raw=list(map(f,projection['action']))
        eta=f(projection['multiplier'])
        metric=[1/(2*c['diffusion']) for c in self.physical['cells']]
        bound=allowance-sum((c*u for c,u in zip(coefficients,self.caps)),Fraction(0))
        dot=-sum((c*a for c,a in zip(coefficients,raw)),Fraction(0))
        minimum=-sum((c*u for c,u in zip(coefficients,self.caps)),Fraction(0))
        objective=sum((h*(a-m)**2/2 for h,a,m in zip(metric,raw,wanted)),Fraction(0))
        ck(len(raw)==len(self.caps),label+':raw_action_shape')
        ck(eta>=0 and dot<=bound and eta*(dot-bound)==0,label+':dual_complementarity')
        ck(raw==[min(u,max(-u,m+eta*c/h)) for u,m,c,h in
                 zip(self.caps,wanted,coefficients,metric)],label+':exact_stationary_clip')
        ck(f(projection['risk_dot'])==dot and f(projection['bound'])==bound
           and f(projection['minimum_dot'])==minimum
           and f(projection['objective'])==objective,label+':exact_qp_record_arithmetic')
        actual=row['action']
        ck(type(actual) is list and len(actual)==len(self.caps),label+':stored_action_shape')
        stored=[]
        for index,(u,a,v,c,w) in enumerate(zip(self.caps,raw,actual,coefficients,self.profile['weights'])):
            ck(type(v) is float and math.isfinite(v),label+':finite_float:'+str(index))
            x=Fraction.from_float(v)
            ck(-u<=a<=x<=u,label+':upward_in_original_box:'+str(index))
            previous=math.nextafter(v,-math.inf)
            ck(not math.isfinite(previous) or Fraction.from_float(previous)<a,
               label+':minimal_binary64_ceiling:'+str(index))
            if w==0:
                ck(c==0 and a==min(u,max(-u,wanted[index])),
                   label+':zero_weight_unconstrained_coordinate:'+str(index))
            stored.append(x)
        ck(row['action_exact']==[str(v) for v in stored],label+':stored_binary64_identity')
        charge=sum((c*(u-a) for c,u,a in zip(coefficients,self.caps,stored)),Fraction(0))
        ck(0<=charge<=allowance<=self.balance,label+':actual_stored_charge')
        ck(row['charge_exact']==str(charge) and row['balance_before_exact']==str(self.balance)
           and row['balance_after_exact']==str(self.balance-charge),label+':exact_debit_record')
        ck(row['early_close_refund_exact']=='0'
           and row['execution_semantics']=='constant while active until close; gate off refractory; +U outside'
           and row['physical_execution_observed'] is False and row['owner_writes']==0,
           label+':declared_external_execution_scope')
        self.balance-=charge
        self.cursor=start
        self.issued+=1
        self.pending=deepcopy(row)
        ck(f(Decimal(self.contract['minimum_risk_interval'][1]))+self.initial-self.balance
           <=self.epsilon,label+':root_risk_bound_premise')
        return charge

    def accept_close(self, row, segment, stop, label):
        ck=self.audit.check
        stop=f(stop)
        ck(self.pending is not None and type(segment) is int
           and segment==self.pending['segment'],label+':pending_identity')
        expected=dict(segment=segment,start_exact=self.pending['start_exact'],
                      stop_exact=str(stop),latest_stop_exact=self.pending['latest_stop_exact'],
                      charge_exact=self.pending['charge_exact'],refund_exact='0',
                      balance_exact=str(self.balance),
                      early_stop=stop<f(self.pending['latest_stop_exact']),
                      physical_execution_observed=False,owner_writes=0)
        ck(f(self.pending['start_exact'])<=stop<=f(self.pending['latest_stop_exact']),
           label+':actual_stop_within_prepaid_maximum')
        ck(row==expected,label+':complete_close_record_without_refund')
        self.cursor=stop
        self.pending=None
        self.closed+=1


class Audit:
    def __init__(self, event, fixed, floor, gradient):
        self.event,self.fixed,self.floor,self.gradient=event,fixed,floor,gradient
        self.checks=[]
        self.records=[]
        self.rejections=[]
        self.index=[]
        self.counters=dict(event_constructions=0,constructor_attempts=0,
                           prepare_attempts=0,accepted_prepares=0,close_attempts=0,
                           accepted_closes=0,reference_floor_calls=0,
                           reference_gradient_calls=0,legacy_compatibility_advances=0)

    def check(self, condition, label):
        self.checks.append(dict(id=label,passed=bool(condition)))
        if not condition:
            raise AssertionError(label)

    def make(self, profile, *, max_segments=256, label='construct'):
        physical=problem(profile)
        caps=list(map(f,profile['caps']))
        self.counters['constructor_attempts']+=1
        controller=self.event(physical,caps,f(profile['epsilon']),f(profile['grid'][0]),
                              f(profile['delta']),max_segments=max_segments,precision=100)
        self.counters['event_constructions']+=1
        model=ExactLedger(self,profile,max_segments)
        model.verify_snapshot(controller.snapshot(),label)
        return controller,model,physical,caps

    def prepare(self, controller, model, start, latest, nominal, allowance, label):
        before=controller.snapshot()
        model.verify_snapshot(before,label+':before')
        record=dict(operation='prepare',id=label,before=before,
                    input=dict(start_exact=str(f(start)),latest_exact=str(f(latest)),
                               nominal_exact=[str(f(v)) for v in nominal],
                               allowance_exact=str(f(allowance))))
        self.records.append(record)
        self.counters['prepare_attempts']+=1
        row=controller.prepare(start,latest,nominal,allowance)
        self.counters['accepted_prepares']+=1
        record.update(returned=deepcopy(row),after=controller.snapshot())
        model.accept_prepare(row,start,latest,nominal,allowance,label)
        model.verify_snapshot(record['after'],label+':after')
        return row

    def close(self, controller, model, segment, stop, label):
        before=controller.snapshot()
        model.verify_snapshot(before,label+':before')
        record=dict(operation='close',id=label,before=before,
                    input=dict(segment=segment,stop_exact=str(f(stop))))
        self.records.append(record)
        self.counters['close_attempts']+=1
        row=controller.close(segment,stop)
        self.counters['accepted_closes']+=1
        record.update(returned=deepcopy(row),after=controller.snapshot())
        model.accept_close(row,segment,stop,label)
        model.verify_snapshot(record['after'],label+':after')
        return row

    def reject(self, label, action, controller=None, model=None, *, operation):
        before=None if controller is None else controller.snapshot()
        if model is not None:model.verify_snapshot(before,label+':before')
        record=dict(id=label,operation=operation,before=before,status='attempting')
        self.rejections.append(record)
        if operation=='construct':self.counters['constructor_attempts']+=1
        elif operation=='prepare':self.counters['prepare_attempts']+=1
        elif operation=='close':self.counters['close_attempts']+=1
        try:
            value=action()
        except (ValueError,ArithmeticError,TypeError) as exc:
            record.update(status='rejected',exception=type(exc).__name__,message=str(exc),
                          after=None if controller is None else controller.snapshot())
            self.check(True,label+':rejected')
            if controller is not None:
                self.check(record['after']==before,label+':ordinary_rejection_atomic')
                if model is not None:model.verify_snapshot(record['after'],label+':after')
        else:
            record.update(status='unexpected_acceptance',returned=deepcopy(value),
                          after=None if controller is None else controller.snapshot())
            self.check(False,label+':expected_rejection')


def verify_profile_semantics(audit, profile, model, rows, label):
    name=profile['name']
    if name=='zero_horizon':
        audit.check(model.duration==0 and not rows and model.cursor==model.end,
                    label+':zero_horizon_has_no_positive_interval')
    elif name=='zero_caps':
        audit.check(model.initial>0 and model.balance==model.initial,
                    label+':zero_caps_distinct_from_zero_balance')
        audit.check(all(all(f(x)==0 for x in row['action_exact']) and row['charge_exact']=='0'
                        for row in rows),label+':zero_caps_zero_actuation_charge')
    elif name=='zero_balance':
        audit.check(model.initial==model.balance==0,label+':zero_balance_is_not_replenished')
        audit.check(all(row['charge_exact']=='0' and row['action_exact']==[str(v) for v in model.caps]
                        for row in rows),label+':zero_balance_uses_upper_action')
    elif name=='zero_weight':
        audit.check(all(row['coefficient_upper_exact'][0]=='0' for row in rows),
                    label+':zero_weight_has_no_risk_charge')
    elif name=='refractory':
        audit.check(model.contract['root_delta_exact']=='0'
                    and model.contract['cells'][0]['kind']=='refractory',
                    label+':original_refractory_state_and_delta')
    elif name=='multi_mixed':
        audit.check(model.contract['resource_weights']==[1,2]
                    and len(set(c['diffusion'] for c in model.contract['cells']))==2,
                    label+':original_heterogeneous_multireset_profile')
    elif name=='single_two':
        audit.check(all(model.duration<=c['refractory'] for c in model.physical['cells']),
                    label+':original_single_event_root')


def fixed_compatibility(audit, protocol):
    count=0
    for profile in protocol['profiles']:
        tag='fixed:'+profile['name']
        grid=list(map(f,profile['grid']))
        controller,model,_,_=audit.make(profile,max_segments=max(1,len(profile['nominals'])),label=tag)
        legacy=audit.fixed(problem(profile),list(map(f,profile['caps'])),
                           f(profile['epsilon']),grid,f(profile['delta']),precision=100)
        audit.check(legacy.snapshot()['minimum_risk_interval']==model.contract['minimum_risk_interval'],
                    tag+':original_minimum_risk_interval')
        rows=[]
        for index,nominal in enumerate(profile['nominals']):
            wanted=list(map(f,nominal))
            allowance=model.balance/(len(profile['nominals'])-index+1)
            record=audit.prepare(controller,model,grid[index],grid[index+1],wanted,allowance,
                                 tag+':prepare:'+str(index))
            old=legacy.advance(grid[index],wanted,allowance)
            audit.counters['legacy_compatibility_advances']+=1
            audit.records[-1]['legacy_compatibility_returned']=deepcopy(old)
            for key in ('action','action_exact','nominal_exact','projection','coefficient_upper_exact',
                        'allowance_exact','charge_exact','balance_before_exact','balance_after_exact'):
                audit.check(record[key]==old[key],tag+':same_'+key+':'+str(index))
            audit.close(controller,model,record['segment'],grid[index+1],tag+':close:'+str(index))
            audit.check(legacy.snapshot()['balance_exact']==str(model.balance)
                        and legacy.snapshot()['step']==model.closed,
                        tag+':compatible_closed_cursor:'+str(index))
            rows.append(deepcopy(record))
            count+=1
        audit.check(controller.snapshot()['completed'] and legacy.snapshot()['completed'],
                    tag+':both_complete')
        verify_profile_semantics(audit,profile,model,rows,tag)
        audit.index.append(dict(family='fixed_compatibility',profile=profile['name'],
                                accepted_prepares=len(rows),accepted_closes=model.closed,
                                final=controller.snapshot()))
    audit.check(count==protocol['fixed_grid_compatibility']['accepted_prepares']==18,
                'fixed:all_original_18_intervals_checked')


def event_schedules(audit, protocol):
    schedule=protocol['event_schedule']['fraction_of_root_duration']
    count=0
    for profile in protocol['profiles']:
        if f(profile['duration'])==0:continue
        tag='event:'+profile['name']
        controller,model,_,_=audit.make(profile,max_segments=len(schedule),label=tag)
        rows=[]
        total=Fraction(0)
        for index,spec in enumerate(schedule):
            start=model.start+f(spec['start'])*model.duration
            latest=model.start+f(spec['latest'])*model.duration
            stop=model.start+f(spec['stop'])*model.duration
            nominal=list(map(f,profile['nominals'][spec['nominal_index']]))
            allowance=model.balance/(len(schedule)-index+1)
            row=audit.prepare(controller,model,start,latest,nominal,allowance,
                              tag+':prepare:'+str(index))
            paid_balance=model.balance
            closed=audit.close(controller,model,row['segment'],stop,tag+':close:'+str(index))
            audit.check(model.balance==paid_balance and closed['refund_exact']=='0',
                        tag+':no_early_or_zero_time_refund:'+str(index))
            total+=f(row['charge_exact'])
            audit.check(total==model.initial-model.balance,
                        tag+':all_prepaid_charges_accumulate_exactly:'+str(index))
            if spec['start']==spec['stop']:
                audit.check(closed['early_stop'] and model.issued==model.closed==index+1,
                            tag+':zero_time_close_consumes_one_segment')
            rows.append(deepcopy(row));count+=1
        audit.check(model.closed==len(schedule) and controller.snapshot()['completed'],
                    tag+':finite_event_schedule_complete')
        verify_profile_semantics(audit,profile,model,rows,tag)
        audit.index.append(dict(family='event_schedule',profile=profile['name'],
                                accepted_prepares=len(rows),accepted_closes=model.closed,
                                total_prepaid_exact=str(total),final=controller.snapshot()))
    audit.check(count==protocol['event_schedule']['accepted_prepares']==30,
                'event:all_30_new_prepaid_intervals_checked')


def bad_constructor(audit, profile, name):
    physical=problem(profile)
    args=[physical,list(map(f,profile['caps'])),f(profile['epsilon']),
          f(profile['grid'][0]),f(profile['delta'])]
    kwargs=dict(max_segments=256,precision=100)
    if name=='caps_not_list':args[1]=tuple(args[1])
    elif name=='cap_negative':args[1][0]=-1
    elif name=='cap_not_binary64':args[1][0]=Fraction(1,10)
    elif name=='cap_bool':args[1][0]=True
    elif name=='cap_nan':args[1][0]=float('nan')
    elif name=='cap_inf':args[1][0]=float('inf')
    elif name=='cap_length':args[1]=args[1][:-1]
    elif name=='epsilon_negative':args[2]=-1
    elif name=='epsilon_above_one':args[2]=2
    elif name=='epsilon_bool':args[2]=True
    elif name=='epsilon_nan':args[2]=float('nan')
    elif name=='epsilon_decimal_snan':args[2]=Decimal('sNaN')
    elif name=='start_bool':args[3]=True
    elif name=='start_nan':args[3]=float('nan')
    elif name=='delta_negative':args[4]=-1
    elif name=='delta_bool':args[4]=False
    elif name=='delta_inf':args[4]=float('inf')
    elif name=='segments_zero':kwargs['max_segments']=0
    elif name=='segments_too_many':kwargs['max_segments']=4097
    elif name=='segments_bool':kwargs['max_segments']=True
    elif name=='segments_float':kwargs['max_segments']=2.0
    elif name=='precision_low':kwargs['precision']=79
    elif name=='precision_bool':kwargs['precision']=True
    elif name=='duration_negative':physical['duration']=-1
    elif name=='diffusion_zero':physical['cells'][0]['diffusion']=0
    elif name=='active_coordinate_zero':physical['cells'][0]['coordinate']=0
    elif name=='physical_fields_extra':physical['unexpected']=1
    elif name=='weight_bool':physical['resource_weights'][0]=True
    elif name=='initial_bool':physical['resource_initial']=False
    elif name=='minimum_risk_above_epsilon':args[2]=0
    elif name=='root_start_over_bit_budget':args[3]=Fraction(1<<4097)
    else:raise AssertionError('unknown frozen constructor guard: '+name)
    return audit.event(*args,**kwargs)


def bad_idle_prepare(controller, model, name):
    args=[model.start,model.start+model.duration/3,[Fraction(0)]*len(model.caps),Fraction(0)]
    if name=='stale_start':args[0]-=1
    elif name=='start_bool':args[0]=True
    elif name=='start_nan':args[0]=float('nan')
    elif name=='start_decimal_inf':args[0]=Decimal('Infinity')
    elif name=='end_equal_start':args[1]=args[0]
    elif name=='end_before_start':args[1]=args[0]-1
    elif name=='end_after_deadline':args[1]=model.end+1
    elif name=='end_bool':args[1]=True
    elif name=='end_nan':args[1]=float('nan')
    elif name=='negative_allowance':args[3]=-1
    elif name=='allowance_over_balance':args[3]=model.balance+1
    elif name=='allowance_bool':args[3]=False
    elif name=='allowance_nan':args[3]=float('nan')
    elif name=='allowance_inf':args[3]=float('inf')
    elif name=='allowance_decimal_snan':args[3]=Decimal('sNaN')
    elif name=='nominal_tuple':args[2]=tuple(args[2])
    elif name=='nominal_short':args[2]=args[2][:-1]
    elif name=='nominal_empty':args[2]=[]
    elif name=='nominal_bool':args[2][0]=True
    elif name=='nominal_nan':args[2][0]=float('nan')
    elif name=='nominal_inf':args[2][0]=float('inf')
    elif name=='nominal_string':args[2][0]='0'
    elif name=='nominal_over_bit_budget':args[2][0]=Fraction(1<<4097)
    elif name=='start_at_deadline':args[0]=model.end;args[1]=model.end
    else:raise AssertionError('unknown frozen idle guard: '+name)
    return controller.prepare(*args)


def bad_pending_close(controller, model, name):
    args=[model.pending['segment'],f(model.pending['start_exact'])]
    if name=='id_mismatch':args[0]+=1
    elif name=='id_stale':args[0]=-1
    elif name=='id_bool':args[0]=False
    elif name=='id_float':args[0]=float(args[0])
    elif name=='id_string':args[0]=str(args[0])
    elif name=='id_list':args[0]=[args[0]]
    elif name=='stop_before_start':args[1]-=1
    elif name=='stop_after_latest':args[1]=f(model.pending['latest_stop_exact'])+1
    elif name=='stop_nan':args[1]=float('nan')
    elif name=='stop_inf':args[1]=float('inf')
    elif name=='stop_bool':args[1]=True
    elif name=='stop_decimal_snan':args[1]=Decimal('sNaN')
    elif name=='stop_over_bit_budget':args[1]=Fraction(1<<4097)
    else:raise AssertionError('unknown frozen close guard: '+name)
    return controller.close(*args)


def rejection_and_alias_gates(audit, protocol):
    base=protocol['profiles'][0]
    for name in protocol['constructor_rejections']:
        audit.reject('construct:'+name,lambda n=name:bad_constructor(audit,base,n),
                     operation='construct')
    controller,model,_,_=audit.make(base,max_segments=5,label='guards')
    for name in protocol['idle_prepare_rejections']:
        audit.reject('idle:'+name,lambda n=name:bad_idle_prepare(controller,model,n),
                     controller,model,operation='prepare')
    audit.reject('other:close_without_pending',lambda:controller.close(0,model.start),
                 controller,model,operation='close')
    row=audit.prepare(controller,model,model.start,model.start+model.duration/2,
                      list(map(f,base['nominals'][0])),model.balance/4,'guards:first_prepare')
    audit.reject('other:prepare_second_pending',lambda:controller.prepare(
        model.start,model.end,[0]*len(model.caps),0),controller,model,operation='prepare')
    audit.reject('other:prepare_pending_nan',lambda:controller.prepare(
        float('nan'),model.end,[0]*len(model.caps),0),controller,model,operation='prepare')
    for name in protocol['pending_close_rejections']:
        audit.reject('close:'+name,lambda n=name:bad_pending_close(controller,model,n),
                     controller,model,operation='close')
    first_segment=row['segment']
    stop=model.start+model.duration/4
    audit.close(controller,model,first_segment,stop,'guards:first_early_close')
    audit.reject('other:close_repeated',lambda:controller.close(first_segment,stop),
                 controller,model,operation='close')
    audit.reject('other:prepare_stale_after_close',lambda:controller.prepare(
        model.start,model.end,[0]*len(model.caps),0),controller,model,operation='prepare')
    later=model.cursor+model.duration/8
    row=audit.prepare(controller,model,later,model.end,list(map(f,base['nominals'][1])),
                      model.balance/4,'guards:future_start_after_early_close')
    audit.close(controller,model,row['segment'],model.end,'guards:close_at_root_deadline')
    audit.index.append(dict(family='additional_admission',id='future_start_after_early_close',
                            final=controller.snapshot()))
    audit.reject('other:prepare_after_completed',lambda:controller.prepare(
        model.end,model.end+1,[0]*len(model.caps),0),controller,model,operation='prepare')
    audit.reject('other:close_after_completed',lambda:controller.close(0,model.end),
                 controller,model,operation='close')

    zero=next(p for p in protocol['profiles'] if p['name']=='zero_horizon')
    z,zm,_,_=audit.make(zero,label='zero_horizon_guards')
    audit.reject('other:zero_horizon_prepare',lambda:z.prepare(zm.start,zm.start+1,[0],0),
                 z,zm,operation='prepare')
    audit.reject('other:zero_horizon_close',lambda:z.close(0,zm.start),z,zm,operation='close')

    finite,fm,_,_=audit.make(base,max_segments=2,label='finite_zero_time')
    for index in range(2):
        row=audit.prepare(finite,fm,fm.start,fm.end,[-1]*len(fm.caps),fm.balance/4,
                          'finite:prepay:'+str(index))
        paid=fm.balance
        audit.check(f(row['charge_exact'])>0,'finite:strictly_positive_prepayment:'+str(index))
        audit.close(finite,fm,row['segment'],fm.start,'finite:zero_time_close:'+str(index))
        audit.check(fm.balance==paid and fm.cursor==fm.start and fm.closed==index+1,
                    'finite:no_refund_or_free_segment:'+str(index))
    audit.check(fm.cursor<fm.end and fm.issued==2,'finite:cap_reached_before_deadline')
    audit.reject('other:max_segments_before_deadline',lambda:finite.prepare(
        fm.start,fm.end,[0]*len(fm.caps),0),finite,fm,operation='prepare')
    for name in ('zero_time_close_retains_positive_prepaid_charge','finite_budget_two_zero_time_closes'):
        audit.index.append(dict(family='additional_admission',id=name,final=finite.snapshot()))

    isolated,im,physical,caps=audit.make(base,max_segments=3,label='alias_isolation')
    before=isolated.snapshot()
    physical['cells'][0]['beta']=999
    physical['cells'][1]['coordinate']=777
    physical['resource_weights'][0]=999
    physical['resource_initial']=999
    physical['resource_budget']=999
    caps[0]=0
    caps.append(999)
    returned_snapshot=isolated.snapshot()
    returned_snapshot['root_contract']['cells'][0]['diffusion']='999'
    returned_snapshot['root_contract']['resource_weights'][0]=777
    returned_snapshot['root_contract']['minimum_risk_interval'][1]='1'
    returned_snapshot['balance_exact']='0'
    returned_snapshot['pending']={'injected':True}
    audit.check(isolated.snapshot()==before,'alias:original_inputs_and_snapshot_independent')
    im.verify_snapshot(isolated.snapshot(),'alias:after_input_mutation')
    nominal=list(map(f,base['nominals'][0]))
    prepared=audit.prepare(isolated,im,im.start,im.start+im.duration/2,nominal,im.balance/4,
                           'alias:prepare')
    issued=prepared['segment']
    after_prepare=isolated.snapshot()
    nominal[0]=999
    nominal.append(888)
    prepared['action'][0]=999.0
    prepared['action_exact'][0]='999'
    prepared['nominal_exact'][0]='999'
    prepared['coefficient_upper_exact'][0]='0'
    prepared['projection']['action'][0]='999'
    prepared['balance_after_exact']='999'
    prepared['segment']=999
    audit.check(isolated.snapshot()==after_prepare,'alias:nominal_and_nested_prepare_return_independent')
    im.verify_snapshot(isolated.snapshot(),'alias:pending_after_return_mutation')
    closed=audit.close(isolated,im,issued,im.start,'alias:zero_time_close')
    after_close=isolated.snapshot()
    closed['refund_exact']='999'
    closed['balance_exact']='999'
    closed['segment']=999
    audit.check(isolated.snapshot()==after_close,'alias:close_return_independent')
    row=audit.prepare(isolated,im,im.start+im.duration/3,im.end,
                      list(map(f,base['nominals'][2])),im.balance/5,
                      'alias:original_physics_after_gap')
    audit.close(isolated,im,row['segment'],im.end,'alias:finish')
    audit.index.append(dict(family='additional_admission',id='input_and_return_alias_isolation',
                            final=isolated.snapshot()))

    expected=set('construct:'+n for n in protocol['constructor_rejections'])
    expected.update('idle:'+n for n in protocol['idle_prepare_rejections'])
    expected.update('close:'+n for n in protocol['pending_close_rejections'])
    expected.update('other:'+n for n in protocol['additional_rejections'])
    actual=[row['id'] for row in audit.rejections]
    audit.check(len(actual)==len(set(actual)) and set(actual)==expected,
                'all_frozen_rejection_identities_exactly_once')
    admissions=[row['id'] for row in audit.index if row['family']=='additional_admission']
    audit.check(len(admissions)==len(set(admissions))
                and set(admissions)==set(protocol['additional_admissions']),
                'all_frozen_additional_admissions_exactly_once')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=False)
    wall,cpu=time.monotonic(),time.process_time()
    audit=Audit(None,None,None,None)
    expected={}
    protocol={}
    source_before={}
    source_after={}
    failed=True
    failure=None
    source_guard=False
    science_entry=False

    def dump(name,value):
        (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

    try:
        freeze=json.loads((root/'EVENT_HOLD_SOURCE_FREEZE.json').read_text())
        expected=freeze['files']
        names={'outward_decimal.py','bounded_risk_floor.py','risk_projection.py','hold_budget.py',
               'event_hold_budget.py','HOLD_PROTOCOL.json','EVENT_HOLD_PROTOCOL.json','qualify_event_hold.py'}
        audit.check(set(expected)==names,'exact_eight_frozen_sources')
        for name,digest in expected.items():
            actual=hashlib.sha256((root/name).read_bytes()).hexdigest()
            source_before[name]=actual
            audit.check(actual==digest,'source_before:'+name)
        protocol=json.loads((root/'EVENT_HOLD_PROTOCOL.json').read_text())
        original=json.loads((root/'HOLD_PROTOCOL.json').read_text())
        audit.check(source_before['event_hold_budget.py']==protocol['candidate_sha256'],
                    'candidate_identity_matches_frozen_protocol')
        audit.check(source_before['HOLD_PROTOCOL.json']==protocol['original_hold_protocol_sha256'],
                    'original_hold_protocol_identity')
        audit.check(protocol['profiles']==original['profiles'] and len(protocol['profiles'])==7,
                    'all_seven_original_profiles_unchanged')
        source_guard=True
        dump('SOURCE_BEFORE.json',source_before)
        science_entry=True
        from event_hold_budget import EventHoldBudget
        from hold_budget import HoldBudget,gradient_integral
        from bounded_risk_floor import bounded_risk_floor
        audit.event,audit.fixed,audit.gradient,audit.floor=(EventHoldBudget,HoldBudget,
                                                          gradient_integral,bounded_risk_floor)
        fixed_compatibility(audit,protocol)
        event_schedules(audit,protocol)
        rejection_and_alias_gates(audit,protocol)
        planned=dict(event_constructions=17,constructor_attempts=48,prepare_attempts=84,
                     accepted_prepares=54,close_attempts=71,accepted_closes=54,
                     reference_floor_calls=17,reference_gradient_calls=108,
                     legacy_compatibility_advances=18)
        audit.check(audit.counters==planned,'exact_frozen_execution_counts')
        audit.check(len(audit.rejections)==78,'all_78_frozen_rejections')
        audit.check(len(audit.index)==17,'all_13_profile_runs_and_4_additional_admissions')
        failed=False
    except Exception:
        failure=traceback.format_exc()
        (out/'FAILURE.txt').write_text(failure)
    finally:
        for name in expected:
            try:source_after[name]=hashlib.sha256((root/name).read_bytes()).hexdigest()
            except OSError as exc:source_after[name]={'error':type(exc).__name__}
        if expected and source_after!=expected:
            failed=True
            audit.checks.append(dict(id='source_after_unchanged',passed=False))
        elif expected:
            audit.checks.append(dict(id='source_after_unchanged',passed=True))
        dump('SOURCE_AFTER.json',source_after)
        dump('CHECKS.json',audit.checks)
        dump('RECORDS.json',audit.records)
        dump('REJECTIONS.json',audit.rejections)
        dump('PROFILES_INDEX.json',audit.index)
        summary=dict(schema='hcsn_event_hold_qualification_v1',status='failed' if failed else 'passed',
                     failure=failure,assertions=len(audit.checks),
                     passed_assertions=sum(row['passed'] for row in audit.checks),
                     source_guard_verified=source_guard,science_entry_attempted=science_entry,
                     counters=audit.counters,profile_index_rows=len(audit.index),
                     rejection_cases=len(audit.rejections),record_rows=len(audit.records),
                     wall_seconds=time.monotonic()-wall,cpu_seconds=time.process_time()-cpu,
                     python=platform.python_version(),source_before_after_unchanged=source_before==source_after==expected,
                     scope=protocol.get('scope'),
                     shared_numerical_trust_boundary=['bounded_risk_floor','gradient_integral'],
                     original_gradient_panel_reexecutions=0,independent_quadrature_calls=0,
                     posterior_weighted_policy_qualification=False,
                     physical_execution_observed=False,actual_stopping_time_observations=0,
                     sampled_paths=0,time_steps=0,owner_writes=0,all_hcsn_blockers_closed=False)
        dump('SUMMARY.json',summary)
        print(json.dumps(summary,ensure_ascii=False,allow_nan=False))
    return 1 if failed else 0


if __name__=='__main__':
    raise SystemExit(main())

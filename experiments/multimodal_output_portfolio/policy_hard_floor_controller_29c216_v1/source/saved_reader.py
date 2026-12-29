"""Inert full readback; no model/gradient/CE/FD/DP primitive is imported.

Only original words, their associations and elementary saved-value relations
are checked. Exp/log, quantization and fresh norm/gradient evaluation are absent.
"""
from fractions import Fraction
from pathlib import Path
import base64
import hashlib
import json
import math
import os
import stat
import struct
import traceback
import admission as A
import contract as C
import protocol as P
from records import Vector,validate_encoded,json_bytes

def train_ids():
    return tuple(f'x{p:02d}.p{k}' for p in range(16) if p.bit_count()%2==0 for k in range(6))

def validation_ids():
    return tuple(f'x{p:02d}.v{k}' for p in C.VALIDATION_PATTERNS for k in range(6))

def receipt(index,i):
    off,n,h=index[i]
    return {'record_id':i,'bytes':n,'sha256':h,'durable':True}

def decode(value,raw,index):
    if type(value) is list:
        return [decode(v,raw,index) for v in value]
    if type(value) is dict:
        if set(value)=={'$receipt'}:
            return receipt(index,value['$receipt'])
        if set(value)=={'$vector_f64'}:
            off,n=value['$vector_f64']
            return Vector(tuple(struct.unpack_from('<d',raw,off+8*i)[0] for i in range(n)))
        if set(value)=={'$f64'}:
            return struct.unpack_from('<d',raw,value['$f64'])[0]
        if set(value)=={'$fraction'}:
            return Fraction(*(int(x) for x in value['$fraction']))
        if set(value)=={'$bytes'}:
            return base64.b64decode(value['$bytes'],validate=True)
        if set(value)=={'$tuple'}:
            return tuple(decode(v,raw,index) for v in value['$tuple'])
        if set(value)=={'$dict'}:
            return {k:decode(v,raw,index) for k,v in value['$dict']}
        raise ValueError('Unknown typed tag')
    return value

def require(ok,message):
    if not ok:
        raise ValueError(message)

def finite_vector(value,n):
    require(isinstance(value,Vector) and len(value.values)==n and
            all(type(x) is float and math.isfinite(x) for x in value.values),'Finite vector schema')
    return value.values

class Semantic:
    def __init__(self,manifest):
        self.manifest=manifest
        self.rows={};self.row_order={'train':[],'validation':[]}
        self.owners={};self.batches={};self.contexts={};self.commits={};self.directions={};self.gates={}
        self.current_owner={};self.accepted={a:[] for a in C.ARMS};self.training_complete={}
        self.initial_commits={};self.commit_requests={};self.rounds={a:[] for a in C.ARMS};self.round_gates={}
        self.final_owners={};self.freeze=None;self.templates={};self.last_graph=None;self.last_metric=None
        self.training_results={};self.validation_results={};self.baseline_results={}
        self.fd_reports=[];self.fd_requests={};self.result=None;self.baseline_rows={};self.baselines={}
        self.counts={k:0 for k in C.CALL_CAPS};self.checked_records=0

    def snapshot(self,rid,label,v):
        if label.startswith('owner.'):
            theta=finite_vector(v['theta'],115)
            require(v['owner_pin']==A.owner_pin(theta),'Original owner pin')
            arm=v['arm'];require(arm in C.ARMS,'Arm')
            if label=='owner.initial':
                require(arm not in self.current_owner and all(x==0.0 for x in theta),'One zero owner per arm')
                self.current_owner[arm]=rid
            elif label=='owner.fixed_FD':
                base=self.owners[v['parent_original']['record_id']]['theta'].values
                fixed=finite_vector(v['direction'],115)
                j=v['direction_index'];require(j in (0,1) and v['sign'] in (-1,1),'Fixed FD identity')
                expected=(tuple(((k%7)-3)/64.0 for k in range(110))+(1.0,-.25,-.25,-.25,-.25)
                          if j==0 else tuple(((k%11)-5)/128.0 for k in range(110))+(0.0,1.0,-1.0,0.0,0.0))
                require(A.word_equal(fixed,expected) and v['h']==P.FD_STEP,'Fixed FD words')
                require(A.word_equal(theta,tuple(x+v['sign']*v['h']*d for x,d in zip(base,fixed))),'FD owner construction')
            elif label=='owner.candidate':
                p=self.directions[v['direction_original']['record_id']][1];j=v['candidate_index']
                require(j in (0,1) and p['status']=='DIRECTION_PROPOSED','Candidate proposal')
                require(A.word_equal(theta,p['owners'][j].values) and v['step']==p['steps'].values[j],
                        'Candidate owner and step are exact saved proposal words')
                require(v['eligible']==p['candidate_eligible'][j],'Candidate skip/eligibility')
            elif label=='owner.final':
                chosen=v['chosen_original']['record_id']
                require(chosen==self.current_owner[arm],'Final owner is last accepted owner')
                require(A.word_equal(theta,self.owners[chosen]['theta'].values),'Final owner raw bytes')
                require(v['validation_not_yet_constructed'] is True and not self.row_order['validation'],
                        'Final owner precedes new validation')
                self.final_owners[arm]=rid
            else:
                raise ValueError('Unregistered owner snapshot')
            self.owners[rid]=v
        elif label=='training.arm_complete':
            arm=v['arm'];require(not self.row_order['validation'],'Training cannot follow validation')
            require(v['final_owner_original']['record_id']==self.final_owners[arm],'Training final owner')
            require(v['accepted_updates']==len(self.accepted[arm]),'Actual accepted update count')
            require(v['initial_original']['record_id']==self.initial_commits[arm],'Same-run zero-owner hard floor')
            require(tuple(h['gate_original']['record_id'] for h in v['history'][1:])==tuple(self.accepted[arm]),
                    'Accepted sequence original gates')
            initial=self.commits[v['initial_original']['record_id']]
            after=self.commits[v['after_train_original']['record_id']]
            require(after['owner_pin']==self.owners[self.final_owners[arm]]['owner_pin'],
                    'Training after original is the final adopted owner')
            for name,item in (('before_train',initial),('after_train',after)):
                require(A.word_equal((v[name]['ndu'],v[name]['hard']),(item['ndu'],item['hard']))
                        and v[name]['owner_pin']==item['owner_pin'],'Training summary original words')
            require(tuple(r['record_id'] for r in v['fixed_FD_originals'])==
                    tuple(r for r in self.fd_reports if self.fd_requests[r]['arm']==arm),
                    'Training summary contains its four complete FD returns')
            self.training_complete[arm]=rid
            self.training_results[arm]=v
        elif label=='both_training_owners_frozen':
            require(set(self.final_owners)==set(C.ARMS) and set(self.training_complete)==set(C.ARMS),
                    'Both complete training arms must precede validation')
            require({a:r['record_id'] for a,r in v['owners'].items()}==self.final_owners,'Owner freeze identities')
            require(tuple(r['record_id'] for r in v['training_complete'])==tuple(self.training_complete[a] for a in C.ARMS),
                    'Both actual training-complete originals')
            self.freeze=rid
        elif label=='validation.arm_complete':
            arm=v['arm'];require(self.freeze is not None and arm not in self.validation_results,
                    'One validation summary per frozen arm')
            before=self.commits[v['before_original']['record_id']]
            after=self.commits[v['after_original']['record_id']]
            require(before['arm']==after['arm']==arm and before['split']==after['split']=='validation'
                    and before['row_ids']==after['row_ids']==v['row_ids']==validation_ids(),
                    'Validation exact arm, cohort and complete row order')
            require(all(x==0.0 for x in before['owner'].values) and
                    after['owner_pin']==self.owners[self.final_owners[arm]]['owner_pin'],
                    'Validation uses original zero owner and frozen final owner')
            for name,item in (('before',before),('after',after)):
                require(A.word_equal((v[name]['ndu'],v[name]['hard']),(item['ndu'],item['hard']))
                        and v[name]['owner_pin']==item['owner_pin'],'Validation summary original words')
                require(A.word_equal(v[name+'_metric_words'].values,item['metric_summary_words'].values),
                        'Complete validation row summaries retain original metric words')
            require(v['used_for_selection'] is False,'Validation cannot select a candidate')
            self.validation_results[arm]=v
        elif label=='complete_experiment_result':
            require(self.result is None and v['source_manifest_sha256']==self.manifest,'One actual complete result')
            self.result=v
        elif label=='admission.failure':
            raise ValueError('Preserved original admission failure')
        elif label not in ('frozen_protocol','preregistered_public_cohorts','train.rows_ready',
                           'validation.rows_ready'):
            raise ValueError('Unknown snapshot label')

    def returned(self,rid,label,q,v):
        self.counts[label]+=1
        if label in ('public.training_row','public.validation_row'):
            validation=label.endswith('validation_row');kind='validation' if validation else 'train'
            if validation:
                require(self.freeze is not None and q['training_freeze_original']['record_id']==self.freeze,
                        'Validation construction requires the original two-arm freeze')
                require((q['pattern'],q['index'],q['counts']) in tuple((p,k,c) for p in C.VALIDATION_PATTERNS
                        for k,c in enumerate(C.VALIDATION_COUNTS)),'Preregistered progress identity')
                require(v['progress_counts']==q['counts'] and v['warmup_n']==4,'Fixed validation warmup')
            else:
                require(q['pattern'].bit_count()%2==0 and v['split']=='train','Even-parity training only')
            expected=validation_ids() if validation else train_ids()
            ordinal=len(self.row_order[kind])
            require(ordinal<48 and v['row_id']==expected[ordinal],'Complete ordered unique public row')
            require(v['pattern']==q['pattern'] and v['prefix']==q['index' if validation else 'prefix'],
                    'Actual row input/return identifiers')
            self.row_order[kind].append(v['row_id']);self.rows[rid]=v
        elif label=='actor.row_forward':
            row=self.rows[q['row_original']['record_id']]
            owner=self.owners[q['owner_original']['record_id']]
            theta=finite_vector(q['theta'],115)
            require(A.word_equal(theta,owner['theta'].values) and q['arm']==owner['arm'],'Current original owner input')
            ga=A.admit_graph(row,theta,q['arm'],v)
            b=self.batches.setdefault(q['batch_id'],{'owner':q['owner_original'],'arm':q['arm'],
                'phase':q['phase'],'rows':[],'graphs':[],'metrics':[],'ng':[],'hg':[],
                'ga':[],'ma':[],'ndu_values':[],'hard_values':[],'metric_words':[]})
            require(b['owner']==q['owner_original'] and q['ordinal']==len(b['rows']) and len(b['rows'])<48,
                    'Batch owner and unique row order')
            b['rows'].append(row['row_id']);b['graphs'].append(rid);b['ga'].append(ga);b['ndu_values'].append(v['net_value'])
            self.last_graph=(rid,q,row,v,ga);self.last_metric=None
        elif label=='actor.hard_path_metrics':
            gid,gq,row,graph,ga=self.last_graph
            require(q['forward_original']['record_id']==gid and q['batch_id']==gq['batch_id'],
                    'Hard metrics must consume the same fresh graph')
            ma=A.admit_metrics(row,graph,v);template=(ga['terminal_graph'],ma['terminal_fee_table'])
            if row['row_id'] in self.templates:
                require(self.templates[row['row_id']]==template,'All-owner fixed hard terminals/fees')
            else:
                self.templates[row['row_id']]=template
            b=self.batches[q['batch_id']];b['metrics'].append(rid);b['ma'].append(ma)
            b['hard_values'].append(v['external_hard_net_CE'])
            b['metric_words'].extend(v[k] for k in ('recursive_training_NDU','external_hard_net_CE',
                'expected_hard_quality','expected_refinements','expected_actor_calls'))
            self.last_metric=(rid,v)
        elif label in ('actor.row_reverse','actor.hard_policy_gradient'):
            gid,gq,row,graph,ga=self.last_graph
            require(q['forward_original']['record_id']==gid and row['row_id'] in train_ids(),
                    'Reverse may only consume a fresh training graph')
            finite_vector(v['gradient'],115)
            require(v['row_id']==row['row_id'] and v['arm']==gq['arm'],'Reverse row/arm binding')
            if label.endswith('row_reverse'):
                require(q['root_seed']==1.0,'Original NDU row root seed')
                finite_vector(v['decision_bars'],100);finite_vector(v['all_node_value_bars'],21)
                self.batches[q['batch_id']]['ng'].append(rid)
            else:
                require(q['hard_metrics_original']['record_id']==self.last_metric[0],'Same full path table')
                for name in ('path_prior','path_posterior','path_log_bars'):
                    finite_vector(v[name],21)
                require(tuple(v['node_bars'])==('','0','1','2','3'),'All five policy sites')
                for bars in v['node_bars'].values():
                    for name in ('selected_log_path_bars','policy_logit_bars','affine_bars'):
                        finite_vector(bars[name],5)
                require(v['all_five_decision_nodes_included'] is True
                        and v['denominator_log_mass_branch_retained'] is True,'Both path-law branches declared')
                self.batches[q['batch_id']]['hg'].append(rid)
        elif label in ('actor.ndu_context','actor.hard_context'):
            b=self.batches[q['batch_id']];hard=label.endswith('hard_context')
            require(q['rows']==tuple(b['rows']) and len(b['rows'])==48 and len(set(b['rows']))==48,
                    'Full unique original context order')
            key='hard_metrics_originals' if hard else 'forward_originals'
            require(tuple(r['record_id'] for r in q[key])==tuple(b['metrics' if hard else 'graphs']),
                    'Complete context input references')
            require(tuple(r['record_id'] for r in q['gradient_originals'])==tuple(b['hg' if hard else 'ng']),
                    'Complete context gradient references')
            require(A.word_equal(finite_vector(v['values'],48),b['hard_values' if hard else 'ndu_values']),
                    'Original context values are the recorded row outputs')
            require(all(x>0.0 for x in finite_vector(v['posterior'],48)) and math.isfinite(v['objective']),
                    'Original finite context and positive posterior')
            if q['gradient']:
                finite_vector(v['gradient'],115)
            else:
                require('gradient' not in v,'No concealed validation/trial reverse')
            self.contexts[rid]=v;b['hard_context' if hard else 'ndu_context']=rid
        elif label=='batch.commit':
            b=self.batches[q['batch_id']];owner=self.owners[q['owner_original']['record_id']]
            require(q['kind'] in ('CENTER','TRIAL','FD','VALIDATION'),'Fixed batch kind')
            require(q['gradient']==(q['kind']=='CENTER'),'Only training centers have reverse calls')
            expected_rows=validation_ids() if q['kind']=='VALIDATION' else train_ids()
            require(q['rows']==expected_rows and q['split']==('validation' if q['kind']=='VALIDATION' else 'train'),
                    'No validation-driven model selection')
            expected=A.commit_batch(arm=q['arm'],phase=q['phase'],split=q['split'],
                theta=owner['theta'].values,row_ids=expected_rows,source_manifest=self.manifest,
                graph_checks=b['ga'],metric_checks=b['ma'],graph_refs=q['forward_originals'],
                metric_refs=q['hard_metrics_originals'],ndu=self.contexts[b['ndu_context']],
                ndu_ref=q['ndu_context'],hard=self.contexts[b['hard_context']],hard_ref=q['hard_context'],
                gradient=q['gradient'],metric_words=b['metric_words'])
            require(A.value_pin(expected)==A.value_pin(v),'Complete batch commit reconstructs from saved originals')
            require(q['ndu_context']['record_id']==b['ndu_context'] and q['hard_context']['record_id']==b['hard_context'],
                    'Exact original two-context association')
            require(tuple(r['record_id'] for r in q['forward_originals'])==tuple(b['graphs'])
                    and tuple(r['record_id'] for r in q['hard_metrics_originals'])==tuple(b['metrics']),
                    'Full batch graph/metric references')
            self.commits[rid]=v;self.commit_requests[rid]=q;b['kind']=q['kind'];b['commit']=rid
            if q['kind']=='CENTER' and q['phase']=='initial':
                require(q['arm'] not in self.initial_commits and all(x==0.0 for x in v['owner'].values),
                        'Unique actual zero-owner training baseline')
                self.initial_commits[q['arm']]=rid
        elif label=='control.strict_common_direction':
            center=self.commits[q['center_original']['record_id']];arm=q['arm']
            require(self.freeze is None and q['owner_original']['record_id']==self.current_owner[arm],
                    'Direction precedes validation and uses last accepted owner')
            require(center['split']=='train' and center['row_ids']==train_ids(),'Direction training scope')
            require(center['owner_pin']==self.owners[q['owner_original']['record_id']]['owner_pin'],
                    'Direction current center and current owner agree')
            previous=self.rounds[arm]
            require(q['iteration']==len(previous) and len(previous)<C.ITERATIONS,'Exact iteration ordinal/cap')
            if previous:
                require(any(self.gates[g][1]['accepted'] for g in self.round_gates[previous[-1]]),
                        'No later iteration after a HOLD')
            for key,other in (('before','owner'),('ndu_gradient','ndu_gradient'),('hard_gradient','hard_gradient')):
                require(A.word_equal(v[key].values,center[other].values),'Direction exact original inputs')
            if v['status']=='DIRECTION_PROPOSED':
                d=finite_vector(v['direction'],115);g=v['ndu_gradient'].values;h=v['hard_gradient'].values
                gd=math.fsum(x*y for x,y in zip(g,d));hd=math.fsum(x*y for x,y in zip(h,d))
                require(A.word_equal((gd,hd),(v['ndu_dot'],v['hard_dot'])),'Saved directional dot relations')
                require(gd>0 and (hd>0 if any(x!=0.0 for x in h) else hd==0.0),'Strict common direction sign')
                d2=math.fsum(x*x for x in d);require(d2==v['direction_squared_norm'] and d2>0.0,'Saved d squared norm')
                first,second=finite_vector(v['steps'],2)
                require(0.0<first<=C.MAX_STEP and 0.0<=second<=first/2.0,'Two fixed candidate step bounds')
                distances=[(P.BOX-x)/y if y>0 else (-P.BOX-x)/y
                           for x,y in zip(v['before'].values,d) if y!=0.0]
                require(A.word_equal((first,),(min(C.MAX_STEP,min(distances)/2.0),)),
                        'First proposal fixed forward box-distance formula')
                expected_second=(min(first/2,(1-C.ARMIJO)*gd/(C.REFERENCE_LJ*d2),hd/(C.REFERENCE_LH*d2))
                                 if any(x!=0.0 for x in h) else first/2)
                require(A.word_equal((second,),(expected_second,)),'Second proposal fixed reference formula')
                for step,theta in zip((first,second),v['owners']):
                    expected=tuple(x+step*y for x,y in zip(v['before'].values,d))
                    require(A.word_equal(theta.values,expected),'Saved direction/step owner construction')
                eligible=tuple(step>0.0 and all(math.isfinite(x) and abs(x)<=P.BOX for x in theta.values)
                               and not A.word_equal(theta.values,v['before'].values)
                               for step,theta in zip((first,second),v['owners']))
                eligible=(eligible[0],eligible[1] and not A.word_equal(v['owners'][0].values,v['owners'][1].values))
                require(v['candidate_eligible']==eligible and eligible[0] is True,
                        'Only actual representable, distinct owner words are eligible')
            else:
                require(v['status'].startswith('HOLD_'),'Named conservative HOLD reason')
            self.directions[rid]=(q,v)
            self.rounds[arm].append(rid);self.round_gates[rid]=[]
        elif label=='control.candidate_gate':
            initial=self.commits[q['initial_original']['record_id']]
            current=self.commits[q['current_original']['record_id']]
            trial=self.commits[q['trial_original']['record_id']]
            p=self.directions[q['direction_original']['record_id']][1];j=q['candidate_index']
            dq=self.directions[q['direction_original']['record_id']][0]
            prior_gates=self.round_gates[q['direction_original']['record_id']]
            require(j==len(prior_gates) and j<2 and not any(self.gates[g][1]['accepted'] for g in prior_gates),
                    'Only ordered first-acceptable candidate, at most two')
            require(q['initial_original']['record_id']==self.initial_commits[q['arm']]
                    and q['current_original']==dq['center_original'] and q['arm']==dq['arm'],
                    'Gate actual initial/current/direction references')
            require(current['owner_pin']==self.owners[self.current_owner[q['arm']]]['owner_pin'],
                    'Gate current is the actual last adopted owner')
            A.admit_trial(initial,current,trial,p,j,train_ids())
            require(A.word_equal(trial['owner'].values,self.owners[q['candidate_owner_original']['record_id']]['theta'].values),
                    'Gate actual trial/owner snapshot')
            step=p['steps'].values[j];threshold=current['ndu']+C.ARMIJO*step*p['ndu_dot']
            predicates={'initial_hard_floor':trial['hard']>=initial['hard'],
                        'saved_word_Armijo':trial['ndu']>=threshold,
                        'strict_NDU_word_progress':trial['ndu']>current['ndu']}
            require(v['predicates']==predicates and v['accepted']==all(predicates.values()),'Actual finite gate predicates')
            require(A.word_equal((threshold,),(v['threshold'],)),'Actual rounded Armijo threshold')
            require(current['hard']>=initial['hard'] and current['ndu']>=initial['ndu'],'Current feasible sequence')
            require(v['new_validation_used'] is False and self.freeze is None,'No evaluation-dependent acceptance')
            for name,item in (('initial',initial),('current',current),('trial',trial)):
                require(A.word_equal(v['original_words'][name].values,(item['ndu'],item['hard'])),
                        'Gate complete original objective words')
            if v['accepted']:
                self.current_owner[q['arm']]=q['candidate_owner_original']['record_id']
                self.accepted[q['arm']].append(rid)
            self.gates[rid]=(q,v)
            prior_gates.append(rid)
        elif label=='qualification.initial_FD':
            center=self.commits[q['center_original']['record_id']]
            minus=self.commits[q['minus_original']['record_id']];plus=self.commits[q['plus_original']['record_id']]
            metric=q['metric'];g=center[metric+'_gradient'].values
            require(q['center_original']['record_id']==self.initial_commits[q['arm']],
                    'FD is only at the original zero owner')
            for sign,key in ((-1,'minus_original'),(1,'plus_original')):
                endpoint_request=self.commit_requests[q[key]['record_id']]
                endpoint_owner=self.owners[endpoint_request['owner_original']['record_id']]
                require(endpoint_owner['sign']==sign and endpoint_owner['direction_index']==q['direction_index']
                        and endpoint_owner['arm']==q['arm'],'Fixed actual FD endpoint association')
                require(A.word_equal(v['direction'].values,endpoint_owner['direction'].values),
                        'FD report original direction matches its endpoint owners')
            require(A.word_equal(v['gradient'].values,g),'FD uses the original complete context gradient')
            require(v['plus']==plus[metric] and v['minus']==minus[metric] and v['h']==P.FD_STEP,'Original FD endpoint words')
            analytic=math.fsum(a*b for a,b in zip(g,v['direction'].values))
            difference=(v['plus']-v['minus'])/(2*P.FD_STEP)
            error=abs(analytic-difference);tol=P.FD_ATOL+P.FD_RTOL*max(abs(analytic),abs(difference))
            require(A.word_equal((analytic,difference,error,tol),(v['analytic'],v['finite_difference'],v['absolute_error'],v['tolerance']))
                    and v['passed']==(error<=tol) and v['passed'] is True,'Saved fixed FD comparison')
            self.fd_reports.append(rid)
            self.fd_requests[rid]=q
        elif label in ('baseline.preentry_stop','baseline.fixed_schedule'):
            require(self.freeze is not None and q['training_freeze_original']['record_id']==self.freeze,'Baseline after training freeze')
            row=self.rows[q['row_original']['record_id']];require(row['row_id'] in validation_ids(),'Baseline validation rows')
            require(q['fixed_schedule']==C.FIXED_SCHEDULE and v['actor_calls']==0,'Fixed previously selected actor-free baseline')
            require(v['row_id']==row['row_id'],'Baseline row identity')
            if label.endswith('fixed_schedule'):
                require(v['actions']==C.FIXED_SCHEDULE and v['refinements']==1,'No new schedule selection')
            else:
                require(v['refinements']==0,'Pre-entry Stop has no new refinement')
            self.baseline_rows[rid]=v
        elif label=='baseline.context':
            require(q['row_ids']==validation_ids() and len(q['row_originals'])==48,'Full baseline context')
            items=[self.baseline_rows[r['record_id']] for r in q['row_originals']]
            require(tuple(x['row_id'] for x in items)==validation_ids(),'Baseline original row order')
            require(A.word_equal(v['row_recursive'].values,tuple(x['recursive_training_NDU'] for x in items))
                    and A.word_equal(v['row_external'].values,tuple(x['external_hard_net_CE'] for x in items)),
                    'Baseline context uses full original saved row values')
            self.baselines[q['label']]=rid
            self.baseline_results[q['label']]=v
        else:
            raise ValueError('Unregistered retained primitive')
        self.checked_records+=1

    def finish(self):
        require(self.row_order['train']==list(train_ids()) and self.row_order['validation']==list(validation_ids()),
                'All 96 preregistered rows')
        require(self.result is not None and self.result['passed'] is True and self.result['protocol_complete'] is True,
                'Actual complete result is present')
        require(self.result['call_counts']==self.counts,'Actual per-label counts match full decoded stream')
        require(self.counts['qualification.initial_FD']==8 and set(self.baselines)=={'preentry_stop','fixed_schedule'},
                'All finite qualification reports and fixed baselines')
        kinds=[b['kind'] for b in self.batches.values()]
        require(tuple(kinds)==self.result['batch_kinds'] and kinds.count('FD')==8 and kinds.count('VALIDATION')==4,
                'Full branch-dependent batch ledger')
        require(kinds.count('CENTER')==self.counts['control.strict_common_direction'],'One direction per center')
        require(self.counts['actor.row_reverse']==48*kinds.count('CENTER')
                and self.counts['actor.hard_policy_gradient']==self.counts['actor.row_reverse'],
                'Both gradients at every complete center')
        require(self.counts['actor.row_forward']==48*len(kinds)
                and self.counts['actor.hard_path_metrics']==self.counts['actor.row_forward'],
                'No rollout/path metric omitted')
        require(self.result['new_validation_used_for_selection'] is False,'No validation selection')
        require(set(self.result['arms'])==set(C.ARMS) and set(self.validation_results)==set(C.ARMS),
                'Both complete arm summaries are present')
        for arm in C.ARMS:
            expected={**self.training_results[arm],'validation':self.validation_results[arm]}
            require(A.value_pin(self.result['arms'][arm])==A.value_pin(expected),
                    'Final arm result exactly joins original training and validation summaries')
        require(set(self.result['baselines'])==set(self.baselines),'Both fixed baseline results')
        for label,rid in self.baselines.items():
            item=self.result['baselines'][label]
            require(item['original']['record_id']==rid and
                    A.value_pin(item['result'])==A.value_pin(self.baseline_results[label]),
                    'Final baseline result is the exact retained context return')
        return {'complete_semantic_readback':True,'returned_records':self.checked_records,
                'call_counts':self.counts,'batches':len(kinds),'center_batches':kinds.count('CENTER'),
                'accepted_updates':{a:len(self.accepted[a]) for a in C.ARMS},
                'scope':'saved complete originals and elementary relations, no new primitive evaluation'}

def open_regular(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    st=os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
        os.close(fd);raise ValueError('Owned single-link regular original required')
    return fd,st

def readback(root,manifest,guard=lambda:None):
    root=Path(root);fd,st=open_regular(root/'INDEX.json')
    with os.fdopen(fd,'rb') as f:
        require(st.st_size<=C.INDEX_CAP,'Index byte cap');data=f.read(C.INDEX_CAP+1)
        require(len(data)==st.st_size and not f.read(1),'Index EOF')
        after=os.fstat(f.fileno())
    require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'Stable complete index descriptor')
    index=json.loads(data);require(json_bytes(index)==data,'Canonical complete index bytes')
    entries=index['entries'];require(len(entries)<=C.MAX_FRAMES,'Frame cap')
    semantic=Semantic(manifest);errors=[];pending={};seen_calls=0;events={};labels={k:0 for k in C.CALL_CAPS}
    complete_hash=hashlib.sha256();raw_hash=hashlib.sha256();offset=0;raw_bytes=0;snapshots=0;typed_ok=0
    semantic_active=True
    fd,st=open_regular(root/'RETURNS.bin')
    require(st.st_size<=C.RECORDS_CAP,'Original stream byte cap')
    with os.fdopen(fd,'rb') as f:
        for rid,(at,size,digest) in enumerate(entries):
            guard()
            require(type(size) is int and 16<=size<=C.SNAPSHOT_BYTES,'Bounded complete frame size')
            frame=f.read(size);complete_hash.update(frame)
            try:
                require(at==offset and len(frame)==size and hashlib.sha256(frame).hexdigest()==digest,'Full frame SHA/offset/length')
                hn,rn=struct.unpack('<QQ',frame[:16]);require(16+hn+rn==size,'Exact typed framing')
                hb=frame[16:16+hn];raw=frame[16+hn:];header=json.loads(hb)
                require(json_bytes(header)==hb and type(header) is list and len(header)==5,'Canonical typed header')
                event,label,cid,refs,encoded=header
                require(all(type(i) is int and 0<=i<rid for i in refs),'Earlier durable reference IDs')
                validate_encoded(encoded,raw,rid);raw_hash.update(raw);raw_bytes+=len(raw);typed_ok+=1
                value=decode(encoded,raw,entries)
                events[event]=events.get(event,0)+1
                if event=='snapshot':
                    snapshots+=1;require(cid is None and snapshots<=C.SNAPSHOT_CAP,'Snapshot schema/count')
                    if semantic_active:semantic.snapshot(rid,label,value)
                elif event=='request':
                    require(label in C.CALL_CAPS and type(cid) is int and cid==seen_calls and not pending,'Sequential original request')
                    require(size<=C.CALL_CAPS[label][1],'Per-label request byte bound')
                    labels[label]+=1;require(labels[label]<=C.CALL_CAPS[label][0],'Per-label call bound')
                    pending[cid]=(label,value,rid);seen_calls+=1
                elif event in ('return','failed'):
                    require(cid in pending and pending[cid][0]==label,'Matching original request/return')
                    old_label,request,request_rid=pending.pop(cid)
                    require(refs==[request_rid],'Exact return-to-request parent')
                    require(size<=(C.CALL_CAPS[label][2] if event=='return' else 65536),'Per-label return/failure byte bound')
                    if event=='failed':
                        errors.append({'record_id':rid,'label':label,'original_failure':value});semantic_active=False
                    elif semantic_active:
                        semantic.returned(rid,label,request,value)
                else:
                    raise ValueError('Unknown original event')
            except BaseException as exc:
                if len(errors)<32:
                    errors.append({'record_id':rid,'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
                semantic_active=False
            offset+=len(frame)
        tail=0
        while True:
            guard();part=f.read(1024**2)
            if not part:break
            tail+=len(part);complete_hash.update(part)
        after=os.fstat(f.fileno())
    require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'Original stream stable descriptor')
    if tail or pending or index['failures'] or index['close_sync_error'] or index['unindexed_tail_bytes']:
        errors.append({'stage':'frontier','tail_bytes':tail,'open_calls':sorted(pending),
                       'original_failures':index['failures'],'original_close_error':index['close_sync_error']})
    require(offset==index['indexed_bytes'] and offset+tail==index['actual_stream_bytes']==st.st_size,'All stream bytes accounted')
    require(seen_calls==index['calls'] and labels==index['request_counts'],'Full actual request matrix')
    require(snapshots==index['snapshots'],'Exact snapshot count')
    require(sorted(pending)==sorted(int(x) for x in index['open_calls']),'Exact failed/open frontier')
    semantic_report=None
    if semantic_active:
        try:semantic_report=semantic.finish()
        except BaseException as exc:errors.append({'stage':'semantic_finish','type':type(exc).__name__,'message':str(exc)})
    if semantic_report is not None:
        require(semantic.counts==index['return_counts'],'Full actual return count ledger')
    return {'schema':'ndu.hard-floor.full-inert-readback.v1','passed':not errors and semantic_report is not None,
            'frames':len(entries),'typed_frames_verified':typed_ok,'calls':seen_calls,'events':events,
            'bytes':st.st_size,'stream_sha256':complete_hash.hexdigest(),'raw_word_bytes':raw_bytes,
            'raw_word_sha256':raw_hash.hexdigest(),'EOF_checked':True,'errors':errors,
            'semantic':semantic_report,'external_normal_must_be_verified_separately':True,
            'new_model_gradient_CE_FD_DP_calls':0}

"""Single fixed training matrix. No candidate work is performed at import."""
import math
import traceback
import admission as A
import cohort
import contract as C
import control
import hard_gradient
import model
import protocol as P
from records import Vector

class Experiment:
    def __init__(self,store,source_manifest):
        self.store=store
        self.source_manifest=source_manifest
        self.rows={}
        self.row_refs={}
        self.terminal_templates={}
        self.batch_kinds=[]
        self.batch_counter=0
        self.direction_count=0
        self.gate_count=0
        self.check_count=0

    def audit(self,name,fn,refs=()):
        try:
            value=fn()
            if value is False:
                raise AssertionError(name)
        except BaseException as exc:
            self.store.snapshot('admission.failure',{'name':name,'type':type(exc).__name__,
                'message':str(exc),'traceback':traceback.format_exc()},references=refs)
            raise
        self.check_count+=1
        return value

    def owner(self,label,arm,theta,**extra):
        item={'arm':arm,'theta':Vector(tuple(theta)),'owner_pin':A.owner_pin(theta),**extra}
        refs=tuple(v for v in extra.values() if isinstance(v,dict) and set(v)=={'record_id','bytes','sha256','durable'})
        ref=self.store.snapshot(label,item,references=refs)
        return item,ref

    def batch(self,rows,owner,owner_ref,arm,phase,split,kind,gradient=False):
        theta=owner['theta'].values
        row_ids=tuple(r['row_id'] for r in rows)
        expected=cohort.training_ids() if split=='train' else cohort.validation_ids()
        self.audit('frozen_unique_row_order',lambda:row_ids==expected and len(set(row_ids))==48,(owner_ref,))
        batch_id=f'b{self.batch_counter:03d}'
        self.batch_counter+=1
        self.batch_kinds.append(kind)
        values=[];hvalues=[];ngrad=[];hgrad=[];grefs=[];mrefs=[];nrefs=[];hrefs=[]
        graph_checks=[];metric_checks=[];metric_words=[]
        for ordinal,row in enumerate(rows):
            rr=self.row_refs[row['row_id']]
            graph,gr=self.store.call('actor.row_forward',
                {'batch_id':batch_id,'ordinal':ordinal,'arm':arm,'phase':phase,
                 'row_original':rr,'owner_original':owner_ref,'theta':Vector(theta)},
                lambda row=row:model.forward(row,theta,arm),references=(rr,owner_ref))
            ga=self.audit('complete_graph_owner_and_input',lambda:A.admit_graph(row,theta,arm,graph),(rr,owner_ref,gr))
            item,mr=self.store.call('actor.hard_path_metrics',
                {'batch_id':batch_id,'row_original':rr,'forward_original':gr},
                lambda row=row,graph=graph:model.metrics(row,graph),references=(rr,gr))
            ma=self.audit('fixed_terminal_and_full_path_fees',lambda:A.admit_metrics(row,graph,item),(rr,gr,mr))
            template=(ga['terminal_graph'],ma['terminal_fee_table'])
            if row['row_id'] in self.terminal_templates:
                self.audit('terminal_fee_words_independent_of_owner',
                    lambda:self.terminal_templates[row['row_id']][0]==template,(gr,mr))
            else:
                self.terminal_templates[row['row_id']]=(template,(gr,mr))
            graph_checks.append(ga);metric_checks.append(ma);grefs.append(gr);mrefs.append(mr)
            values.append(graph['net_value']);hvalues.append(item['external_hard_net_CE'])
            metric_words.extend(item[k] for k in ('recursive_training_NDU','external_hard_net_CE',
                'expected_hard_quality','expected_refinements','expected_actor_calls'))
            if gradient:
                ng,nr=self.store.call('actor.row_reverse',
                    {'batch_id':batch_id,'forward_original':gr,'root_seed':1.0},
                    lambda graph=graph:model.reverse(graph),references=(gr,))
                hg,hr=self.store.call('actor.hard_policy_gradient',
                    {'batch_id':batch_id,'forward_original':gr,'hard_metrics_original':mr},
                    lambda graph=graph,item=item:hard_gradient.row_gradient(graph,item),references=(gr,mr))
                self.audit('finite_complete_gradients',lambda:
                    len(ng['gradient'].values)==115 and len(hg['gradient'].values)==115
                    and all(math.isfinite(x) for x in ng['gradient'].values+hg['gradient'].values),(nr,hr))
                ngrad.append(ng['gradient'].values);hgrad.append(hg['gradient'].values)
                nrefs.append(nr);hrefs.append(hr)
        ndu,ncr=self.store.call('actor.ndu_context',
            {'batch_id':batch_id,'rows':row_ids,'forward_originals':tuple(grefs),
             'gradient_originals':tuple(nrefs),'owner_original':owner_ref,'gradient':gradient},
            lambda:model.aggregate(values,ngrad if gradient else None),references=tuple(grefs+nrefs)+(owner_ref,))
        hard,hcr=self.store.call('actor.hard_context',
            {'batch_id':batch_id,'rows':row_ids,'hard_metrics_originals':tuple(mrefs),
             'gradient_originals':tuple(hrefs),'owner_original':owner_ref,'gradient':gradient},
            lambda:model.aggregate(hvalues,hgrad if gradient else None),references=tuple(mrefs+hrefs)+(owner_ref,))
        result,ref=self.store.call('batch.commit',
            {'batch_id':batch_id,'kind':kind,'arm':arm,'phase':phase,'split':split,'rows':row_ids,
             'owner_original':owner_ref,'ndu_context':ncr,'hard_context':hcr,
             'forward_originals':tuple(grefs),'hard_metrics_originals':tuple(mrefs),'gradient':gradient},
            lambda:A.commit_batch(arm=arm,phase=phase,split=split,theta=theta,row_ids=row_ids,
                source_manifest=self.source_manifest,graph_checks=graph_checks,metric_checks=metric_checks,
                graph_refs=grefs,metric_refs=mrefs,ndu=ndu,ndu_ref=ncr,hard=hard,hard_ref=hcr,
                gradient=gradient,metric_words=metric_words),
            references=(owner_ref,ncr,hcr)+tuple(grefs+mrefs))
        return result,ref

    def initial_fd(self,train,owner,owner_ref,arm,center,center_ref):
        refs=[]
        for direction_index in (0,1):
            fixed=control.fixed_direction(direction_index)
            ends={}
            for sign in (-1,1):
                theta=tuple(x+sign*P.FD_STEP*d for x,d in zip(owner['theta'].values,fixed))
                eo,er=self.owner('owner.fixed_FD',arm,theta,parent_original=owner_ref,
                    direction=Vector(fixed),direction_index=direction_index,sign=sign,h=P.FD_STEP)
                ends[sign]=self.batch(train,eo,er,arm,f'fd{direction_index}.{sign}',
                                     'train','FD',gradient=False)
            for metric,gkey in (('ndu','ndu_gradient'),('hard','hard_gradient')):
                fd,fr=self.store.call('qualification.initial_FD',
                    {'arm':arm,'metric':metric,'direction_index':direction_index,
                     'center_original':center_ref,'minus_original':ends[-1][1],'plus_original':ends[1][1]},
                    lambda metric=metric,gkey=gkey:control.fd_report(center[gkey].values,fixed,
                        ends[1][0][metric],ends[-1][0][metric],metric),
                    references=(center_ref,ends[-1][1],ends[1][1]))
                self.audit('fixed_initial_direction_FD',lambda:fd['passed'] is True,(fr,))
                refs.append(fr)
        return tuple(refs)

    @staticmethod
    def brief(batch):
        return {'ndu':batch['ndu'],'hard':batch['hard'],'owner_pin':batch['owner_pin']}

    def train_arm(self,arm,train):
        owner,oref=self.owner('owner.initial',arm,(0.0,)*115,zero_origin=True)
        zero_ref=oref
        initial,iref=self.batch(train,owner,oref,arm,'initial','train','CENTER',gradient=True)
        current,cref=initial,iref
        fd_refs=self.initial_fd(train,owner,oref,arm,initial,iref)
        history=[{'iteration':-1,'batch_original':iref,**self.brief(initial)}]
        trials=[]
        reason='MAX_ITERATIONS_FEASIBLE'
        for iteration in range(C.ITERATIONS):
            if iteration:
                fresh,fref=self.batch(train,owner,oref,arm,f'center{iteration}',
                                      'train','CENTER',gradient=True)
                self.audit('same_owner_fresh_center_words',lambda:
                    A.word_equal((fresh['ndu'],fresh['hard']),(current['ndu'],current['hard']))
                    and fresh['owner_pin']==current['owner_pin'],(cref,fref))
                current,cref=fresh,fref
            proposal,pref=self.store.call('control.strict_common_direction',
                {'arm':arm,'iteration':iteration,'owner_original':oref,'center_original':cref},
                lambda:control.direction(owner['theta'].values,current['ndu_gradient'].values,
                                         current['hard_gradient'].values),references=(oref,cref))
            self.direction_count+=1
            if proposal['status']!='DIRECTION_PROPOSED':
                reason=proposal['status']
                trials.append({'iteration':iteration,'direction_original':pref,'reason':reason})
                break
            accepted=False
            for candidate_index in (0,1):
                co,cr=self.owner('owner.candidate',arm,proposal['owners'][candidate_index].values,
                    direction_original=pref,parent_original=oref,candidate_index=candidate_index,
                    step=proposal['steps'].values[candidate_index],
                    eligible=proposal['candidate_eligible'][candidate_index],
                    skip_reason=proposal['candidate_skip_reasons'][candidate_index])
                if not proposal['candidate_eligible'][candidate_index]:
                    trials.append({'iteration':iteration,'candidate_index':candidate_index,
                        'owner_original':cr,'reason':proposal['candidate_skip_reasons'][candidate_index],
                        'rollout_executed':False})
                    continue
                trial,tref=self.batch(train,co,cr,arm,f'trial{iteration}.{candidate_index}',
                                      'train','TRIAL',gradient=False)
                def evaluate_gate():
                    A.admit_trial(initial,current,trial,proposal,candidate_index,cohort.training_ids())
                    return control.gate(initial,current,trial,proposal,candidate_index)
                gate,gref=self.store.call('control.candidate_gate',
                    {'arm':arm,'iteration':iteration,'candidate_index':candidate_index,
                     'initial_original':iref,'current_original':cref,'trial_original':tref,
                     'direction_original':pref,'candidate_owner_original':cr},evaluate_gate,
                    references=(iref,cref,tref,pref,cr))
                self.gate_count+=1
                trials.append({'iteration':iteration,'candidate_index':candidate_index,
                    'owner_original':cr,'batch_original':tref,'gate_original':gref,
                    'rollout_executed':True,'accepted':gate['accepted'],'reason':gate['reason']})
                if gate['accepted']:
                    owner,oref=co,cr;current,cref=trial,tref
                    history.append({'iteration':iteration,'batch_original':cref,'gate_original':gref,
                                    **self.brief(current)})
                    accepted=True
                    break
            if not accepted:
                reason='HOLD_ALL_PREDECLARED_CANDIDATES_REJECTED_OR_UNREPRESENTABLE'
                break
        frozen,fr=self.owner('owner.final',arm,owner['theta'].values,
            chosen_original=oref,training_batch_original=cref,validation_not_yet_constructed=True)
        result={'arm':arm,'status':reason,'initial_original':iref,'after_train_original':cref,
            'initial_owner_original':zero_ref,'final_owner_original':fr,
            'accepted_updates':len(history)-1,'history':tuple(history),'trials':tuple(trials),
            'fixed_FD_originals':fd_refs,'before_train':self.brief(initial),
            'after_train':self.brief(current),'hard_floor_scope':'training saved metrics only',
            'HOLD_not_global_nonimprovability':True}
        rr=self.store.snapshot('training.arm_complete',result,references=(iref,cref,fr)+fd_refs)
        return {'result':result,'ref':rr,'owner':frozen,'owner_ref':fr,'zero_owner_ref':zero_ref}

    def expected_counts(self):
        batches=len(self.batch_kinds)
        centers=self.batch_kinds.count('CENTER')
        return {'public.training_row':48,'public.validation_row':48,
                'actor.row_forward':48*batches,'actor.row_reverse':48*centers,
                'actor.hard_path_metrics':48*batches,'actor.hard_policy_gradient':48*centers,
                'actor.ndu_context':batches,'actor.hard_context':batches,'batch.commit':batches,
                'control.strict_common_direction':self.direction_count,
                'control.candidate_gate':self.gate_count,'qualification.initial_FD':8,
                'baseline.preentry_stop':48,'baseline.fixed_schedule':48,'baseline.context':2}

    def run(self):
        self.store.snapshot('frozen_protocol',C.declaration())
        self.store.snapshot('preregistered_public_cohorts',cohort.preregistration())
        train=[]
        for pattern,prefix in cohort.training_spec():
            row,ref=self.store.call('public.training_row',{'pattern':pattern,'prefix':prefix},
                lambda pattern=pattern,prefix=prefix:model.make_row(pattern,prefix))
            self.rows[row['row_id']]=row;self.row_refs[row['row_id']]=ref;train.append(row)
        self.store.snapshot('train.rows_ready',{'row_ids':cohort.training_ids(),
            'originals':tuple(self.row_refs[x] for x in cohort.training_ids())},
            references=tuple(self.row_refs[x] for x in cohort.training_ids()))
        arms={arm:self.train_arm(arm,train) for arm in C.ARMS}
        frozen_ref=self.store.snapshot('both_training_owners_frozen',
            {'owners':{arm:arms[arm]['owner_ref'] for arm in C.ARMS},
             'training_complete':tuple(arms[arm]['ref'] for arm in C.ARMS),
             'new_validation_not_yet_constructed':True},
            references=tuple(arms[a]['owner_ref'] for a in C.ARMS)+tuple(arms[a]['ref'] for a in C.ARMS))
        validation=[]
        for pattern,index,counts in cohort.validation_spec():
            row,ref=self.store.call('public.validation_row',
                {'pattern':pattern,'index':index,'counts':counts,'training_freeze_original':frozen_ref},
                lambda pattern=pattern,index=index,counts=counts:cohort.make_validation(pattern,index,counts),
                references=(frozen_ref,))
            self.rows[row['row_id']]=row;self.row_refs[row['row_id']]=ref;validation.append(row)
        self.store.snapshot('validation.rows_ready',{'row_ids':cohort.validation_ids(),
            'originals':tuple(self.row_refs[x] for x in cohort.validation_ids()),'training_freeze_original':frozen_ref},
            references=tuple(self.row_refs[x] for x in cohort.validation_ids())+(frozen_ref,))
        for arm in C.ARMS:
            zero={'arm':arm,'theta':Vector((0.0,)*115),'owner_pin':A.owner_pin((0.0,)*115)}
            before,bref=self.batch(validation,zero,arms[arm]['zero_owner_ref'],arm,
                                   'validation_before','validation','VALIDATION')
            after,aref=self.batch(validation,arms[arm]['owner'],arms[arm]['owner_ref'],arm,
                                  'validation_after','validation','VALIDATION')
            validation_result={'arm':arm,'before':self.brief(before),'after':self.brief(after),
                'before_original':bref,'after_original':aref,
                'row_ids':cohort.validation_ids(),'before_metric_words':before['metric_summary_words'],
                'after_metric_words':after['metric_summary_words'],'used_for_selection':False}
            arms[arm]['result']={**arms[arm]['result'],'validation':validation_result}
            self.store.snapshot('validation.arm_complete',validation_result,references=(bref,aref))
        baselines={}
        for label in ('preentry_stop','fixed_schedule'):
            items=[];refs=[]
            for row in validation:
                rr=self.row_refs[row['row_id']]
                result,ref=self.store.call('baseline.'+label,
                    {'row_original':rr,'training_freeze_original':frozen_ref,'fixed_schedule':C.FIXED_SCHEDULE},
                    lambda row=row,label=label:model.stop(row) if label=='preentry_stop' else model.schedule(row,C.FIXED_SCHEDULE),
                    references=(rr,frozen_ref))
                items.append(result);refs.append(ref)
            result,ref=self.store.call('baseline.context',
                {'label':label,'row_ids':cohort.validation_ids(),'row_originals':tuple(refs)},
                lambda:model.metric_summary(items),references=tuple(refs))
            baselines[label]={'original':ref,'result':result}
        expected=self.expected_counts()
        self.audit('dynamic_complete_call_matrix',lambda:self.store.return_counts==expected)
        result={'schema':C.PROFILE,'passed':True,'protocol_complete':True,
                'training_hard_floor_is_not_validation_floor':True,
                'arms':{arm:arms[arm]['result'] for arm in C.ARMS},'baselines':baselines,
                'original_math_source':C.INHERITED,'source_manifest_sha256':self.source_manifest,
                'call_counts':expected,'batch_kinds':tuple(self.batch_kinds),
                'admission_checks':self.check_count,'new_validation_used_for_selection':False,
                'new_input_bits_untouched':False,'some_successor_raw_overlap_old_graph':True,
                'hard_guarantee':'saved-word training floor only; no true-CE interval proof',
                'no_new_DP_native_external_model_calls':True}
        ref=self.store.snapshot('complete_experiment_result',result,
            references=tuple(arms[a]['owner_ref'] for a in C.ARMS)+tuple(baselines[x]['original'] for x in baselines))
        return result,ref

"""Serialized original-score witnesses and a bounded complete four-ray cover."""
from fractions import Fraction
import gzip
import struct

import numpy as np
import ray_interval as R
import ordered_dp as D
from ray_search import Problem
from records import encoded, parsed, sha
from ray_records import jsonable


def midpoint(lo,hi):
    """Numerical midpoint proposal; exact word coverage does not rely on it."""
    if type(lo)is not int or type(hi)is not int or not 0<=lo<=hi<=R.ONE_KEY:
        raise ValueError('finite parameter interval')
    if lo==hi:return lo
    exact=(Fraction(R.parameter(lo))+Fraction(R.parameter(hi)))/2
    return max(lo,min(hi-1,R.key_of(float(exact))))


def quality(values,old):
    value=np.asarray(values,dtype='<f8');reference=np.asarray(old,dtype='<f8')
    delta_mean=float(np.mean(value))-float(np.mean(reference))
    worst=float(np.min(value-reference))
    return dict(delta_of_F64_means=delta_mean,worst_F64_world_delta=worst,
        mean_threshold=1e-8,maximum_world_loss=.05,
        passes_declared_GEN_gate=bool(delta_mean>1e-8 and worst>=-.05),
        all_worlds_F64_nondecreasing=bool(worst>=0),
        gate_scope='New explicit32-world application of old16-selection-world threshold values; no fresh qualification')


class ActualProblem(Problem):
    def __init__(self,fit,base,endpoints,worlds,modules,store,work,budget,strict_call):
        dc,vg,exact=modules
        parent=dc.head(base)
        self.fit,self.base,self.data,self.modules,self.store=fit,base,worlds,modules,store
        self.strict_call=strict_call
        self.point_count=0
        self.old_values=[x['report']['utility'] for x in worlds]
        raw=gzip.compress(encoded(base),mtime=0)
        path,_=store.begin(0,dict(kind='BASELINE_KEEP'),parent,raw)
        saved=parsed(gzip.decompress(path.read_bytes()))
        if encoded(saved)!=encoded(base) or dc.head(saved).tobytes()!=parent.tobytes():
            raise ValueError('stored incumbent model roundtrip')
        reports=[]
        for item in worlds:
            index=item['world_index'];h=item['h'];graph=item['graph']
            score,belief,logits=store.call('baseline_original_strict',lambda:strict_call(dc.head(saved),h),
                lambda x:store.arrays('W'+str(index)+'_SCORE.npz',dict(world_index=index),dict(scores=x[0],belief=x[1],logits=x[2])))
            if score.tobytes()!=item['score'].tobytes():
                raise ValueError('current full six-score baseline words differ from sealed calibration')
            report,detail=store.call('baseline_original_evaluate',lambda:vg.evaluate(graph,score,item['detail']['occupancy']),
                lambda x:store.arrays('W'+str(index)+'_POLICY.npz',dict(world_index=index,report=x[0]),
                    {k:x[1][k] for k in ('actions','values','occupancy','raw_gap')}))
            if any(detail[k].tobytes()!=item['detail'][k].tobytes() for k in ('actions','values','occupancy')):
                raise ValueError('whole baseline policy/value/occupancy differs from original')
            if float(report['utility']).hex()!=float(item['report']['utility']).hex():
                raise ValueError('incumbent report word')
            reports.append(dict(world_index=index,report=report,score_sha256=sha(score.tobytes()),
                actions_sha256=sha(detail['actions'].tobytes()),action_dtype=detail['actions'].dtype.str))
        super().__init__(parent,endpoints,[x['graph'] for x in worlds],[x['h'] for x in worlds],
            [x['score'] for x in worlds],[x['detail']['values'] for x in worlds],work,budget)
        self.best_objective=self.baseline
        self.incumbent=dict(point_index=0,ray=0,key=0,objective=self.baseline,head_sha256=sha(parent.tobytes()),
            worlds=reports,quality=quality(self.old_values,self.old_values),source_authenticated=True,
            original_strict_scores_replayed=True,original_evaluate_replayed=True,serialized_model_verified=True)
        store.finish_point(self.incumbent,True)

    def point(self,ray,key):
        if type(ray)is not int or not 0<=ray<4 or self.point_count>=16:
            raise ValueError('fixed ray and hard point cap')
        dc,vg,exact=self.modules
        self.point_count+=1;index=self.point_count
        R.charge(self.work,'actual_point_attempts');self.budget()
        head=R.head_at(self.parent,self.endpoints[ray],key,self.work,self.budget)
        candidate,radius=dc.model_with_head(self.base,head,'Q')
        protected=parsed(encoded(candidate));protected['network']['w2']=self.base['network']['w2'];protected['network']['b2']=self.base['network']['b2']
        if encoded(protected)!=encoded(self.base) or head[3].tobytes()!=self.parent[3].tobytes():
            raise ValueError('canonical complete nonhead and B49 protection')
        raw=gzip.compress(encoded(candidate),mtime=0)
        metadata=dict(point_index=index,ray=ray,key=key,parameter_hex=R.parameter(key).hex(),
            head_sha256=sha(head.tobytes()),model_sha256=sha(raw),radius=radius)
        path,model_pin=self.store.begin(index,metadata,head,raw)
        reloaded=parsed(gzip.decompress(path.read_bytes()));actual=dc.head(reloaded)
        if (encoded(reloaded)!=encoded(candidate) or actual.tobytes()!=head.tobytes()
                or not dc.exact_radius(self.parent,actual)['within_shared_ball'] or not actual.flags.c_contiguous):
            raise ValueError('stored actual complete model/196word/radius/contiguity')
        summaries=[];values=[]
        for item,prepared in zip(self.data,self.worlds):
            g,h,w=item['graph'],item['h'],item['world_index'];self.budget()
            score,belief,logits=self.store.call('point_original_strict',lambda:self.strict_call(actual,h),
                lambda x:self.store.arrays('W'+str(w)+'_SCORE.npz',dict(world_index=w),dict(scores=x[0],belief=x[1],logits=x[2])))
            if score[:,(0,4,5)].tobytes()!=item['score'][:,(0,4,5)].tobytes():
                raise ValueError('actual frozen terminal score words')
            low,high=R.score_box(h,actual[:3],actual[:3],prepared['terminals'],self.work,self.budget)
            if low.tobytes()!=score.tobytes() or high.tobytes()!=score.tobytes():
                raise ValueError('actual stored head differs from qualified interval49 arithmetic')
            report,detail=self.store.call('point_original_evaluate',lambda:vg.evaluate(g,score,item['detail']['occupancy']),
                lambda x:self.store.arrays('W'+str(w)+'_POLICY.npz',dict(world_index=w,report=x[0]),
                    {k:x[1][k] for k in ('actions','values','occupancy','raw_gap')}))
            allowed=[[a==int(action) for a in range(6)] for action in detail['actions']]
            recurrence=D.upper(prepared['prepared'],allowed,self.work,self.budget)
            if np.asarray(recurrence['values'],dtype='<f8').tobytes()!=detail['values'].tobytes():
                raise ValueError('complete actual value words differ from bounding recurrence')
            cert=self.store.call('point_exact_certificate',lambda:exact.certify(g,item['detail']['actions'].tolist(),detail['actions'].tolist()),
                lambda x:self.store.current_blob('W'+str(w)+'_CERT.json',encoded(x)))
            R.charge(self.work,'point_exact_DPs_completed',2);R.charge(self.work,'point_exact_occupancy_passes_completed')
            values.append(report['utility'])
            summaries.append(dict(world_index=w,report=report,certificate=cert,
                score_sha256=sha(score.tobytes()),score_shape=list(score.shape),score_dtype=score.dtype.str,
                actions_sha256=sha(detail['actions'].tobytes()),action_dtype=detail['actions'].dtype.str,
                values_sha256=sha(detail['values'].tobytes()),occupancy_sha256=sha(detail['occupancy'].tobytes()),
                all_state_sufficient_safety_diagnostic=bool(np.all(prepared['safe'][np.arange(len(h)),detail['actions']]))))
        objective=D.mean_words(values)
        point=dict(**metadata,objective=objective,worlds=summaries,quality=quality(values,self.old_values),
            source_authenticated=True,original_strict_scores_replayed=True,original_evaluate_replayed=True,
            serialized_model_verified=True,numerical_tree_scope='Frozen source/ELF and contiguous49 arithmetic contract; no dynamic dispatch tracing',
            fresh_generalization=False,production_adoption=False)
        improved=objective>self.best_objective
        self.store.finish_point(point,improved)
        if improved:self.best_objective=objective
        R.charge(self.work,'actual_points_completed')
        return point


def short(point):
    return {k:point[k] for k in ('point_index','ray','key','objective','head_sha256','quality')}


class ActualFrontier:
    """New numeric-midpoint adapter; same inclusive word family, no safety filter."""
    def __init__(self,problem,max_points=16,max_bounds=24):
        if type(max_points)is not int or type(max_bounds)is not int or not 0<=max_points<=16 or not 0<=max_bounds<=24:
            raise ValueError('frozen bounded search')
        self.problem,self.store,self.max_points,self.max_bounds=problem,problem.store,max_points,max_bounds
        self.pending=[dict(ray=r,lo=0,hi=R.ONE_KEY,upper=None) for r in range(4)]
        self.removed=[];self.best=short(problem.incumbent);self.bound_attempts=0;self.point_attempts=0;self.called=False
        self.store.frontier(0,self.snapshot(),'INITIAL_COMPLETE_COVER')

    def snapshot(self):
        unknown=any(x['upper'] is None for x in self.pending)
        upper=None if unknown else max([self.best['objective']]+[x['upper'] for x in self.pending])
        return dict(pending=self.pending,removed=self.removed,best=self.best,bound_attempts=self.bound_attempts,
            point_attempts=self.point_attempts,upper=upper,gap=None if upper is None else upper-self.best['objective'],
            family='FULL_FOUR_RAYS_NO_ADVANTAGE_FILTER',original_quality_gate_used_for_pruning=False,
            certified_global147_optimality=False,fresh_generalization=False,production_adoption=False)

    def advance(self):
        if self.called:raise RuntimeError('one scientific search invocation; no retry')
        self.called=True
        while self.pending and self.bound_attempts<self.max_bounds:
            chosen=min(range(len(self.pending)),key=lambda i:(self.pending[i]['upper'] is not None,
                -self.pending[i]['upper'] if self.pending[i]['upper'] is not None else Fraction(),
                self.pending[i]['ray'],self.pending[i]['lo']))
            item=self.pending[chosen];self.bound_attempts+=1
            bound=self.store.call('interval_bound',lambda:self.problem.interval(item['ray'],item['lo'],item['hi']))['upper']
            effective=bound if item['upper'] is None else min(bound,item['upper'])
            best=self.best;removed=list(self.removed)
            if effective<=best['objective']:
                children=[];removed.append(dict(item,upper=effective,reason='dominated'))
            elif self.point_attempts>=self.max_points:
                self.pending=self.pending[:chosen]+[dict(item,upper=effective)]+self.pending[chosen+1:]
                self.store.frontier(self.bound_attempts,self.snapshot(),'POINT_CAP_FULL_COVER')
                return 'POINT_CAP_FULL_COVER'
            else:
                key=midpoint(item['lo'],item['hi']);self.point_attempts+=1
                point=self.problem.point(item['ray'],key)
                if point['objective']>effective:raise ArithmeticError('actual witness above interval bound')
                if point['objective']>best['objective']:best=short(point)
                if item['lo']==item['hi']:
                    children=[];removed.append(dict(item,upper=point['objective'],reason='evaluated_singleton'))
                else:children=[dict(ray=item['ray'],lo=item['lo'],hi=key,upper=effective),
                               dict(ray=item['ray'],lo=key+1,hi=item['hi'],upper=effective)]
            pending=self.pending[:chosen]+children+self.pending[chosen+1:]
            # No old interval is removed before its point evidence and replacement exist.
            self.problem.budget()
            self.pending,self.removed,self.best=pending,removed,best
            self.store.frontier(self.bound_attempts,self.snapshot(),'COMPLETE_COVER_AFTER_STEP')
        return 'FULL_RAY_OBJECTIVE_OPTIMUM' if not self.pending else 'BOUND_CAP_FULL_COVER'

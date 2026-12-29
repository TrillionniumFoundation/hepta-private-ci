"""Public exact charges and work receipts, independent of output-file success."""
from collections import Counter
from fractions import Fraction as F
import time
from static_policy import pair, from_pair

WORK_FIELDS=('cell_rhs_evaluations','scalar_channel_evaluations',
             'rk4_cell_substeps','logical_trajectories')


class Ledger:
    def __init__(self):
        self.paid=F(0)
        self.events=[]
        self.attempts={}
        self.completed={}
        self.completed_physical_work=[]
        self.partial_physical_work_unknown=[]

    def charge(self,label,amount):
        if not isinstance(amount,F) or amount<0:
            raise ValueError('Exact nonnegative attempt charge')
        self.paid+=amount
        self.events.append({'event':'charge','operation':label,'amount':pair(amount),
                            'paid_total':pair(self.paid)})

    def call(self,label,fn,*args,**kwargs):
        self.attempts[label]=self.attempts.get(label,0)+1
        self.events.append({'event':'attempt','operation':label,'paid_total':pair(self.paid)})
        started=time.perf_counter()
        try:
            result=fn(*args,**kwargs)
        except Exception as error:
            self.events.append({'event':'failed','operation':label,'type':type(error).__name__,
                                'message':str(error),'seconds':time.perf_counter()-started})
            raise
        self.completed[label]=self.completed.get(label,0)+1
        self.events.append({'event':'completed','operation':label,'seconds':time.perf_counter()-started})
        return result

    def carry(self,fn,state,held_input,parameters,*,steps):
        """Retain actual returned work before any trace/payload serialization."""
        try:
            transition=self.call('initial_carry',fn,state,held_input,parameters,steps=steps)
            record={'operation':'initial_carry','steps':steps,'work':dict(transition.work)}
            if (type(steps) is not int or steps<0 or
                    any(type(record['work'].get(k)) is not int or record['work'][k]<0 for k in WORK_FIELDS)):
                raise ValueError('Original carry work contract differs')
        except Exception as error:
            self.partial_physical_work_unknown.append({'operation':'initial_carry',
                'error_type':type(error).__name__,'partial_work_unknown':True,
                'no_zero_work_assumption':True})
            raise
        self.completed_physical_work.append(record)
        return transition

    def record(self):
        return {'paid_exact':pair(self.paid),'attempts':dict(self.attempts),
                'completed':dict(self.completed),'events':list(self.events),'refunds':0,
                'completed_physical_work':list(self.completed_physical_work),
                'partial_physical_work_unknown':list(self.partial_physical_work_unknown)}


class CarryObserver:
    """Observe the original instance method; forward arguments/results are unchanged."""
    def __init__(self,engine,ledger,store,prefix):
        self.engine,self.ledger,self.store,self.prefix=engine,ledger,store,prefix
        self.traces=[]

    def __enter__(self):
        self.had_local='step' in self.engine.__dict__
        self.saved_local=self.engine.__dict__.get('step')
        self.original=self.engine.step
        def step(state,held_input,parameters,*,steps=4):
            index=len(self.traces)
            transition=self.ledger.carry(self.original,state,held_input,parameters,steps=steps)
            before=self.store.write(f'{self.prefix}/carry_{index}.initial.f64le',transition.initial.tobytes())
            after=self.store.write(f'{self.prefix}/carry_{index}.final.f64le',transition.final.tobytes())
            self.traces.append({'shape':list(transition.initial.shape),'initial':before,'final':after,
                'held_input_f64_hex':transition.held_input.tobytes().hex(),'steps':steps,
                'work':dict(transition.work),'profile':transition.profile})
            return transition
        self.engine.step=step
        return self

    def __exit__(self,*ignored):
        if self.had_local:
            self.engine.step=self.saved_local
        else:
            del self.engine.step


def aggregate(records):
    attempted,completed,physical=Counter(),Counter(),Counter()
    paid=F(0)
    unknown=[]
    physical_calls=0
    for ledger in records:
        attempted.update(ledger['attempts']);completed.update(ledger['completed'])
        paid+=from_pair(ledger['paid_exact'])
        unknown.extend(ledger['partial_physical_work_unknown'])
        for entry in ledger['completed_physical_work']:
            physical_calls+=1
            physical.update({k:entry['work'][k] for k in WORK_FIELDS})
            physical['macro_steps']+=entry['steps']
    return {'attempted_operations':dict(attempted),'completed_operations':dict(completed),
            'physical_work':dict(physical),'completed_physical_work_records':physical_calls,
            'partial_physical_work_unknown':unknown,
            'physical_work_is_complete':not unknown,'total_paid_exact':pair(paid)}

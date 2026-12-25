"""Explicit finite scalar ledger; original interval exp is unchanged and separately charged."""
from contextlib import contextmanager
from fractions import Fraction as F
import interval_math as im
from exact_cost import need
from npz_ce_budget import snapshot, difference

BITS=4096
EXP_KEYS=43008
EXP_TICKS=217
INTEGER_CAP=20000000
CHECK_CAP=64000000


class Integers:
    def __init__(self,checkpoint,cap=INTEGER_CAP,check_cap=CHECK_CAP):
        self.checkpoint=checkpoint;self.cap=cap;self.check_cap=check_cap
        self.attempted=self.returned=self.checks=self.maximum_bits=0
        self.first_failure=None

    def reject(self,label,**fields):
        if self.first_failure is None:self.first_failure=dict(label=label,**fields)
        raise ValueError(label)

    def integer(self,value):
        self.checks+=1
        if self.checks>self.check_cap:self.reject("moment_integer_check_cap")
        if type(value) is not int:self.reject("moment_exact_integer_required")
        bits=abs(value).bit_length();self.maximum_bits=max(self.maximum_bits,bits)
        if bits>BITS:self.reject("moment_integer_bit_cap",observed=bits,cap=BITS)
        return value

    def op(self,kind,a,b):
        self.integer(a);self.integer(b)
        if self.attempted>=self.cap:self.reject("moment_integer_operation_cap")
        self.attempted+=1
        if kind=="add":value=a+b
        elif kind=="sub":value=a-b
        elif kind=="mul":value=a*b
        elif kind=="floor":
            need(b>0,"moment_positive_integer_divisor");value=a//b
        elif kind=="ceil":
            need(b>0,"moment_positive_integer_divisor");value=-((-a)//b)
        else:raise ValueError("moment_registered_operation")
        value=self.integer(value);self.returned+=1
        return value

    def add(self,a,b):return self.op("add",a,b)
    def sub(self,a,b):return self.op("sub",a,b)
    def mul(self,a,b):return self.op("mul",a,b)
    def floor(self,a,b):return self.op("floor",a,b)
    def ceil(self,a,b):return self.op("ceil",a,b)

    def total(self,values):
        answer=0
        for value in values:answer=self.add(answer,value)
        return answer

    def report(self):
        return dict(attempted=self.attempted,returned=self.returned,
            integer_checks=self.checks,maximum_checked_bits=self.maximum_bits,
            operation_cap=self.cap,check_cap=self.check_cap,integer_bit_cap=BITS,
            first_failure=self.first_failure,
            scope="Registered scalar integer operations and checks in the new decomposition. Python indexing, hashing, codecs and the unchanged interval implementation are separate process work.")


class MomentWork(Integers):
    def __init__(self,checkpoint):
        super().__init__(checkpoint)
        need(im.COUNTS=={} and im._LOG2 is None,"cold_unchanged_interval_module")
        self.events=[];self.active=None;self.cleanup=[]
        self.reserved=self.used=self.released=0
        self.exp_attempted=self.exp_returned=0
        self.conversion_attempted=self.conversion_returned=0
        self.completed_pairs=0

    def convert(self,value):
        if self.conversion_attempted>=983040:self.reject("moment_reward_conversion_cap")
        self.conversion_attempted+=1
        need(type(value) is float and -1.0<=value<=1.0,"saved_finite_F64_reward")
        result=F.from_float(value)
        self.integer(result.numerator);self.integer(result.denominator)
        need(abs(result.numerator).bit_length()<=53
             and result.denominator.bit_length()<=1075
             and result.denominator&(result.denominator-1)==0,
             "exact_binary64_reward_key")
        self.conversion_returned+=1
        return result

    def exponential(self,key):
        need(self.active is not None and type(key) is F,"active_pair_exact_reward_key")
        count=self.exp_attempted-self.active["exp_before"]
        if count>=self.active["expected_keys"] or self.exp_attempted>=EXP_KEYS:
            self.reject("moment_new_exp_key_capacity")
        self.checkpoint();self.exp_attempted+=1
        result=im.exp(im.Interval.fraction(key).times(-5))
        self.integer(result.lo);self.integer(result.hi)
        need(0<result.lo<=result.hi<1<<170,"positive_bounded_saved_reward_exp")
        self.exp_returned+=1
        return result.lo,result.hi

    @contextmanager
    def pair(self,seed,index,expected_keys):
        self.checkpoint()
        need(self.active is None and len(self.events)<1536
             and type(expected_keys) is int and 1<=expected_keys<=640,
             "one_bounded_moment_pair")
        before=snapshot();bound=EXP_TICKS*expected_keys
        need(sum(before.values())+bound<=EXP_TICKS*EXP_KEYS,
             "reserve_new_interval_ticks_before_pair")
        event=dict(seed=seed,input_index=index,expected_keys=expected_keys,
            reserved=bound,before=before,exp_before=self.exp_attempted,complete=False)
        self.events.append(event);self.active=event;self.reserved+=bound
        primary=None
        try:
            yield event
        except BaseException as error:
            primary=error;event["failure"]=dict(type=type(error).__name__,message=str(error))
            raise
        finally:
            try:
                after=snapshot();changes=difference(before,after)
                used=sum(changes.values());self.used=sum(after.values())
                event.update(after=after,delta=changes,counted_events=used,
                    released_unused=max(0,bound-used),complete=primary is None)
                self.released+=event["released_unused"]
                self.active=None
                need(used<=bound and self.used<=EXP_KEYS*EXP_TICKS,
                     "new_interval_ticks_within_prior_pair_reservation")
                if primary is None:
                    need(self.exp_attempted-event["exp_before"]==expected_keys
                         and used==bound and changes.get("exp_interval_calls",0)==expected_keys,
                         "exact_saved_pair_key_count_and_217_ticks")
                    self.completed_pairs+=1
                self.checkpoint()
            except BaseException as error:
                event["complete"]=False
                item=dict(stage="moment_pair_close",type=type(error).__name__,message=str(error))
                self.cleanup.append(item)
                if primary is None:raise
                primary.add_note(str(item))

    def require_complete(self):
        counts=snapshot()
        need(self.active is None and self.first_failure is None and self.cleanup==[]
             and self.completed_pairs==len(self.events)==1536
             and all(event["complete"] for event in self.events),"all_moment_pairs_closed")
        need(self.conversion_attempted==self.conversion_returned==983040
             and self.exp_attempted==self.exp_returned==EXP_KEYS,
             "all_fixed_new_reward_keys_recomputed_once_per_pair")
        need(counts.get("exp_interval_calls")==EXP_KEYS
             and counts.get("exp_nonconstant_terms")==48*EXP_KEYS
             and counts.get("exp_squarings")==10*EXP_KEYS
             and all(counts.get(k,0)==0 for k in
                 ("log_series_terms","log_endpoint_calls","log2_constructions",
                  "log_interval_calls","CE_interval_calls"))
             and im._LOG2 is None and sum(counts.values())==EXP_TICKS*EXP_KEYS,
             "only_original_certified_exp_graph_no_new_log_or_CE")
        need(self.attempted==self.returned and self.reserved==self.used+self.released,
             "all_new_scalar_and_interval_reservations_closed")

    def report(self,details=False):
        value=super().report()
        value.update(new_interval_COUNTS=dict(im.COUNTS),exp_attempted=self.exp_attempted,
            exp_returned=self.exp_returned,exp_key_cap=EXP_KEYS,ticks_per_exp_key=EXP_TICKS,
            reserved_interval_ticks=self.reserved,used_interval_ticks=self.used,
            released_interval_ticks=self.released,conversion_attempted=self.conversion_attempted,
            conversion_returned=self.conversion_returned,conversion_cap=983040,
            completed_pairs=self.completed_pairs,active=self.active,cleanup_failures=list(self.cleanup))
        if details:value["pair_events"]=list(self.events)
        elif self.events:value["last_pair_event"]=self.events[-1]
        return value

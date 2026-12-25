"""Pre-reserve finite original interval blocks without changing the original algorithm."""
from contextlib import contextmanager
import interval_math as im
from exact_cost import need

CALL_CAP=225000000
PAIR_RESERVATION=143593
ROOT_RESERVATION=2617
KEYS={"ratio_calls","interval_add_calls","interval_negate_calls","interval_multiply_calls",
      "interval_divide_calls","integer_scale_calls","integer_divide_calls","interval_absolute_calls",
      "exp_interval_calls","exp_nonconstant_terms","exp_squarings","log_series_terms",
      "log_endpoint_calls","log2_constructions","log_interval_calls","CE_interval_calls"}


def snapshot():
    value=dict(im.COUNTS)
    need(set(value)<=KEYS and all(type(v) is int and v>=0 for v in value.values()),
         "fixed_original_interval_counter_domain")
    return value


def difference(before,after):
    need(all(after.get(k,0)>=v for k,v in before.items()),"monotone_original_interval_counts")
    return {k:after.get(k,0)-before.get(k,0) for k in sorted(set(before)|set(after))}


class IntervalWork:
    def __init__(self,checkpoint):
        need(im.COUNTS=={} and im._LOG2 is None,"new_cold_original_interval_module")
        self.checkpoint=checkpoint
        self.events=[];self.active=None;self.first_rejection=None;self.cleanup=[]
        self.started=dict(pair=0,root=0)
        self.reserved=self.used=self.released=0
        self.proof=dict(new_reward_exp_keys=0,new_qplus_CE_interval_calls=0)
        self.conversions=dict(caller_attempted=0,caller_returned=0,
            legacy_actual_moment_attempted=0,legacy_actual_moment_completed=0)

    def reserve(self,kind,seed,index):
        self.checkpoint()
        need(kind in ("pair","root") and self.active is None,"one_finite_interval_block")
        bound=PAIR_RESERVATION if kind=="pair" else ROOT_RESERVATION
        limit=1536 if kind=="pair" else 3
        before=snapshot();actual=sum(before.values())
        if self.started[kind]>=limit or actual+bound>CALL_CAP:
            self.first_rejection=dict(kind=kind,seed=seed,index=index,actual=actual,reserved=bound)
            raise ValueError("new_interval_capacity_before_work")
        event=dict(kind=kind,seed=seed,index=index,before=before,reserved=bound,
                   complete=False,counted_events=None)
        self.events.append(event);self.started[kind]+=1;self.reserved+=bound;self.active=event
        return event

    def finish(self,event,complete):
        after=snapshot();self.used=sum(after.values());event["after"]=after
        changes=difference(event["before"],after);used=sum(changes.values())
        event.update(delta=changes,counted_events=used,complete=complete)
        event["released_unused"]=max(0,event["reserved"]-used)
        self.released+=event["released_unused"];self.active=None
        need(used<=event["reserved"] and self.used<=CALL_CAP,"new_actual_interval_work_within_reservation")
        self.checkpoint()

    @contextmanager
    def block(self,kind,seed,index=None):
        event=self.reserve(kind,seed,index);primary=None
        try:
            yield event
        except BaseException as error:
            primary=error;event["failure"]=dict(type=type(error).__name__,message=str(error))
            raise
        finally:
            try:self.finish(event,primary is None)
            except BaseException as error:
                item=dict(type=type(error).__name__,message=str(error),stage="interval_block_close")
                self.cleanup.append(item);event["complete"]=False
                if primary is None:raise
                primary.add_note(str(item))

    def conversion(self,phase,amount=1):
        need(phase in self.conversions and type(amount) is int and amount>0,"new_reward_conversion_kind")
        limit=983040 if phase.startswith("caller_") else 3072
        need(self.conversions[phase]+amount<=limit,"new_reward_conversion_cap")
        self.conversions[phase]+=amount

    def require_complete(self):
        values=snapshot()
        need(self.active is None and self.first_rejection is None and not self.cleanup
             and self.started==dict(pair=1536,root=3) and all(e["complete"] for e in self.events),
             "all_new_interval_blocks_closed")
        need(values.get("CE_interval_calls")==6150 and values.get("log_interval_calls")==6150
             and values.get("log2_constructions")==1
             and values.get("exp_interval_calls",0)==self.proof["new_reward_exp_keys"]
             and self.proof["new_reward_exp_keys"]<=983040
             and values.get("exp_nonconstant_terms",0)==48*values.get("exp_interval_calls",0)
             and values.get("exp_squarings",0)==10*values.get("exp_interval_calls",0)
             and self.proof["new_qplus_CE_interval_calls"]==3072,"full_original_CE_graph_new_work")
        need(self.conversions==dict(caller_attempted=983040,caller_returned=983040,
             legacy_actual_moment_attempted=3072,legacy_actual_moment_completed=3072),
             "complete_new_reward_conversion_scopes")
        need(self.reserved==self.used+self.released and self.used==sum(values.values()),
             "interval_reservation_conservation")

    def report(self,details=False):
        value=dict(actual_original_COUNTS=dict(im.COUNTS),call_cap=CALL_CAP,reserved=self.reserved,
            used_last_checked=self.used,released_unused=self.released,active=self.active,
            started=dict(self.started),event_count=len(self.events),first_rejection=self.first_rejection,
            cleanup_failures=list(self.cleanup),proof=dict(self.proof),conversions=dict(self.conversions),
            completed_legacy_Fraction_constructors=320*self.conversions["legacy_actual_moment_completed"],
            attempted_legacy_Fraction_constructor_upper_bound=320*self.conversions["legacy_actual_moment_attempted"],
            exact_partial_legacy_constructor_count_claimed=False,
            scope="Original tick counters count primitive attempts and named series events. All are NEW work; they are neither forward MAC nor every CPython integer operation.")
        if details:value["events"]=list(self.events)
        elif self.events:value["last_event"]=self.events[-1]
        return value

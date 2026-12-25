"""Bounded whole-block COUNTS and every original Work, including failed calls."""
import interval_math as im
from saved_error_budget import Work, need

CAPS = dict(blocks=32, reserved_interval_ticks=4000000, work_instances=32)
WORK_CAPS = dict(fraction_operations=2000, integer_operations=2000,
                 input_integer_checks=10000)


def failure(error):
    return dict(type=type(error).__name__, message=str(error))


class BridgeAccountingError(RuntimeError):
    pass


class Account:
    def __init__(self, checkpoint):
        need(callable(checkpoint), "bridge_account_checkpoint")
        self.checkpoint = checkpoint
        self.initial = dict(im.COUNTS)
        need(all(type(v) is int and v >= 0 for v in self.initial.values()),
             "original_nonnegative_interval_counters")
        self.events, self.works, self.reserved = [], [], 0
        self.first_failure = None

    def reject(self, code):
        if self.first_failure is None:
            self.first_failure = dict(type="BridgeAccountingError", message=code)
        raise BridgeAccountingError(code)

    def new_work(self, label, caps=None):
        self.checkpoint()
        if len(self.works) >= CAPS["work_instances"]:
            self.reject("bridge_Work_instance_cap")
        event = dict(label=label, attempted=True, constructed=False, work=None, failure=None)
        self.works.append(event)
        try:
            work = Work(self.checkpoint, WORK_CAPS if caps is None else caps)
            event.update(constructed=True, work=work)
            return work
        except BaseException as error:
            event["failure"] = failure(error)
            raise

    def call(self, label, reservation, operation):
        self.checkpoint()
        event = dict(label=label, reservation=reservation, started=False, returned=False,
                     before=dict(im.COUNTS), after=None, delta=None, actual_ticks=0,
                     failure=None, accounting_failure=None)
        self.events.append(event)
        if (len(self.events) > CAPS["blocks"] or type(reservation) is not int
                or reservation <= 0 or self.reserved+reservation > CAPS["reserved_interval_ticks"]):
            event["accounting_failure"] = "whole_block_reservation_cap"
            self.reject("whole_block_reservation_cap")
        self.reserved += reservation
        event["started"] = True
        primary = None
        try:
            answer = operation()
            self.checkpoint()
            event["returned"] = True
            return answer
        except BaseException as error:
            primary = error
            event["failure"] = failure(error)
            raise
        finally:
            try:
                after = dict(im.COUNTS)
                delta = {key:after.get(key, 0)-event["before"].get(key, 0)
                         for key in set(after)|set(event["before"])}
                event.update(after=after, delta=delta, actual_ticks=sum(delta.values()))
                if any(type(v) is not int or v < 0 for v in delta.values()):
                    self.reject("interval_counter_not_monotone")
                if event["actual_ticks"] > reservation:
                    self.reject("whole_block_counter_bound_exceeded")
                if any(delta.get(k, 0) for k in ("log_interval_calls", "CE_interval_calls",
                                                "log_endpoint_calls", "log2_constructions")):
                    self.reject("no_log_or_CE_in_ideal_bridge")
            except BaseException as error:
                event["accounting_failure"] = failure(error)
                if primary is not None:
                    primary.add_note(str(error))
                else:
                    raise

    def finish(self):
        self.checkpoint()
        measured = {key:im.COUNTS.get(key, 0)-self.initial.get(key, 0)
                    for key in set(im.COUNTS)|set(self.initial)}
        summed = {}
        for event in self.events:
            if event["delta"] is not None:
                for key, value in event["delta"].items():
                    summed[key] = summed.get(key, 0)+value
        if any(measured.get(k, 0) != summed.get(k, 0) for k in set(measured)|set(summed)):
            self.reject("all_new_interval_ticks_inside_registered_blocks")
        if self.first_failure is not None:
            self.reject("unresolved_accounting_failure")
        self.checkpoint()

    def report(self):
        return dict(caps=CAPS, original_Work_caps_per_instance=WORK_CAPS,
            reserved_interval_ticks=self.reserved, events=self.events,
            original_interval_counts_before=self.initial, original_interval_counts_after=dict(im.COUNTS),
            original_Work=[{k:v for k,v in event.items() if k != "work"} |
                           dict(report=None if event["work"] is None else event["work"].report())
                           for event in self.works],
            first_failure=self.first_failure,
            scope="All new im ticks by pre-reserved blocks, and all constructed original Work reports. "
                  "Fixture literal construction, comparisons, codec, Python integers inside the original im "
                  "implementation and hashing are process costs, not invented Fraction-return counters.")

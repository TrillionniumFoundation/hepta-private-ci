"""Saved API calls and original exact-work observations; no scheduling or child process."""
import hashlib
import json
import os
import time
import traceback
from vertex_lp_work import SCALAR_CAP, need


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def compact(observation):
    result = {k:observation[k] for k in ("status","complete","arithmetic","wall_ns","cpu_ns",
              "admitted_records","checked_rows","failure") if k in observation}
    proposal = observation.get("proposal")
    if proposal is not None:
        result["completed_scans"] = proposal.get("completed_scans", 0)
        result["current_round"] = proposal.get("current_round")
        result["last_dictionary"] = {k:proposal.get("dictionary",{}).get(k)
            for k in ("status","complete","completed_pivots")}
        finished = len(proposal.get("rounds",[]))
        current = proposal.get("dictionary",{})
        additional = proposal.get("current_round")==finished
        result["dictionary_initializations_completed"] = finished + int(additional and "status" in current)
        result["dictionary_solves_completed"] = finished + int(additional and current.get("complete") is True)
    return result


class Calls:
    def __init__(self, book, output, checkpoint, state, cap):
        self.book, self.output, self.checkpoint, self.state = book, output, checkpoint, state
        self.cap, self.active, self.reservations, self.emissions = cap, None, 0, 0
        state.update(api_calls=[], active_observation=None, cleanup_failures=[])
        self.labels, self.product_records = set(), 0

    def save(self, name, value):
        raw = (json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()
        need(len(raw) <= 8 << 20, "saved_LP_JSON_and_readback_cap")
        self.output.one(name, lambda sink: sink.write(raw))
        pin = dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
        restored, observed = self.book.json(self.output.root/name, pin, 8 << 20)
        need(observed == pin, "saved_JSON_exact_full_readback")
        return restored, pin

    def save_check(self, label, value):
        from vertex_lp_output import PRODUCTS
        groups = (("hard_products",1536),("root_products",512),("dual_residual",96))
        start = self.product_records
        for name, count in groups:
            need(type(value[name]) is list and len(value[name])==count,"complete_checker_product_groups")
            for index,item in enumerate(value[name]):
                self.checkpoint()
                self.output.append(PRODUCTS,dict(api=label,group=name,index=index,value=item))
                self.product_records += 1
        sink, unused = self.output.streams[PRODUCTS]
        os.fsync(sink.file.fileno())
        header = {k:v for k,v in value.items() if k not in dict(groups)}
        header["saved_products"] = dict(file=PRODUCTS,start_record=start,end_record=self.product_records,
            groups=dict(groups),final_complete_gzip_SHA_in_final_MANIFEST=True,
            partial_stream_is_not_a_complete_delivery=True)
        return self.save(label+".json",header)

    def reserve(self, value):
        need(self.active is not None, "reservation_belongs_to_active_API")
        record = dict(api=self.active["label"], number=self.reservations, reservation=value)
        self.output.append("RESERVATIONS.jsonl.gz", record)
        sink, unused = self.output.streams["RESERVATIONS.jsonl.gz"]
        os.fsync(sink.file.fileno())
        self.reservations += 1
        key = str(value["phase"])+"_reservations"
        self.active[key] = self.active.get(key,0)+1

    def emit(self, value):
        need(self.active is not None, "event_belongs_to_active_API")
        self.output.append("EVENTS.jsonl.gz", dict(api=self.active["label"], event=value))
        self.emissions += 1

    def invoke(self, label, role, callback):
        self.checkpoint()
        need(type(label) is str and len(label)<=96 and label.isidentifier() and label not in self.labels
             and len(self.state["api_calls"]) < self.cap and self.active is None,
             "bounded_new_API_identity")
        self.labels.add(label)
        item = dict(label=label, role=role, attempted=False, returned=False, saved=False)
        self.state["api_calls"].append(item)
        observation = {}
        self.state["active_observation"] = observation
        self.active = item
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            self.reserve(dict(phase="full_API_allowance", registered_scalar_upper=SCALAR_CAP,
                scope="Whole API cap including input preparation, complete scans and terminal work; "
                      "dictionary reservations are subordinate, not an extra fee or total-work equality."))
            item["attempted"] = True
            answer = callback(observation)
            item["returned"] = True
            restored, pin = (self.save_check(label,answer) if role=="independent_check"
                             else self.save(label+".json",answer))
            item.update(saved=True, output_file=label+".json", output_identity=pin)
            self.checkpoint()
            self.state["active_observation"] = None
            return restored
        except BaseException as error:
            item["failure"] = failure(error)
            try:
                unused, pin = self.save(label+".FAILED.json",
                    dict(schema="hepta.robust-vertex-LP.failed-API.v1",
                         label=label, role=role, failure=item["failure"], observation=observation,
                         incomplete=True, no_stationarity_or_infeasibility_inferred=True))
                item.update(failure_saved=True, failure_file=label+".FAILED.json", failure_identity=pin)
            except BaseException as cleanup:
                self.state["cleanup_failures"].append(failure(cleanup))
                error.add_note(str(cleanup))
            raise
        finally:
            item.update(observation=compact(observation),
                        wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
            self.active = None

    def report(self):
        calls = self.state["api_calls"]
        arithmetic = [c["observation"]["arithmetic"] for c in calls if "arithmetic" in c["observation"]]
        fields = ("registered_scalar_attempted","registered_scalar_returned",
                  "checked_values","parsed_records","completed_pivots")
        return dict(api_limit=self.cap, API_started=len(calls),
            attempted_by_role={r:sum(c["attempted"] and c["role"]==r for c in calls)
                               for r in ("proposal","independent_check","bounded_value_check")},
            returned_by_role={r:sum(c["returned"] and c["role"]==r for c in calls)
                              for r in ("proposal","independent_check","bounded_value_check")},
            completed_saved=sum(c["saved"] for c in calls),
            dictionary_initialization_reservations=sum(c.get("dictionary_initialization_reservations",0) for c in calls),
            dictionary_pivot_reservations=sum(c.get("dictionary_pivot_reservations",0) for c in calls),
            dictionary_initializations_completed=sum(c["observation"].get("dictionary_initializations_completed",0) for c in calls),
            dictionary_solves_completed=sum(c["observation"].get("dictionary_solves_completed",0) for c in calls),
            actual_recorded_work={k:sum(a.get(k,0) for a in arithmetic) for k in fields},
            maximum_checked_fraction_bits=max((a.get("maximum_fraction_bits",0) for a in arithmetic),default=0),
            reservations_written=self.reservations, events_written=self.emissions,
            checker_product_records_written=self.product_records,
            scope="Exact arithmetic observations, including rejected and failed calls. "
                  "All counters have their original roles; not all CPU/GCD/serialization work. "
                  "Full matrix scans cost 589824 registered operations each, already inside each API.")

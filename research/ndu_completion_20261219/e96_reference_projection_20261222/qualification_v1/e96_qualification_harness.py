"""Bounded synthetic qualification harness; source-derived arithmetic costs remain explicit."""
import hashlib
import json
import os
import time
import traceback
from e96_arithmetic import Arithmetic, CAPS, need


class Harness:
    def __init__(self,output,checkpoint,plan):
        self.output,self.external,self.plan = output,checkpoint,plan
        self.started = time.monotonic()
        self.rows,self.observations,self.active = [],{},None
        self.tracked,self.fixture_events,self.fixture_paths = [],[],{}
        self.fixture_reserved,self.fixture_written,self.fixture_mutations = 0,0,0
        self.synthetic_npz_admissions = 0
        self.directory = output.root/"fixtures"
        self.directory.mkdir(exist_ok=False)
        need(self.directory.resolve(strict=True) == self.directory,"ordinary_fixture_directory")

    def totals(self):
        result = dict.fromkeys(CAPS,0)
        for item in self.tracked:
            for key in CAPS:
                result[key] += item["ar"].counts[key]-item["offset"][key]
        return result

    def checkpoint(self):
        self.external()
        need(time.monotonic()-self.started < 150,"finite_qualification_deadline")
        need(self.output.written <= 4 << 20 and self.fixture_reserved <= 2 << 20,
             "finite_qualification_output_cap")
        counts = self.totals()
        need(all(0 <= counts[k] <= v for k,v in self.plan["qualification_arithmetic_caps"].items()),
             "finite_qualification_arithmetic_cap")

    def arithmetic(self):
        result = Arithmetic(self.checkpoint)
        self.tracked.append(dict(ar=result,case=self.active,offset=dict.fromkeys(CAPS,0)))
        return result

    def seed_counter(self,ar,key,value):
        need(self.active == "A16_synthetic_counter_boundary" and key == "dyadic_inputs"
             and value == CAPS[key] and ar.counts[key] == 0,"one_synthetic_counter_boundary")
        item = next(v for v in self.tracked if v["ar"] is ar)
        item["offset"][key] += value
        ar.counts[key] = value

    def observe(self,name,value):
        self.observations[name] = value

    def write_fixture(self,path,content,mutate=False):
        self.checkpoint()
        need(type(content) is bytes and len(content) <= 1 << 20
             and self.fixture_reserved+len(content) <= 2 << 20,"bounded_fixture_payload")
        event = dict(path=str(path),mutation=mutate,bytes=len(content),
                     sha256=hashlib.sha256(content).hexdigest(),written=0,complete=False)
        self.fixture_events.append(event)
        self.fixture_reserved += len(content)
        try:
            with path.open("wb" if mutate else "xb") as stream:
                event["written"] = stream.write(content)
                self.fixture_written += event["written"]
                need(event["written"] == len(content),"complete_fixture_write")
                stream.flush()
                os.fsync(stream.fileno())
            self.checkpoint()
            event["complete"] = True
        except BaseException as error:
            event.update(error_type=type(error).__name__,error=str(error))
            raise
        return {k:event[k] for k in ("path","bytes","sha256")}

    def file(self,name,content):
        need(name == self.active[:3] and name not in self.fixture_paths
             and len(self.fixture_paths) < 17,"fixed_fixture_file_once")
        path = self.directory/(name+".bin")
        self.fixture_paths[name] = path
        pin = self.write_fixture(path,content)
        return path,pin

    def change(self,path,content):
        need(self.active == "I02_changed_final_bytes" and self.fixture_mutations == 0
             and path == self.fixture_paths["I02"] and not path.is_symlink(),"only_new_mutation_fixture")
        self.fixture_mutations += 1
        return self.write_fixture(path,content,True)

    def case(self,name,function,expected=None):
        self.checkpoint()
        error = None if expected is None else dict(type="ValueError",message=expected)
        if type(expected) is tuple:
            error = dict(type=expected[0],message=expected[1])
        position = len(self.rows)
        need(position < 60 and self.plan["cases"][position] == dict(name=name,expected_error=error),
             "fixed_qualification_case_order")
        self.active,self.observations = name,{}
        before,wall,cpu = self.totals(),time.perf_counter_ns(),time.process_time_ns()
        row = dict(name=name,expected_error=error,passed=False,outcome=None)
        try:
            value = function()
            row["outcome"] = "returned"
            encoded = json.dumps(value,sort_keys=True,allow_nan=False).encode()
            need(len(encoded) <= 1 << 20,"bounded_case_observation")
            row["observed"] = value
            row["passed"] = error is None
        except BaseException as caught:
            row.update(outcome="raised",error_type=type(caught).__name__,error=str(caught),
                       traceback=traceback.format_exc())
            row["passed"] = (error is not None and type(caught).__name__ == error["type"]
                             and error["message"] in str(caught))
        try:
            self.checkpoint()
        except BaseException as caught:
            row.update(passed=False,postcondition_failure=dict(type=type(caught).__name__,message=str(caught)))
        after = self.totals()
        row.update(arithmetic_delta={k:after[k]-before[k] for k in before},
            auxiliary_observations=self.observations,
            wall_before_record_ns=time.perf_counter_ns()-wall,cpu_before_record_ns=time.process_time_ns()-cpu)
        self.rows.append(row)
        self.output.append("QUALIFICATION_CASES.jsonl.gz",row)
        self.checkpoint()

    def report(self):
        return dict(cases=self.rows,registered_core_calls=self.totals(),
            arithmetic_caps=self.plan["qualification_arithmetic_caps"],
            arithmetic_instances=[dict(case=v["case"],counter_offsets=v["offset"],report=v["ar"].report())
                                  for v in self.tracked],
            arithmetic_scope="Core Arithmetic method counters only; fixture Fractions/Python/NumPy/IO are timed separately.",
            synthetic_npz_admissions=self.synthetic_npz_admissions,
            fixture_files=len(self.fixture_paths),fixture_mutations=self.fixture_mutations,
            fixture_reserved_bytes=self.fixture_reserved,fixture_written_bytes=self.fixture_written,
            fixture_events=self.fixture_events,
            synthetic_counter_offsets_are_not_observed_work=True)

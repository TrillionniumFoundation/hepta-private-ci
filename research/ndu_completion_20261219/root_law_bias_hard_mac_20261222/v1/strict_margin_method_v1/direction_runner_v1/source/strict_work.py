"""Closed strict-margin callback registry; durable reservation precedes arithmetic."""
from margin_certificate import need

CAPS=dict(seed_entries=3,solver_returns=3,pivot_reservations=60000,pivot_completions=60000,
          proof_verifications=3,slot_records=24,slot_form_calls=24,slot_verifier_calls=24)

FRACTION_ROLES={"schema":"hepta.strict-margin.fraction-role-reservation.v1","fraction_bit_cap":16384,"checked_values_per_instance":20000,"worker_instances":{"input_parse":3,"independent_proof":3,"slot_form":24,"slot_verify":24},"producer_proof":"Separately reserved once per LP by its initialization callback.","parent_instances":{"input_parse":3,"independent_proof":3,"slot_verify":24,"terminal_state":3,"pivot_record":60000},"parent_pivot_record_checked_values":2,"scope":"Checked Fraction results, not scalar mul/sub/div, total CPU, or all Python operations."}

class Work:
    def __init__(self,output):
        self.output=output;self.actual=dict.fromkeys(CAPS,0);self.reservations=[]

    def bump(self,key,amount=1):
        need(key in CAPS and type(amount) is int and amount>=0
             and self.actual[key]+amount<=CAPS[key],"registered_strict_work")
        self.actual[key]+=amount

    def reserve(self,seed,item):
        phase=item.get("phase")
        if phase=="strict_margin_initialization_and_certificate":
            need(item==dict(phase=phase,registered_scalar_upper=20000,
                            proof_fraction_checks_upper=20000),"registered_initial_reservation")
        else:
            need(phase=="strict_margin_pivot" and set(item)=={"phase","index","entering","registered_scalar_upper"}
                 and type(item["index"]) is int and 0<=item["index"]<20000
                 and type(item["entering"]) is int and 0<=item["entering"]<261
                 and item["registered_scalar_upper"]==34842,"registered_pivot_reservation")
        row=dict(id=len(self.reservations),seed=seed,declared=dict(item),complete=False)
        self.output.append("WORK_EVENTS.jsonl.gz",dict(kind="reserve",record=dict(row)))
        self.reservations.append(row)
        if phase=="strict_margin_pivot":self.bump("pivot_reservations")
        return row["id"]

    def close(self,index):
        need(type(index) is int and 0<=index<len(self.reservations)
             and self.reservations[index]["complete"] is False,"one_reserved_completion")
        self.reservations[index]["complete"]=True
        self.output.append("WORK_EVENTS.jsonl.gz",dict(kind="close",id=index))

    def report(self):
        return dict(caps=dict(CAPS),actual=dict(self.actual),reservations=self.reservations,
            unknown_fields_allowed=False,model_calls=0,gradient_calls=0,
            scope="Worker seed/callback/word-slot counts only; proof/solver Fraction and CPU/IO scopes separate.")

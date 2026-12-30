"""In-memory unit inputs, simulated seconds and abstract units. Never emit grant or observation files."""
from pathlib import Path
from tempfile import TemporaryDirectory

import collect as C

T,H=C.T,C.H


def token(*x):
    return H(["synthetic-only",*x])


def plan(generation=1):
    k=lambda *x:token(generation,*x)[:16]
    roles=sorted(T.REQUIRED)+["candidate"]*4
    start=1000*generation
    return dict(schema="paired-v1",study=token("study")[:16],generation=generation,horizon=3,
        hepta=token("h")[:40],chain=token("c")[:40],metric_sha=token("metric"),
        environment_sha=token("environment"),evaluator_sha=token("evaluator"),
        policy=dict(cost_price=2,cluster_budget=10,total_budget=160,retention_floor_bps=9500,
                    margin=5,minimum_mean=5,max_drop=25),
        slots={k("s",i):dict(role=role,artifact_sha=token("version",generation,i)) for i,role in enumerate(roles)},
        clusters=[dict(id=k("c",i),task_sha=token(generation,"task",i),source_sha=token(generation,"source",i),
                       opens=start+10+i,due=start+30+i) for i in range(16)])


class Case:
    def __init__(self,folder,family="wsp",mixed=False,generation=1):
        self.path=Path(folder)/"synthetic.db"
        self.plan=plan(generation)
        self.now=1000*generation
        self.db=T.Ledger(self.path,lambda:self.now)
        self.masked=self.db.register(self.plan)
        self.pin=self.masked["pin"]
        self.frozen=C.frozen_trial(self.path,self.pin)
        self.policy=dict(schema="local-paired-capture-policy-v1",pin=self.pin,mode="synthetic",unit="SIM_TICK",
             family=family,authorized_at=self.now+1,valid_through=self.now+80,
             **{x:token(x) for x in C.POLICY.split() if x.endswith("_sha")})
        self.policy_pin=H(self.policy)
        self.records=[]
        self.candidates=[s for s,v in self.plan["slots"].items() if v["role"]=="candidate"]
        self.challenger=self.candidates[0]
        for i,c in enumerate(self.plan["clusters"]):
            for slot,model in self.plan["slots"].items():
                role=model["role"]
                target=mixed and slot==self.challenger
                ident=dict(cluster=c["id"],slot=slot,task_sha=c["task_sha"])
                if target and i==0:
                    self.records.append(dict(ident,kind="absent",absence_sha=token("absence",ident),
                                             observed_through=c["due"]+1))
                    continue
                late=(target and i==2) or (mixed and role=="best_expert" and i==7)
                failed=target and i==1
                origin=dict(family=family,record_sha=token("source-row",ident))
                if family=="wsp":
                    origin.update(index=i,signature_sha256=token("signature",c),duplicate_retained=False)
                else:
                    origin.update(request_group_sha=token("request",c),start_sequence=5*i,
                                  first_terminal_presence_sequence=5*i+1,label_sequence=5*i+2)
                r=dict(policy_sha=self.policy_pin,operator_sha=self.policy["operator_sha"],
                       clock_receipt_sha=token("clock",ident),receipt_sha=token("receipt",ident),
                       loaded_sha=model["artifact_sha"],started_at=c["opens"],finished_at=c["opens"]+1,
                       status="failed" if failed else "ok",origin=origin)
                quality=dict(parent=65,best_expert=70,simple_merge=68,low_cost=66,candidate=90)[role]
                score=None if failed else dict(assessor_sha=self.policy["assessor_sha"],run_sha=H(dict(ident,run=r)),
                       scored_at=c["opens"]+2,evidence_sha=token("evaluated",ident),retention_evidence_sha=token("retention",ident),
                       quality=75 if target and i==6 else quality,retention_bps=9400 if target and i==4 else 9700)
                item=dict(ident,kind="returned",run=r,score=score,
                          costs=dict(training=1,inference=2,transfer=8 if target and i==5 else 0,evaluation=1))
                ack=None if target and i==3 else dict(collector_sha=self.policy["collector_sha"],
                          payload_sha=H(item),proof_sha=token("ack",ident),ack_at=c["due"]+int(late))
                self.records.append(dict(item,ack=ack))
        self.records.sort(key=lambda v:(v["cluster"],v["slot"],v["task_sha"]))
        self.now+=60
        self.charges()
        self.review=dict(schema="local-paired-capture-review-v1",policy_sha=self.policy_pin,
             witness_sha=self.policy["witness_sha"],clock_receipt_sha=token("close-clock"),audit_sha=token("audit"),
             closed_at=self.now-1,ledger_reconciliation_sha=token("reconciliation"))
        self.finish()

    def charges(self):
        self.invoices=dict(policy_sha=self.policy_pin,accountant_sha=self.policy["accountant_sha"],unit="SIM_TICK",lines=[])
        for category in T.COST:
            entries=[dict(cluster=r["cluster"],slot=r["slot"],units=r["costs"][category])
                     for r in self.records if r["kind"]=="returned"]
            if entries:
                self.invoices["lines"].append(dict(category=category,debit_sha=token("unit-debit",category),
                    units=sum(q["units"] for q in entries),allocations=entries))

    def finish(self):
        self.review.update(records_sha=H(self.records),invoices_sha=H(self.invoices))
        self.review_pin=H(self.review)

    def get(self,cluster_id=0,slot=None):
        return next(r for r in self.records if r["slot"]==(slot or self.challenger)
                    and r["cluster"]==self.plan["clusters"][cluster_id]["id"])

    def streams(self):
        lanes={"runs":[],"assessments":[],"costs":[],"acknowledgments":[],"absences":[]}
        for r in self.records:
            ident={k:r[k] for k in C.COMMON.split()}
            if r["kind"]=="absent":
                lanes["absences"].append(dict(ident,absence={k:r[k] for k in ("absence_sha","observed_through")}))
            else:
                for lane,section in zip(("runs","assessments","costs","acknowledgments"),("run","score","costs","ack")):
                    lanes[lane].append(dict(ident,**{section:r[section]}))
        lanes["runs"].reverse()
        return lanes

    def inspect(self):
        return C.inspect(self.frozen,self.pin,self.policy,self.policy_pin,self.records,self.invoices,self.review,
                         self.review_pin,self.now)

    def conclude(self):
        if C.assemble(self.streams())!=self.records:
            raise ArithmeticError("sidecar assembly")
        summary,book=self.inspect()
        if book is None:
            raise ValueError(summary["defects"])
        native=T.receipt_map(self.plan,book,self.pin,self.now)
        if len(native)!=summary["validated_rows"]:
            raise ArithmeticError("row denominator")
        result=self.db.close(self.pin,book)
        self.db.db.close()
        self.db=T.Ledger(self.path,lambda:self.now)
        if self.db.replay(self.pin)!=result:
            raise ArithmeticError("native replay")
        return summary,result


def results():
    out=dict(simulated_only=True,production_trials=0,permissions_issued=0)
    for family in ("wsp","worker"):
        for mixed in (False,True):
            with TemporaryDirectory() as tmp:
                case=Case(tmp,family,mixed)
                try:
                    summary,r=case.conclude()
                    def project(v):
                        return {k:v[k] for k in ("wins","timely","returned","missing","late_or_invalid","reason_counts",
                                                "count_threshold_met","screen_pass","blocked")}
                    out[family+("_incomplete" if mixed else "_complete")]=dict(
                        accounting={k:v for k,v in summary.items() if k!="book_sha"},native_replay_equal=True,
                        automatic_upgrade=r["automatic_upgrade"],required_wins=r["required_wins"],
                        native_candidates=[project(r["by_candidate"][s]) for s in case.candidates])
                finally:
                    case.db.db.close()
    return out


if __name__=="__main__":
    import json
    print(json.dumps(results(),sort_keys=True,indent=2))

"""Offline prospective observations -> unchanged paired-v1 book. Does not issue grants or close trials."""

import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import time

import trial as T
import sign_gate as G

HERE=Path(__file__).resolve().parent
REFERENCE=json.loads((HERE/"reference.json").read_bytes())
ARCHIVE=set(REFERENCE["archive"].values())
H=T.digest
COMMON="cluster slot task_sha"
CLOCK_LIMIT=T.MAX_TIME
MAX_SLOTS=512*37
POLICY=("schema mode pin authorized_at valid_through authorization_sha witness_sha operator_sha "
        "assessor_sha collector_sha accountant_sha independence_sha freshness_sha clock_sha unit "
        "allocation_sha retention_rule_sha family")
REVIEW=("schema policy_sha witness_sha audit_sha clock_receipt_sha closed_at "
        "ledger_reconciliation_sha records_sha invoices_sha")
FORBIDDEN=dict(status="HOLD_NO_GO",automatic_upgrade=False,authorization_issued=False,
               signatures_verified=False,external_clock_verified=False,
               source_independence_proved=False,real_utility_accepted=False)


class Issue(ValueError):
    pass


def need(ok,where,kind):
    if not ok:
        raise Issue(where+"."+kind)


def fields(obj,keys,path):
    need(type(obj) is dict,path,"expected_object")
    required=set(keys.split())
    diff=[path+"."+k+(".missing" if k in required else ".unexpected") for k in sorted(set(obj)^required)]
    if diff:
        raise Issue("|".join(diff))


def digest(s,path):
    try:
        T.hex_id(s)
    except ValueError:
        raise Issue(path+".digest_required") from None
    need(s not in ARCHIVE,path,"historical_material")
    return s


def number(x,path,lo=0,hi=10**12):
    need(type(x) is int and lo<=x<=hi,path,"integer_or_range")
    return x


def check_native():
    for mod in (T,G):
        p=Path(mod.__file__)
        need(sha256(p.read_bytes()).hexdigest()==REFERENCE[p.name],"native","source_mismatch")


def frozen_trial(path,pin):
    """Read one existing open registration. This connection cannot write to it."""
    check_native()
    db=sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
    try:
        got=db.execute("SELECT frozen,closed FROM trials WHERE pin=?",(pin,)).fetchone()
        need(got is not None,"trial","unregistered")
        need(got[1] is None,"trial","already_closed")
        return json.loads(got[0])
    finally:
        db.close()


def registration(frozen,pin):
    fields(frozen,"plan registered_at previous","trial")
    digest(pin,"trial.pin")
    need(H(frozen)==pin,"trial.pin","different")
    now=number(frozen["registered_at"],"trial.registered_at",1,CLOCK_LIMIT)
    plan=frozen["plan"]
    try:
        due=T.validate(plan,now)
    except (ValueError,TypeError,KeyError) as exc:
        raise Issue("trial.plan."+str(exc)) from None
    for i,c in enumerate(plan["clusters"]):
        for key in ("source_sha","task_sha"):
            digest(c[key],f"trial.clusters.{i}.{key}")
    return plan,due


def policy_check(policy,policy_sha,pin,plan,registered,due):
    fields(policy,POLICY,"authorization")
    p=policy
    need(p["schema"]=="local-paired-capture-policy-v1","authorization.schema","unsupported_or_historical")
    need(p["mode"] in ("synthetic","prospective"),"authorization.mode","unsupported")
    need(p["family"] in ("wsp","worker"),"authorization.family","unsupported")
    need(p["unit"] in (("SIM_TICK",) if p["mode"]=="synthetic" else ("USD_MICRO","CNY_MICRO","EUR_MICRO")),
         "authorization.unit","unsupported")
    for k,v in p.items():
        if k.endswith("_sha"):
            digest(v,"authorization."+k)
    ids=[p[k+"_sha"] for k in ("witness","operator","assessor","collector","accountant")]
    need(len(set(ids))==len(ids),"authorization","separate_parties_required")
    need(p["pin"]==pin,"authorization.pin","different")
    number(p["authorized_at"],"authorization.authorized_at",registered,min(c["opens"] for c in plan["clusters"])-1)
    number(p["valid_through"],"authorization.valid_through",due,CLOCK_LIMIT)
    need(H(p)==digest(policy_sha,"authorization.external_pin"),"authorization.external_pin","different")


def review_check(review,review_sha,policy,policy_sha,records,invoices,due,now):
    fields(review,REVIEW,"review")
    need(review["schema"]=="local-paired-capture-review-v1","review.schema","unsupported_or_historical")
    for k,v in review.items():
        if k.endswith("_sha"):
            digest(v,"review."+k)
    need(review["policy_sha"]==policy_sha,"review.policy_sha","different")
    need(review["witness_sha"]==policy["witness_sha"],"review.witness_sha","different")
    stop=number(review["closed_at"],"review.closed_at",due+1,min(now,policy["valid_through"]))
    need(review["records_sha"]==H(records),"review.records_sha","different")
    need(review["invoices_sha"]==H(invoices),"review.invoices_sha","different")
    need(H(review)==digest(review_sha,"review.external_pin"),"review.external_pin","different")
    return stop


def source(src,family,path,successful):
    basic="family record_sha"
    extra="index signature_sha256 duplicate_retained" if family=="wsp" else (
        "request_group_sha start_sequence first_terminal_presence_sequence label_sequence")
    fields(src,basic+" "+extra,path)
    need(src["family"]==family,path+".family","different")
    digest(src["record_sha"],path+".record_sha")
    if family=="wsp":
        number(src["index"],path+".index")
        need(src["duplicate_retained"] is False,path+".duplicate_retained","not_fresh")
        return digest(src["signature_sha256"],path+".signature_sha256")
    start=number(src["start_sequence"],path+".start_sequence")
    terminal=src["first_terminal_presence_sequence"]
    label=src["label_sequence"]
    if successful or terminal is not None or label is not None:
        number(terminal,path+".first_terminal_presence_sequence",start+1)
        if successful or label is not None:
            number(label,path+".label_sequence",terminal+1)
    return digest(src["request_group_sha"],path+".request_group_sha")


def item(record,path,policy,policy_sha,cluster,slot,artifact,stop):
    kind=record.get("kind")
    basic=COMMON+" kind"
    need(record.get("task_sha")==cluster["task_sha"],path+".task_sha","missing_or_different")
    if kind=="absent":
        fields(record,basic+" absence_sha observed_through",path)
        digest(record["absence_sha"],path+".absence_sha")
        number(record["observed_through"],path+".observed_through",cluster["due"]+1,stop)
        return None,None,"absent"
    need(kind=="returned",path+".kind","expected_returned_or_absent")
    fields(record,basic+" run score costs ack",path)
    r=record["run"]
    fields(r,"policy_sha operator_sha clock_receipt_sha receipt_sha loaded_sha started_at finished_at status origin",path+".run")
    need(r["policy_sha"]==policy_sha,path+".run.policy_sha","different")
    need(r["operator_sha"]==policy["operator_sha"],path+".run.operator_sha","different")
    for k in ("receipt_sha","clock_receipt_sha"):
        digest(r[k],path+".run."+k)
    need(r["loaded_sha"]==artifact,path+".run.loaded_sha","different")
    begin=number(r["started_at"],path+".run.started_at",cluster["opens"],stop)
    end=number(r["finished_at"],path+".run.finished_at",begin,stop)
    need(r["status"] in ("ok","failed"),path+".run.status","unsupported")
    ok=r["status"]=="ok"
    tag=source(r["origin"],policy["family"],path+".run.origin",ok)
    score=record["score"]
    if ok:
        fields(score,"assessor_sha run_sha evidence_sha retention_evidence_sha quality retention_bps scored_at",path+".score")
        end=number(score["scored_at"],path+".score.scored_at",end,stop)
        need(score["assessor_sha"]==policy["assessor_sha"],path+".score.assessor_sha","different")
        need(score["run_sha"]==H(dict(cluster=cluster["id"],slot=slot,task_sha=cluster["task_sha"],run=r)),
             path+".score.run_sha","different")
        for k in ("evidence_sha","retention_evidence_sha"):
            digest(score[k],path+".score."+k)
        quality=number(score["quality"],path+".score.quality",-10**9,10**9)
        retained=number(score["retention_bps"],path+".score.retention_bps",0,10000)
    else:
        need(score is None,path+".score","failed_score_must_be_null")
        quality=retained=None
    costs=record["costs"]
    fields(costs," ".join(T.COST),path+".costs")
    for k,v in costs.items():
        number(v,path+".costs."+k)
    ack=record["ack"]
    if ack is None:
        ack_at=None
        state="unacknowledged"
    else:
        fields(ack,"collector_sha proof_sha payload_sha ack_at",path+".ack")
        need(ack["collector_sha"]==policy["collector_sha"],path+".ack.collector_sha","different")
        digest(ack["proof_sha"],path+".ack.proof_sha")
        need(ack["payload_sha"]==H({k:v for k,v in record.items() if k!="ack"}),path+".ack.payload_sha","different")
        ack_at=number(ack["ack_at"],path+".ack.ack_at",end,stop)
        state="late" if ack_at>cluster["due"] else "ack_by_due"
    row=dict(cluster=cluster["id"],slot=slot,task_sha=record["task_sha"],loaded_sha=r["loaded_sha"],
        started_at=begin,finished_at=end,ack_at=ack_at,receipt_sha=r["receipt_sha"],
        status=r["status"],quality=quality,retention_bps=retained,costs=dict(costs))
    return row,tag,state


def allocations(invoices,policy,policy_sha,returned):
    """Every invoice line is assigned once. Zero amounts have to be declared and traced too."""
    fields(invoices,"policy_sha accountant_sha unit lines","invoices")
    for k,v in (("policy_sha",policy_sha),("accountant_sha",policy["accountant_sha"]),("unit",policy["unit"])):
        need(invoices[k]==v,"invoices."+k,"different")
    lines=invoices["lines"]
    need(type(lines) is list and len(lines)<=MAX_SLOTS*len(T.COST),"invoices.lines","list_or_limit")
    proofs=set()
    assigned=defaultdict(Counter)
    observed=Counter()
    n=0
    for j,line in enumerate(lines):
        path=f"invoices.lines.{j}"
        fields(line,"debit_sha category units allocations",path)
        ref=digest(line["debit_sha"],path+".debit_sha")
        need(ref not in proofs,path+".debit_sha","reused")
        proofs.add(ref)
        cat=line["category"]
        need(cat in T.COST,path+".category","unsupported")
        total=number(line["units"],path+".units",0,MAX_SLOTS*10**12)
        parts=line["allocations"]
        need(type(parts) is list and 0<len(parts)<=len(returned),path+".allocations","list_or_limit")
        n+=len(parts)
        need(n<=MAX_SLOTS*len(T.COST)*4,path+".allocations","limit")
        seen=set()
        spent=0
        for i,part in enumerate(parts):
            target=f"{path}.allocations.{i}"
            fields(part,"cluster slot units",target)
            key=(part["cluster"],part["slot"])
            need(key in returned and key not in seen,target,"absent_unknown_or_duplicate_pair")
            seen.add(key)
            units=number(part["units"],target+".units")
            assigned[key][cat]+=units
            spent+=units
        need(total==spent,path+".units","nonconserving")
        observed[cat]+=total
    for key,row in returned.items():
        for cat in T.COST:
            path=f"allocation.{key[0]}.{key[1]}.{cat}"
            need(cat in assigned[key],path,"no_allocation_record")
            need(assigned[key][cat]==row["costs"][cat],path,"measured_cost_mismatch")
    return dict(observed)


def assemble(streams):
    """Join a complete set of role-separated sidecars. Never assume an absent event."""
    lanes=("runs","assessments","costs","acknowledgments","absences")
    fields(streams," ".join(lanes),"streams")
    sections=("run","score","costs","ack","absence")
    indexed={}
    for lane,section in zip(lanes,sections,strict=True):
        rows=streams[lane]
        need(type(rows) is list and len(rows)<=MAX_SLOTS,"streams."+lane,"list_or_limit")
        collection={}
        for i,envelope in enumerate(rows):
            path=f"streams.{lane}.{i}"
            fields(envelope,COMMON+" "+section,path)
            key=tuple(envelope[k] for k in COMMON.split())
            need(all(type(k) is str for k in key),path,"identity")
            need(key not in collection,path,"duplicate")
            collection[key]=envelope[section]
        indexed[section]=collection
    runs=set(indexed["run"])
    absent=set(indexed["absence"])
    need(not runs&absent,"streams","conflicting_dispositions")
    for section in ("score","costs","ack"):
        need(not set(indexed[section])-runs,"streams."+section,"unmatched")
        missing=sorted(runs-set(indexed[section]))
        if missing:
            raise Issue("|".join(f"streams.{section}.{c}.{slot}.missing" for c,slot,_ in missing))
    joined=[]
    for key in sorted(runs|absent):
        identity=dict(zip(COMMON.split(),key,strict=True))
        if key in absent:
            fields(indexed["absence"][key],"absence_sha observed_through","streams.absences")
            joined.append(dict(identity,kind="absent",**indexed["absence"][key]))
        else:
            joined.append(dict(identity,kind="returned",**{k:indexed[k][key] for k in sections[:-1]}))
    return joined


def inspect(frozen,pin,policy,policy_sha,records,invoices,review,review_sha,now):
    """No ledger writes. Return the native book only after typed and reconciled evidence."""
    summary=dict(FORBIDDEN,book_available=False,defects=[],scheduled=None)
    try:
        check_native()
        number(now,"clock.now",1,CLOCK_LIMIT)
        plan,due=registration(frozen,pin)
        clusters={c["id"]:c for c in plan["clusters"]}
        slots=plan["slots"]
        expected={(k,s) for k in clusters for s in slots}
        summary.update(scheduled=len(expected),cluster_count=len(clusters),slot_count=len(slots))
        policy_check(policy,policy_sha,pin,plan,frozen["registered_at"],due)
        summary["mode"]=policy["mode"]
        need(type(records) is list and len(records)<=MAX_SLOTS,"records","expected_prospective_inventory")
        stop=review_check(review,review_sha,policy,policy_sha,records,invoices,due,now)
        exceptions=[]
        pairs=set()
        returned={}
        tags={}
        sources={}
        receipts=set()
        proofs=set()
        counts=Counter()
        issues=[]
        for i,record in enumerate(records):
            path=f"records.{i}"
            try:
                need(type(record) is dict,path,"expected_record")
                for k in ("cluster","slot","task_sha"):
                    need(type(record.get(k)) is str,path+"."+k,"missing_or_invalid")
                c,s=key=record["cluster"],record["slot"]
                need(key in expected and key not in pairs,path,"unknown_or_duplicate_pair")
                pairs.add(key)
                row,tag,state=item(record,path,policy,policy_sha,clusters[c],s,slots[s]["artifact_sha"],stop)
                if row is not None:
                    need(tags.setdefault(c,tag)==tag,path+".run.origin","cluster_mismatch")
                    need(sources.setdefault(tag,c)==c,path+".run.origin","source_reused_across_clusters")
                    token=row["receipt_sha"]
                    need(token not in receipts,path+".run.receipt_sha","reused")
                    receipts.add(token)
                    if record["ack"] is not None:
                        proof=record["ack"]["proof_sha"]
                        need(proof not in proofs,path+".ack.proof_sha","reused")
                        proofs.add(proof)
                    returned[key]=row
                    counts["failed" if row["status"]=="failed" else "successful"]+=1
                if row is not None and row["status"]=="failed":
                    exceptions.append(dict(index=i,reason="failed"))
                if state!="ack_by_due":
                    exceptions.append(dict(index=i,reason=state))
                counts[state]+=1
            except Issue as e:
                issues.extend(str(e).split("|"))
        for c,s in sorted(expected-pairs):
            issues.append(f"inventory.{c}.{s}.undeclared_disposition")
        summary.update(inventory=len(pairs),validated_rows=len(returned),exceptions=exceptions,
                       counts={k:counts[k] for k in ("successful","failed","absent","ack_by_due","unacknowledged","late")})
        if issues:
            return dict(summary,defects=issues),None
        need(len(expected)==len(returned)+counts["absent"] and
             len(returned)==counts["ack_by_due"]+counts["late"]+counts["unacknowledged"],"records","partition")
        summary["observed_costs"]=allocations(invoices,policy,policy_sha,returned)
        summary["unit"]=policy["unit"]
        summary["costs_unknown_for_absences"]=counts["absent"]
        summary["all_slots_have_cost_observations"]=not counts["absent"]
        book=dict(pin=pin,rows=[returned[k] for k in sorted(returned)],
                  **{k:plan[k] for k in ("metric_sha","environment_sha","evaluator_sha")})
        need(T.receipt_map(plan,book,pin,now)==returned,"native","receipt_mismatch")
        summary.update(book_sha=H(book),book_available=True,through=stop,
                       observations_missing_or_late=counts["absent"]+counts["unacknowledged"]+counts["late"])
        return summary,book
    except Issue as exc:
        summary["defects"].extend(str(exc).split("|"))
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError) as exc:
        summary["defects"].append("input."+type(exc).__name__)
    return summary,None


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ("ledger","pin","policy","policy_pin","inventory","review","review_pin"):
        cli.add_argument(k)
    cli.add_argument("--book",type=Path,help="optional new private file, never overwritten")
    args=cli.parse_args()
    try:
        frozen=frozen_trial(args.ledger,args.pin)
        inventory=T.load(args.inventory)
        fields(inventory,"streams invoices","inventory")
        records=assemble(inventory["streams"])
        report,book=inspect(frozen,args.pin,T.load(args.policy),args.policy_pin,records,
                            inventory["invoices"],T.load(args.review),args.review_pin,int(time.time()))
        if book is not None:
            # A later native close still rechecks this under its own write transaction.
            db=sqlite3.connect(Path(args.ledger).resolve().as_uri()+"?mode=ro",uri=True)
            try:
                for i,row in enumerate(book["rows"]):
                    used=db.execute("SELECT 1 FROM reserved WHERE category='receipt' AND key=?",
                                    (row["receipt_sha"],)).fetchone()
                    need(used is None,f"book.rows.{i}.receipt_sha","previously_reserved")
            finally:
                db.close()
        if book is not None and args.book:
            with os.fdopen(os.open(args.book,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f:
                f.write(T.canonical(book)+"\n")
    except (ValueError,TypeError,OSError,sqlite3.Error,RecursionError) as exc:
        reason=str(exc).split("|") if isinstance(exc,Issue) else ["input."+type(exc).__name__]
        report=dict(FORBIDDEN,book_available=False,defects=reason)
    print(json.dumps(report,sort_keys=True,indent=2))
    return 0 if report["book_available"] else 2


if __name__=="__main__":
    raise SystemExit(main())

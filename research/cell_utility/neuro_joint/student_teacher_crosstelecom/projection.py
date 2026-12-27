"""A structural shadow projection for the previously published telecom default logs."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path

from prefix import root,task_root
from ..student_teacher_crosslongest import train as fit

h,check = fit.h,fit.check
HERE = Path(__file__).parent
EVIDENCE = HERE.parents[1]/"recheck"/"exposure.json"
SOURCE = HERE.parent/"student_teacher_fresh"/"sources.json"
TEACHERS = ("gpt","claude","o4")
SEMANTICS = ("lookup","profile")
ROLE = {name:j for j,names in enumerate((
      ("get_customer_by_phone","get_customer_by_name"),
      ("get_customer_by_id",),
      ("get_details_by_id","get_bills_for_customer","get_data_usage"),
      ("get_available_plan_ids",),
      ("suspend_line","resume_line","send_payment_request","enable_roaming",
       "disable_roaming","refuel_data","transfer_to_human_agents"),
)) for name in names}
PINS = {
    "gpt":"8e1793f57a9e216514dbce1f93b44b0592d5904f1c5b97ab711906782107a1f2",
    "claude":"f49e540896fe91ab8631647f02eb777ef6fed5a6ebec545f43e71d0504e227b2",
    "o4":"1f46a6f296694bdb3ae203e6b379cdada0b8f17b648a4cf90d6343de1f1fb070",
}


def read(repo,teacher):
    frozen = json.loads(SOURCE.read_bytes())
    old = json.loads(EVIDENCE.read_bytes())
    filename, = (name for name in frozen if "_telecom_default_" in name
                 and Path(name).name.startswith(teacher+"-"))
    raw = (repo/filename).read_bytes()
    digest = sha256(raw).hexdigest()
    check(digest==PINS[teacher]==frozen[filename])
    record = json.loads(raw)
    meta = record["info"]
    tasks = defaultdict(dict)
    for episode in record["simulations"]:
        key = task_root("telecom",episode["task_id"])
        epoch = episode["trial"]
        check(epoch not in tasks[key])
        tasks[key][epoch] = episode["messages"]
    check(len(tasks)==114 and all(len(v)==4 for v in tasks.values()))
    identity = dict(path=filename,digest=digest,agent=meta["agent_info"]["implementation"],
             user=meta["user_info"]["implementation"],source=meta.get("git_commit"),
             file_overlap=digest in old["assets"]["tau_telecom"],tasks=len(tasks),
             task_overlap=len(set(tasks)&set(old["telecom_tasks"])),keys=root(sorted(tasks)))
    return tasks,identity


def frames(messages,meter):
    """Expose no user action, literal, tool value, identity or task metadata."""
    pending = {}
    for m in messages:
        role = m["role"]
        if role=="user" and m.get("tool_calls"):
            meter["hidden_calls"] += 1
            continue
        if role=="tool" and m.get("requestor")=="user":
            meter["hidden_results"] += 1
            continue
        if role=="tool":
            check(m["requestor"]=="assistant" and m["id"] in pending)
            index = pending.pop(m["id"])
            meter["results"] += 1
            yield "slot",index,not pending
            continue
        check(not pending)
        if role=="user":
            meter["users"] += 1
            yield "user",0,0
            continue
        check(role=="assistant")
        calls = m.get("tool_calls") or []
        if not calls:
            meter["reply"] += 1
            yield "reply",0,0
            continue
        first = calls[0]["name"]
        if first not in ROLE:
            raise ValueError("unregistered assistant method")
        pending = {c["id"]:i for i,c in enumerate(calls)}
        check(len(calls)==len(pending) and len(pending)<=224)
        meter["batches"] += 1
        meter["parallel"] += int(len(calls)>1)
        yield "calls",first,len(calls)
    if pending:
        meter["incomplete"] += 1


def stream(messages,semantics,predict,meter):
    """Compute the decision at the return. Pair the visible label only when it arrives."""
    pending = None
    seq = bytearray()
    prior = 5
    observed = depth = 0
    outputs = []
    for tag,x,v in frames(messages,meter):
        if tag=="slot":
            seq.append(32+x)
            if v:
                check(pending is None)
                pending = predict(context,bytes(seq))
                meter["predicted"] += 1
            continue
        if tag=="user":
            if pending is not None:
                meter["interrupted"] += 1
                pending = None
            observed |= 4
            seq.append(0)
            continue
        role = ROLE[x] if tag=="calls" else None
        if role==0 and semantics=="profile":
            role = 1
        if pending is not None:
            label = (0 if tag=="reply" else 1 if role!=4 else
                     3 if x=="transfer_to_human_agents" else 2)
            outputs.append((pending,label))
            pending = None
        if tag=="reply":
            seq.append(1)
            continue
        code = role*6+3*int(v>1)+min(depth,2)
        context = 48*code+8*prior+observed
        seq.extend([role+2,v])
        observed = (observed&3)|(2 if role==2 else 1 if role==4 else 0)
        prior = role
        depth += 1
    if pending is not None:
        meter["terminal"] += 1
    return outputs

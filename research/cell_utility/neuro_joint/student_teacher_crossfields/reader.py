"""Independent prefix/label event iterator for the pinned assistant archive."""
from pathlib import Path
from hashlib import sha256
import json
from prefix import task_root

ORIGINAL = Path(__file__).parents[1]/"student_teacher_crosstelecom"/"actions.json"
TEACHERS = ("gpt","claude","o4")
ROLES = (
    {"get_customer_by_phone","get_customer_by_name"}, {"get_customer_by_id"},
    {"get_details_by_id","get_bills_for_customer","get_data_usage"},
    {"get_available_plan_ids","can_send_mms","check_apn_settings","check_network_mode_preference",
     "check_network_status","check_status_bar","run_speed_test"},
    {"suspend_line","resume_line","send_payment_request","enable_roaming","disable_roaming",
     "refuel_data","transfer_to_human_agents"})
HANDSET = {"reboot_device","reseat_sim_card","reset_apn_settings","set_network_mode_preference",
           "toggle_data","toggle_data_saver_mode"}


def require(ok):
    if not ok:
        raise ValueError("unpaired archived frame")


def role(name,mode):
    if name in HANDSET:
        return 3 if mode=="service_lookup" else 4
    cat,=[i for i,group in enumerate(ROLES) if name in group]
    return cat


def archive(repo):
    targets=json.loads(ORIGINAL.read_bytes())["targets"]
    assignments={}
    users={}
    for label in TEACHERS:
        spec=targets[label]
        raw=(repo/spec["path"]).read_bytes()
        require(sha256(raw).hexdigest()==spec["digest"])
        cases={}
        for sample in json.loads(raw)["simulations"]:
            uid=task_root("telecom",sample["task_id"])
            require(assignments.setdefault(uid,sample["task_id"])==sample["task_id"])
            instances=cases.setdefault(uid,{})
            require(sample["trial"] not in instances)
            instances[sample["trial"]]=sample["messages"]
        require(len(cases)==114 and all(len(v)==4 for v in cases.values()))
        users[label]=cases
    require(len(assignments)==114)
    return assignments,users


def live(messages,mode):
    sequence=bytearray()
    slots={}
    returns=0
    closed=False
    prev=5
    flags=0
    for record in messages:
        what=record["role"]
        if what=="tool":
            if record["requestor"]=="user":
                continue
            require(record["requestor"]=="assistant")
            sequence.append(32+slots.pop(record["id"]))
            if not slots:
                require(not closed)
                yield "query",(state,bytes(sequence))
                closed=True
            continue
        calls=record.get("tool_calls") or []
        if what=="user" and calls:
            continue
        require(not slots)
        if what=="user":
            require(not closed)
            sequence.append(0)
            flags|=4
            continue
        require(what=="assistant")
        if calls:
            first=calls[0]["name"]
            active=role(first,mode)
        if closed:
            outcome=0 if not calls else 1 if active!=4 else 3 if first=="transfer_to_human_agents" else 2
            yield "outcome",outcome
            closed=False
        if not calls:
            sequence.append(1)
            continue
        slots={item["id"]:pos for pos,item in enumerate(calls)}
        require(len(calls)==len(slots) and len(slots)<=224)
        state=288*active+144*int(len(slots)>1)+48*min(returns,2)+8*prev+flags
        sequence.extend([2+active,len(slots)])
        flags=(flags&3)|{2:2,4:1}.get(active,0)
        prev=active
        returns+=1
    require(not closed)

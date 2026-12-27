"""Rebuild actual observed labels and decisions without the primary scorer or projector."""
from collections import defaultdict
from fractions import Fraction as F
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
from struct import unpack
import sys
from time import process_time_ns, perf_counter_ns
import numpy as np

from prefix import task_root

HERE = Path(__file__).parent
TEACHERS = ("gpt","claude","o4")
SOURCE = HERE.parent/"student_teacher_crosstelecom"/"actions.json"
ACTION = {"suspend_line","resume_line","send_payment_request","enable_roaming","disable_roaming","refuel_data"}
DEVICE = {"reboot_device","reseat_sim_card","reset_apn_settings","set_network_mode_preference",
          "toggle_data","toggle_data_saver_mode"}


def check(value):
    if not value:
        raise ArithmeticError("successor check failed")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def events(repo):
    order = defaultdict(list)
    for t,name in enumerate(TEACHERS):
        item = json.loads(SOURCE.read_bytes())["targets"][name]
        path = repo/item["path"]
        check(digest(path) == item["digest"])
        for run in json.loads(path.read_bytes())["simulations"]:
            task = task_root("telecom",run["task_id"])
            scope = run["task_id"].split("]")[0][1:]
            seen = [m for m in run["messages"]
                    if not (m["role"] == "user" and m.get("tool_calls"))
                    and not (m["role"] == "tool" and m.get("requestor") == "user")]
            ordinal = 0
            for previous, response in zip(seen,seen[1:]):
                if previous["role"] != "tool" or response["role"] != "assistant":
                    continue
                calls = response.get("tool_calls") or []
                first = calls[0]["name"] if calls else ""
                label = 0 if not calls else 3 if first=="transfer_to_human_agents" else 2 if first in ACTION else 1
                order[scope].append((task,run["trial"],t,ordinal,label,2 if first in DEVICE else label))
                ordinal += 1
    check(sum(map(len,order.values()))==10166)
    return {k:sorted(v) for k,v in order.items()}


def rebuild(repo, packet, early):
    groups = events(repo)
    schedules = list(permutations(range(3)))
    gaps = [3,12,48,1,2,4,8,16,32]
    pair = json.loads((HERE/"pair.json").read_bytes())
    reference = json.loads((HERE.parent/"student_teacher_crosscert"/"actions.json").read_bytes())
    check(digest(packet) == reference["packet"] and digest(early)==reference["early"])
    summary = sha256(b"FEE1")
    paired = sha256()
    final = {}
    index = 0
    with packet.open("rb") as data, early.open("rb") as actions:
        check(data.read(4)==b"HED1")
        for block in json.loads((HERE/"actions.json").read_bytes())["panels"]:
            n,u,m = unpack("<IIH",data.read(10))
            intent,mode = block["intent"],block["mode"]
            labels = groups[intent]
            check(len(labels)==n and u==block["states"] and m==468)
            raw_queue = data.read(2*n)
            data.seek(2*n,1)
            queue = np.frombuffer(raw_queue, "<u2")
            paired.update(raw_queue)
            paired.update(bytes(v[-2 if mode=="service_lookup" else -1] for v in labels))
            density = np.zeros((u,9,7),dtype=np.int64)
            for _ in range(m):
                data.seek(1,1)
                batches = np.frombuffer(data.read(168),np.uint8).reshape(6,4,7)
                prompts = np.frombuffer(data.read(6*u),np.uint8).reshape(u,6)
                cold = np.frombuffer(data.read(u),np.uint8) >> 7
                i,j,_ = schedules[index%6]
                direction = (index//6)%2
                index += 1
                accepted = batches[1-direction::2].reshape(-1,7)
                veto = np.zeros(145,dtype=np.uint8)
                np.maximum.at(veto,accepted[:,:6],1+accepted[:,6,None])
                options = veto[prompts[:, ::-1]]
                half = (options[np.arange(u),np.argmax(options>0,axis=1)]==1).astype(np.uint8)
                for gap,terminal in ((3<<(j*2),half),(1<<(2*i+direction),cold)):
                    known,wide,locked = np.frombuffer(actions.read(3*u),np.uint8).reshape(u,3).T
                    check(((locked==terminal)|(locked==2)).all())
                    density[:,gaps.index(gap),:] += np.stack([np.ones(u,dtype=np.uint8),known,
                        terminal,known!=terminal,wide==2,locked==2,locked==1], axis=1)
            table = defaultdict(lambda: np.zeros((9,4,7),dtype=np.int64))
            for state,(key,trial,teacher,ordinal,a,b) in zip(queue,labels,strict=True):
                table[teacher,key][:,a if mode=="service_lookup" else b] += density[state]
            for teacher, name in enumerate(TEACHERS):
                block = np.stack([table[k] for k in sorted(table) if k[0]==teacher])
                summary.update(block.astype("<u4"))
                final[mode,name,intent] = block
        check(not data.read(1) and not actions.read(1))
    check(index==2808 and summary.hexdigest()==pair["summary"] and paired.hexdigest()==pair["paired"])
    return final


def fmt(x):
    return round(float(x),10)


def economics(x, phase, record):
    items = x[:,:3] if phase == 3 else x[:,3:]
    n = items[:,:,:,0].sum(axis=(1,2))
    w = np.array([F(1,int(y)*len(n)) for y in n],dtype=object)
    means = np.tensordot(w,items.astype(object),axes=(0,0))
    count = items.sum(axis=0)
    baseline = count[:,:,0].sum(axis=0).tolist()
    check(baseline==record["target"])
    check(record["mismatch_rate"]==fmt(means[:,:,3].sum()) and record["mismatches"]==count[:,:,3].sum())

    def evidence(ticks,k,expected):
        by_label = means[ticks,:,k].sum(axis=0).tolist()
        gross = F(4*sum(by_label[2:])-sum(by_label[:2]))
        volume = F(sum(by_label))
        correct = count[ticks,:,k].sum(axis=0)
        takes = items[:,:,:,k][:,ticks,:].sum(axis=1)
        result = 4*(takes[:,2]+takes[:,3])-takes[:,0]-takes[:,1]
        ratio = [F(int(a),int(b)) for a,b in zip(result,n)]
        test = [fmt(gross),fmt(volume),int(correct[2]),int(correct[3]),int(correct[:2].sum()),
                *[fmt(F(int(correct[j]),baseline[j])) if baseline[j] else None for j in (2,3)],
                sum(v>0 for v in result),sum(v<0 for v in result),fmt(min(ratio)),fmt(max(ratio))]
        check(test == expected[:11])
        return gross,volume,result

    all_slots = list(range(items.shape[1]))
    always = evidence(all_slots,0,record["always"])[0]
    seen = evidence(all_slots,1,record["confirmed"])[0]
    cold,vol,tasks = evidence(all_slots,2,record["cold"])
    bare = F(means[:,:,4].sum())
    check(record["dictionary"]==fmt(bare))
    full = None
    for i,row in enumerate(record["choices"]):
        opened = [j for j in all_slots if not i>>j&1]
        closed = sorted(set(all_slots)-set(opened))
        early,budget,gain = evidence(opened,6,row)
        pending = items[:,:,:,4][:,closed].sum(axis=(1,2))+items[:,:,:,5][:,opened].sum(axis=(1,2))
        price = F(sum(w*pending.astype(object)))
        margin = early-max(seen,always,0)
        gross_ok = margin>0 and row[8]==0
        excess = cold-max(seen,always,0,early)
        ready = excess>0 and price<min(bare,1)
        delay = excess/price if ready and price else None
        bounds = [F(int(a),int(b)) for a,b in zip(tasks,pending) if b]
        item_limit = ((F(0) if np.any(tasks<0) else min(bounds) if bounds else None)
                      if ready else None)
        possible = ready and (item_limit is None or item_limit>0)
        check(row[11:]==[fmt(price),fmt(margin),bool(gross_ok),
              fmt(delay) if delay is not None else None,True,possible,
              fmt(item_limit) if item_limit is not None else None])
        if i==0:
            full = dict(early=str(early), volume=str(budget), cold=str(cold), cold_volume=str(vol),
                        confirmed=str(seen), delay=str(price), dictionary=str(bare),
                        gross_bound=str(delay) if delay is not None else None,
                        task_bound=str(item_limit) if item_limit is not None else None)
    return full


def run(repo,packet,early):
    archive = json.loads((HERE/"results.json").read_bytes())
    for file,d in archive["files"].items():
        check(digest(HERE/file)==d)
    rows = rebuild(repo, packet, early)
    reference = {}
    verified = 0
    for mode,data in archive["results"].items():
        reference[mode] = {}
        for name,record in data["cells"].items():
            teacher,intent,phase = name.split("/")
            pieces = [v for (m,t,i),v in rows.items() if (m,t)==(mode,teacher) and intent in (i,"all")]
            result = economics(np.concatenate(pieces),int(phase),record)
            reference[mode][name] = result
            verified += len(record["choices"])
            if teacher=="claude" and intent=="service_issue":
                for row in [record["cold"],record["confirmed"],*record["choices"]]:
                    check(row[2]==row[3]==0 and row[0]<=0)
        for stage,dataset in data["tests"].items():
            for p,counts in enumerate(dataset):
                checklists = []
                for key,record in data["cells"].items():
                    t,scope,step = key.split("/")
                    if scope=="all" or stage not in ("both",step):
                        continue
                    ix = p if step=="5" else sum(1<<j for j in range(3) if p & (3 << (2*j)))
                    check(archive["grants"][step][p]==ix)
                    choice = record["choices"][ix]
                    checklists.append([choice[0]>0,choice[0]>record["confirmed"][0],choice[12]>0,
                                        choice[8]==0,choice[13],choice[16]])
                check(np.array(checklists).sum(axis=0).tolist()==counts)
    return dict(files={f:digest(HERE/f) for f in ("results.json","audit.py")},
                tape=digest(packet),early=digest(early), reviewed=verified, exact=reference)


if __name__ == "__main__":
    check(len(sys.argv)==5)
    cpu,wall=process_time_ns(),perf_counter_ns()
    result=run(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(dict(total=[process_time_ns()-cpu,perf_counter_ns()-wall])),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))

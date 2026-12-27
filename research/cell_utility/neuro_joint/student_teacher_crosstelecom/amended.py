"""Preserve attempted assistant actions on the public default telecom tapes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

from . import actions as a

src,h,HERE,check = a.src,a.h,a.HERE,a.check
FILES = a.FILES+("AMENDMENT.md","amended.py","measure.py","test_amended.py")
SEMANTICS = src.SEMANTICS + tuple("service_"+key for key in src.SEMANTICS)
READ = frozenset(("can_send_mms","check_apn_settings","check_network_mode_preference",
                  "check_network_status","check_status_bar","run_speed_test"))
WRITE = frozenset(("reboot_device","reseat_sim_card","reset_apn_settings",
                   "set_network_mode_preference","toggle_data","toggle_data_saver_mode"))
DECLARATION = "ad1d2a633daa704ed30d8078d37fbbb6315b1af4a300ed156a36f27cac93de1d"


def adapt(messages,strict,meter):
    # Only the index of each role is used by the receiver. No request is constructed or sent.
    check(src.ROLE["refuel_data"]==4 and src.ROLE["get_available_plan_ids"]==3)
    for row in messages:
        if row["role"]=="assistant" and row.get("tool_calls"):
            calls = row["tool_calls"]
            name = calls[0]["name"]
            if name in READ or name in WRITE:
                meter["user_only_write" if name in WRITE else "user_only_read"] += 1
                role_name = "refuel_data" if name in WRITE and not strict else "get_available_plan_ids"
                yield dict(row,tool_calls=[dict(calls[0],name=role_name),*calls[1:]])
                continue
        yield row


def run(repo):
    declaration = (repo/"src"/"tau2"/"domains"/"telecom"/"user_tools.py").read_bytes()
    check(sha256(declaration).hexdigest()==DECLARATION)
    source,clock,heads,support,sizes = a.rebuild(repo)
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    docs,samples,meta = {},{},{}
    times = dict(training=clock)
    for teacher in src.TEACHERS:
        start = h.now()
        groups,meta[teacher] = src.read(repo,teacher)
        docs[teacher],samples[teacher] = {},{}
        times[teacher] = dict(read=h.elapsed(start))
        for convention in SEMANTICS:
            tick = h.now()
            mode = convention.removeprefix("service_")
            worker = a.Map(heads,support)
            counts = Counter()
            data = {}
            for key,episodes in sorted(groups.items()):
                data[key] = []
                for _,messages in sorted(episodes.items()):
                    visible = adapt(messages,mode!=convention,counts)
                    data[key].extend(src.stream(visible,mode,worker,counts))
            total = sum(map(len,data.values()))
            check(worker.count==counts["predicted"]==total+counts["terminal"]+counts["interrupted"])
            docs[teacher][convention] = dict(steps=total,signature=worker.digest.hexdigest(),
                    distinct=len(worker.full),coarse=len(worker.coarse),
                    empty=sum(not points for points in data.values()),**counts)
            samples[teacher][convention] = data
            times[teacher][convention] = dict(total=h.elapsed(tick),lookup=worker.lookup)
        check(len(set(r["steps"] for r in docs[teacher].values()))==1)
    check(len(set(row["keys"] for row in meta.values()))==1)
    return dict(source=source,files=files,targets=meta,coverage=docs),times,samples,sizes


if __name__=="__main__":
    check(len(sys.argv)==3)
    a.fit.t.deliver(*run(Path(sys.argv[2]))[:2])

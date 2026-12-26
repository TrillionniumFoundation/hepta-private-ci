"""Isolated subset of the pinned tau2 telecom simulation for paid read-only observations.

Load original Pydantic models, tool methods and sync functions. The CLI, user and LLM
orchestration, file discovery and optional logging dependencies are intentionally absent.
"""
import ast
from datetime import date
from collections import Counter
from hashlib import sha1
import json
import logging
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from types import SimpleNamespace

import pydantic

from project_cases import TAU,load
from sense_prepare import HERE,check,digest,dump,pin

MODULE = "src/tau2/"
DOMAIN = "domains/telecom/"
DATA = "data/tau2/domains/telecom/"
SETUP = {
    "assistant":set("set_data_usage disable_roaming enable_roaming suspend_line_for_overdue_bill".split()),
    "user":set(("set_user_info set_user_location set_network_mode_preference simulate_network_search "
        "turn_airplane_mode_on turn_data_off remove_app_permission turn_roaming_off unseat_sim_card "
        "set_wifi_calling turn_roaming_on break_apn_mms_setting break_vpn turn_data_saver_mode_on "
        "break_apn_settings lock_sim_card").split())
}
LOOKUP = "get_customer_by_phone"
DETAIL = "get_details_by_id"
USAGE = "get_data_usage"
SIM = "check_sim_status"
READ = {"assistant":{LOOKUP,DETAIL,USAGE},"user":{SIM}}


class Snapshot:
    def __init__(self,repo):
        self.git = ["git","-C",str(repo),"--no-lazy-fetch"]
        self.names = {}
        check(subprocess.check_output(self.git+["rev-parse",TAU+"^{commit}"]).decode().strip()==TAU,"root")

    def read(self,path):
        key = subprocess.check_output(self.git+["rev-parse",TAU+":"+path]).decode().strip()
        data = subprocess.check_output(self.git+["cat-file","blob",key])
        check(sha1(b"blob %d\0"%len(data)+data).hexdigest()==key,"source check")
        self.names[path] = key
        return data.decode()

    def data(self,name):
        return self.read(DATA+name)

    def source(self,name):
        return self.read(MODULE+name+".py")


def definitions(snapshot):
    # Extract the named upstream definitions. Reject rather than replace unused features.
    def outside(*args,**kwargs):
        raise RuntimeError("outside the read-only experiment")
    logger = logging.getLogger("paid-tau")
    logger.propagate = False
    logger.addHandler(logging.NullHandler())
    scope = dict(__name__="tau_observation_subset",logger=logger,Tool=object,TelecomRegionalSettings=object,
                 get_pydantic_hash=outside,update_pydantic_model_with_dict=outside,load_file=outside,
                 dump_file=outside,as_tool=outside,get_dict_hash=outside,describe_regional_tool=outside)

    def select(name,names=None,methods=(),imports=True):
        source = snapshot.source(name)
        tree = ast.parse(source)
        keep = []
        for node in tree.body:
            if isinstance(node,(ast.Import,ast.ImportFrom)):
                key = node.module if isinstance(node,ast.ImportFrom) else node.names[0].name
                if imports and key and (key.split(".")[0] in sys.stdlib_module_names or key=="pydantic"):
                    keep.append(node)
            elif isinstance(node,(ast.ClassDef,ast.FunctionDef)):
                if names is None or node.name in names:
                    keep.append(node)
                if isinstance(node,ast.ClassDef):
                    keep.extend(f for f in node.body if isinstance(f,ast.FunctionDef)
                                and (node.name,f.name) in methods)
            elif isinstance(node,(ast.Assign,ast.AnnAssign)) and names is None:
                keep.append(node)
        tree.body = keep
        exec(compile(tree,name,"exec",dont_inherit=True),scope)
    select("utils/pydantic_utils",{"BaseModelNoExtra"})
    select("environment/db",{"DB"})
    select("environment/toolkit")
    select("utils/text_match")
    select(DOMAIN+"data_model")
    select(DOMAIN+"user_data_model")
    # Don't rebind the datetime module used by the model definitions.
    clock = ast.parse(snapshot.source(DOMAIN+"utils"))
    clock.body = [n for n in clock.body if (isinstance(n,ast.ImportFrom) and n.module=='datetime') or
                  isinstance(n,ast.FunctionDef) and n.name in {"get_today","get_now"}]
    timer = {}
    exec(compile(clock,"telecom-clock","exec",dont_inherit=True),timer)
    scope["get_today"] = timer["get_today"]
    select(DOMAIN+"tools")
    select(DOMAIN+"user_tools")
    scope["EnvFunctionCall"] = SimpleNamespace
    select("environment/environment",set(),{("Environment","run_env_function_call")},False)
    select(DOMAIN+"environment",set(),{("TelecomEnvironment","sync_tools")},False)
    return SimpleNamespace(**scope)


class Simulator:
    def __init__(self,repo):
        self.snapshot = Snapshot(repo)
        self.src = definitions(self.snapshot)
        self.main = self.src.TelecomDB.model_validate(tomllib.loads(self.snapshot.data("db.toml")))
        self.other = self.src.TelecomUserDB.model_validate(tomllib.loads(self.snapshot.data("user_db.toml")))

    def open(self,initial):
        return Session(self,initial)


class Session:
    def __init__(self,base,initial):
        src = base.src
        self.tools = src.TelecomTools(base.main.model_copy(deep=True))
        self.user_tools = src.TelecomUserTools(base.other.model_copy(deep=True))
        self.sync_tools = src.sync_tools.__get__(self)
        self.apply = src.run_env_function_call.__get__(self)
        check(not initial.get("initialization_data") and not initial.get("message_history"),"unsupported initial state")
        self.started = 0
        for request in initial["initialization_actions"]:
            check(set(request)=={"env_type","func_name","arguments"} and
                  request["func_name"] in SETUP[request["env_type"]],"unsupported initialization")
            self.apply(SimpleNamespace(**request))
            self.started += 1
        self.sync_tools()
        self.audit = []
        self.initial = self.stamp()

    def stamp(self):
        return pin(dump([self.tools.db.model_dump(mode="json"),self.user_tools.db.model_dump(mode="json")]))

    def read(self,side,name,**kwargs):
        check(name in READ[side],"not a paid read")
        obj = self.user_tools if side=="user" else self.tools
        op = obj.tools[name]
        check(op.__tool_type__.value=="read" and op.__mutates_state__ is False,"read metadata")
        value = obj.use_tool(name,**kwargs)
        self.sync_tools()
        check(self.stamp()==self.initial,"changed state")
        self.audit.append(name)
        return value


def digits(value):
    return "".join(c for c in value if c.isdigit())


def disclosed(task):
    # Assumption of a cooperating simulated customer. No contact details reach the learner.
    t = task["user_scenario"]["instructions"]
    tokens = re.findall(r"\b\d{3}-\d{3}-\d{4}\b",t["known_info"])
    check(len(tokens)==1,"customer number required")
    return tokens[0],("abroad" in t["known_info"].lower()),t["reason_for_call"]


class Panel:
    """Expose one feature bundle at a time. Check account then the caller's own line."""
    def __init__(self,read,contact):
        self.read = read
        self.contact = contact
        self.uid = None
        self.lid = None
        self.done = set()

    def buy(self,field):
        check(field not in self.done and field in {"line","usage","sim"},"observation")
        if field=="line":
            account = self.read("assistant",LOOKUP,phone_number=self.contact)
            self.uid = account.customer_id
            for key in account.line_ids:
                line = self.read("assistant",DETAIL,id=key)
                if digits(line.phone_number)==digits(self.contact):
                    check(line.line_id==key,"line")
                    self.lid = key
                    break
            check(self.lid is not None,"no matching line")
            expired = line.contract_end_date is not None and line.contract_end_date<date(2025,2,25)
            value = (int(line.status.value=="Suspended"),int(line.roaming_enabled),int(expired))
        elif field=="usage":
            check(self.lid is not None,"line before usage")
            x = self.read("assistant",USAGE,customer_id=self.uid,line_id=self.lid)
            check(x["line_id"]==self.lid,"usage line")
            value = int(x["data_used_gb"]>=x["data_limit_gb"]+x["data_refueling_gb"])
        else:
            check(self.lid is not None,"line before simulated user report")
            report = self.read("user",SIM)
            check(report in {"Your SIM card is active and working.","No SIM card detected in the phone.",
                    "The SIM card is locked with a PIN code.","The SIM card is locked with a PUK code."},"SIM report")
            value = int("locked" in report)
        self.done.add(field)
        return value


def smoke(repo):
    sim = Simulator(repo)
    tasks,parts = load(repo,"telecom")
    counts,all_calls = Counter(),Counter()
    setups = 0
    for key in parts["A"]:
        task = tasks[key]
        phone,abroad,reason = disclosed(task)
        case = sim.open(task["initial_state"])
        setups += case.started
        port = Panel(case.read,phone)
        line = port.buy("line")
        counts[reason,abroad,line,port.buy("usage"),port.buy("sim")] += 1
        all_calls.update(case.audit)
    return dict(upstream=TAU,origins=sim.snapshot.names,src=digest(HERE/"tele_read.py"),pydantic=pydantic.__version__,
                count=len(parts["A"]),setups=setups,calls=dict(all_calls),groups=len(counts),
                multiplicity=sorted(counts.values()))


if __name__=="__main__":
    print(json.dumps(smoke(Path(sys.argv[1])),indent=2,sort_keys=True))

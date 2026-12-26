"""A narrow adapter for the pinned public τ² mock device.

Only the scripted user invokes mock methods. Decisions receive compact answers,
never raw tool returns, arguments, recipes, identifiers or the simulator object.
"""
import ast
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import tomllib

from pydantic import BaseModel,ConfigDict

from prefix import task_root
from ...data import require

HERE = Path(__file__).resolve().parent
REV = "9daa383b5fe51615248e320759c86a9e100ba5fa"
DOMAIN = "tau2/domains/telecom/"
PINS = {
    "data_model.py":"54e95d47c9e73da268bc7ac4d7969d4f8a03f013",
    "user_data_model.py":"78288cfc3f27cef39b4f7016d6b4646480338ecf",
    "tools.py":"8fd853313a297568d0ea7380aeaf53ee63d01fda",
    "user_tools.py":"f69c60dbf7b9edfd5b59c64682c26f5ff9b42071",
    "environment.py":"0acd01b734f7a750da6fe2c0472d4a1b8f3f1ade",
    "db.toml":"6c8a639d85896a049a5daf87332107a840a55aac",
    "user_db.toml":"1def9a98eabf1d4a5fc95a67387ec294f56196d8",
    "tasks.json":"6f41a5e3489e187fa247d729706509d8250a31c1",
}
# Public mock API constants. No recorded arguments are used as policy output.
PERMISSION = "grant_app_permission"
ACTIONS = (
    ("toggle_airplane_mode",{}),
    ("reseat_sim_card",{}),
    ("toggle_data",{}),
    ("set_network_mode_preference",{"mode":"4g_5g_preferred"}),
    ("toggle_wifi_calling",{}),
    (PERMISSION,{"app_name":"messaging","permission":"sms"}),
    (PERMISSION,{"app_name":"messaging","permission":"storage"}),
    ("reset_apn_settings",{}),
    ("reboot_device",{}),
)
INIT = {"set_user_info","set_network_mode_preference","set_wifi_calling",
        "unseat_sim_card","remove_app_permission","break_apn_mms_setting",
        "turn_airplane_mode_on","turn_data_off"}
READS = ("check_network_status","check_network_mode_preference",
         "check_wifi_calling_status","check_apn_settings","check_app_permissions")
CHECK = "can_send_mms"
GOAL = "assert_can_send_mms"
MOCK = INIT | {name for name,_ in ACTIONS} | set(READS) | {CHECK,GOAL}
HELPERS = {
    "device","surroundings","_check_status_bar","_disconnect_vpn","_check_sim_status",
    "_check_network_status","_check_network_mode_preference","_check_wifi_calling_status",
    "_check_apn_settings","_check_app_permissions","_get_mobile_data_working",
    "_toggle_airplane_mode","_reseat_sim_card","_toggle_data","_set_network_mode_preference",
    "_toggle_wifi_calling","_grant_app_permission","_reset_apn_settings","_reboot_device",
    "simulate_network_search","_can_send_mms",
}
ACCOUNT = {"_get_line_by_phone","_get_line_by_id","_get_plan_by_id","_get_bill_by_id",
           "get_customer_by_phone","_get_bills_awaiting_payment"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def blob(repo,name):
    """Identity of the public source tree and path are both fixed."""
    path = ("src/" if name.endswith(".py") else "data/")+DOMAIN+name
    base = ["git","--no-lazy-fetch","--no-replace-objects","-C",str(repo)]
    oid = subprocess.check_output(base+["rev-parse",REV+":"+path]).decode().strip()
    require(oid==PINS[name],"public object version")
    return subprocess.check_output(base+["cat-file","blob",oid])


def classes(repo):
    env = dict(BaseModelNoExtra=Strict,DB=Strict,__name__=__name__)
    for source in ("data_model.py","user_data_model.py"):
        keep = [n for n in ast.parse(blob(repo,source)).body if
                isinstance(n,(ast.ClassDef,ast.Assign)) or
                (isinstance(n,ast.ImportFrom) and n.module in {"typing","enum","pydantic"}) or
                (isinstance(n,ast.Import) and all(a.name in {"pydantic","datetime"} for a in n.names))]
        exec(compile(ast.Module(keep,[]),source,"exec"),env)

    def extract(source,cls,names):
        nodes = ast.parse(blob(repo,source)).body
        [c] = [n for n in nodes if isinstance(n,ast.ClassDef) and n.name==cls]
        defs = [n for n in c.body if isinstance(n,ast.FunctionDef) and n.name in names]
        require({n.name for n in defs}==names,"mock inventory")
        for f in defs:
            if f.name not in {"device","surroundings"}:
                f.decorator_list = []
        imports = [n for n in nodes if (isinstance(n,ast.ImportFrom) and n.module=="typing")
                   or (isinstance(n,ast.FunctionDef) and n.name=="_phone_digits")]
        exec(compile(ast.Module(imports+defs,[]),source,"exec"),env)
        return type(cls,(),{name:env[name] for name in names})

    accounts = extract("tools.py","TelecomTools",ACCOUNT)
    users = extract("user_tools.py","TelecomUserTools",MOCK|HELPERS)
    sync = extract("environment.py","TelecomEnvironment",{"sync_tools"})
    def database(cls,name):
        return env[cls].model_validate(tomllib.loads(blob(repo,name).decode()))
    return (accounts,users,sync,database("TelecomDB","db.toml"),
            database("TelecomUserDB","user_db.toml"))


@dataclass(repr=False,frozen=True)
class Recipe:
    initial: tuple
    expected: bool
    assertion: bool


def inventory(repo,old):
    """Training code never executes the held recipes. Do not read reference actions."""
    all_cases = json.loads(blob(repo,"tasks.json"))
    labels = {task_root("telecom",t["id"]) for t in all_cases}
    require(len(labels)==len(all_cases)==2285 and len(old)==114 and set(old)<=labels,
            "telecom roster")
    panels = dict(train=[],four=[],many=[])
    signatures,identity = set(),set()
    previous = 0
    for t in all_cases:
        state = t["initial_state"]
        actions = state["initialization_actions"]
        criteria = t["evaluation_criteria"]
        goals = criteria["env_assertions"] or []
        if (criteria["reward_basis"]!=["ENV_ASSERTION"] or len(goals)!=1
                or goals[0]["func_name"]!=GOAL or any(a["env_type"]!="user" for a in actions)):
            continue
        require(state["initialization_data"] is None and state["message_history"] is None
                and all(a["func_name"] in INIT for a in actions),"initialization methods")
        goal = goals[0]
        require(goal["env_type"]=="user" and goal["arguments"]=={"expected_status":True}
                and goal["assert_value"] is True,"positive terminal assertion")
        initial = tuple((a["func_name"],a["arguments"]) for a in actions)
        account = [args for method,args in initial if method=="set_user_info"]
        require(len(account)==1,"one simulated identity")
        signature = tuple(sorted((method,json.dumps(args,sort_keys=True))
                                 for method,args in initial if method!="set_user_info"))
        require(signature not in signatures,"overlapping fault combination")
        signatures.add(signature)
        if task_root("telecom",t["id"]) in old:
            previous += 1
            continue
        identity.add(json.dumps(account,sort_keys=True))
        n = len(signature)
        require(1<=n<=8,"fault count")
        which = "train" if n<=3 else ("four" if n==4 else "many")
        panels[which].append(Recipe(initial,goal["arguments"]["expected_status"],
                                    goal["assert_value"]))
    sizes = {k:len(v) for k,v in panels.items()}
    require(sizes==dict(train=82,four=69,many=92) and previous==5 and len(identity)==1,
            "fixed partition")
    return panels,dict(sizes=sizes,previous=previous,templates=len(signatures),
                       simulated_accounts=len(identity),total=len(labels))


def boolean(text,on,off):
    require(text in (on,off),"unexpected simulated user response")
    return text==on


def answers(network,mode,wifi,apn,permissions):
    """Convert only user-facing responses to a cooperative user's finite replies."""
    def field(text,prefix):
        [value] = [s[len(prefix):] for s in text.splitlines() if s.startswith(prefix)]
        return value
    possible = {"2g_only","3g_only","4g_only","4g_5g_preferred"}
    pref = field(mode,"Network Mode Preference: ")
    require(pref in possible,"mode")
    features = (
        boolean(field(network,"Airplane Mode: "),"ON","OFF"),
        boolean(field(network,"SIM Card Status: "),"active","missing"),
        boolean(field(network,"Mobile Data Enabled: "),"Yes","No"),
        pref=="2g_only",
        boolean(wifi,"Wi-Fi Calling is currently turned ON.","Wi-Fi Calling is currently turned OFF."),
        field(apn,"MMSC URL (for picture messages): ")!="Not Set",
    )
    marker = "has permission for: "
    if marker in permissions:
        granted = permissions.split(marker)[1].rstrip(".").split(", ")
    else:
        require("currently has no permissions granted" in permissions,"app status")
        granted = []
    return features+("sms" in granted,"storage" in granted)


class Local:
    """Official initialization and synchronization, limited to the chosen mock slice."""
    def __init__(self,library,recipe):
        accounts,users,sync,db,user_db = library
        self.world = sync()
        self.world.tools = accounts()
        self.world.tools.db = db  # Only six read methods exist on this object.
        self.world.user_tools = users()
        self.world.user_tools.db = user_db.model_copy(deep=True)
        self.world.sync_tools()
        self.expected = recipe.expected
        self.assertion = recipe.assertion
        for name,args in recipe.initial:
            require(name in INIT,"initialization whitelist")
            self._call(name,**args)

    def copy(self):
        """Share just immutable account lookups. Each action acts on a fresh device."""
        replica = object.__new__(Local)
        w = self.world
        replica.world = type(w)()
        replica.world.tools = w.tools
        replica.world.user_tools = type(w.user_tools)()
        replica.world.user_tools.db = w.user_tools.db.model_copy(deep=True)
        replica.expected,replica.assertion = self.expected,self.assertion
        return replica

    def _call(self,name,/,**args):
        require(name in MOCK,"mock method")
        result = getattr(self.world.user_tools,name)(**args)
        self.world.sync_tools()
        return result

    def read(self):
        return answers(*(self._call(name,app_name="messaging") if name=="check_app_permissions"
                         else self._call(name) for name in READS))

    def request(self,index):
        require(0<=index<len(ACTIONS),"request index")
        name,args = ACTIONS[index]
        self._call(name,**args)

    def available(self):
        return boolean(self._call(CHECK),"Your messaging app can send MMS messages.",
                       "Your messaging app cannot send MMS messages.")

    def terminal(self):
        value = self._call(GOAL,expected_status=self.expected)
        require(type(value) is bool,"boolean goal")
        return value==self.assertion

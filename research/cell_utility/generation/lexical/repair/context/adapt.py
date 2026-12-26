"""New task context. Official mock methods only, no external service actions."""
import ast
from dataclasses import dataclass
import json
from types import SimpleNamespace

from prefix import task_root
from ....data import require
from .. import simulator as sim
from ..queries.audit import protected

SPEED = ("assert_internet_speed","assert_mobile_data_status")
CONTEXT = {"set_user_location","turn_roaming_off","enable_roaming"}
OMIT = CONTEXT|{"set_user_info"}
INIT = sim.INIT | (CONTEXT-{"enable_roaming"}) | {"turn_data_saver_mode_on"}
ADDED = {"set_user_location","turn_roaming_off","_toggle_roaming","toggle_roaming",
         "turn_data_saver_mode_on","check_data_restriction_status","_check_data_restriction_status",
         "toggle_data_saver_mode","_toggle_data_saver_mode","run_speed_test","_run_speed_test",*SPEED}
MORE = ("toggle_roaming","toggle_data_saver_mode")
ALLOWED = sim.MOCK|ADDED


@dataclass(frozen=True,repr=False)
class Recipe:
    initial: tuple
    speed: bool
    tests: tuple


def signature(initial):
    return tuple(sorted((name,json.dumps(args,sort_keys=True)) for name,args in initial
                        if name not in OMIT))


def panels(repo,old):
    previous,_ = sim.inventory(repo,old)
    train = {signature(t.initial) for t in previous["train"]}
    larger = {signature(t.initial) for k in ("four","many") for t in previous[k]}
    groups = dict(mms=[],home_speed=[],away_speed=[])
    labels = set()
    accounts = set()
    available = 0
    bases = set()
    for t in json.loads(sim.blob(repo,"tasks.json")):
        label = task_root("telecom",t["id"])
        if label in old:
            continue
        state = t["initial_state"]
        e = t["evaluation_criteria"]
        calls = state["initialization_actions"]
        tests = e["env_assertions"] or []
        if e["reward_basis"]!=["ENV_ASSERTION"]:
            continue
        criteria = tuple(sorted(a["func_name"] for a in tests))
        if criteria not in ((sim.GOAL,),SPEED):
            continue
        account = [a["func_name"] for a in calls if a["env_type"]=="assistant"]
        if account not in ([],["enable_roaming"]):
            continue
        speed = criteria==SPEED
        if not speed and not account:
            continue
        if any(a["func_name"] not in INIT|{"enable_roaming"} for a in calls):
            continue
        require(not state["initialization_data"] and not state["message_history"],"simple tasks")
        initial = tuple((a["func_name"],a["arguments"]) for a in calls)
        require(all(a["env_type"]==("assistant" if a["func_name"]=="enable_roaming" else "user")
                    for a in calls),"initialization roles")
        names = {a for a,_ in initial}
        require(names&CONTEXT==(CONTEXT if account else set()),"context pattern")
        if account:
            require([args for method,args in initial if method=="set_user_location"]==[{"abroad":True}],
                    "explicit mock location")
        if not speed:
            available += 1
            key = signature(initial)
            if len(key)<4:
                continue
            require(key not in bases and key not in train,"base combination split")
            bases.add(key)
        accounts.add(json.dumps([args for method,args in initial if method=="set_user_info"],
                                sort_keys=True))
        require(label not in labels and all(a["env_type"]=="user" and a["assert_value"] is True
                                           for a in tests),"assertion scope")
        labels.add(label)
        group = ("away_speed" if account else "home_speed") if speed else "mms"
        groups[group].append(Recipe(initial,speed,
            tuple((a["func_name"],a["arguments"],a["assert_value"]) for a in tests)))
    counts = {k:len(v) for k,v in groups.items()}
    require(available==242 and counts==dict(mms=160,home_speed=11,away_speed=12)
            and len(labels)==183,"predeclared tasks")
    return groups,dict(panel=counts,accounts=len(accounts),larger_overlap=len(bases&larger),
                       training_overlap=len(bases&train),main_candidates=available)


def extended(repo):
    accounts,users,sync,db,user_db = sim.classes(repo)
    # The telecom method bodies share the already pinned type definitions. No logger output.
    env = dict(users.toggle_data.__globals__,logger=SimpleNamespace(info=lambda *args:None))
    def extend(cls,source,methods):
        [c] = [node for node in ast.parse(sim.blob(repo,source)).body
               if isinstance(node,ast.ClassDef) and node.name==cls.__name__]
        nodes = [n for n in c.body if isinstance(n,ast.FunctionDef) and n.name in methods]
        require({n.name for n in nodes}==methods,"method allowlist")
        for n in nodes:
            n.decorator_list = []
        exec(compile(ast.Module(nodes,[]),source,"exec"),env)
        return type("Context"+cls.__name__,(cls,),{name:env[name] for name in methods})
    accounts = extend(accounts,"tools.py",{"get_customer_by_id","_get_target_line","enable_roaming"})
    users = extend(users,"user_tools.py",ADDED)
    return accounts,users,sync,db,user_db


@dataclass(frozen=True)
class Answers:
    speed: bool
    abroad: bool
    preference: bool
    saver: bool
    bits: tuple

    @property
    def count(self):
        # Five original questions, location, and a restriction question for speed.
        return 6+int(self.speed)


class Scenario(sim.Local):
    def __init__(self,library,recipe):
        accounts,users,sync,db,user_db = library
        self.world = sync()
        self.world.tools = accounts()
        self.world.tools.db = db.model_copy(deep=True)
        self.world.user_tools = users()
        self.world.user_tools.db = user_db.model_copy(deep=True)
        self.world.sync_tools()
        self.tests,self.speed = recipe.tests,recipe.speed
        for name,args in recipe.initial:
            if name=="enable_roaming":
                # Sole account mutation is an official public *initial* state instruction.
                self.world.tools.enable_roaming(**args)
                self.world.sync_tools()
            else:
                require(name in INIT,"permitted initial user state")
                self._call(name,**args)

    def copy(self):
        # Only the post-initialization account lookups are used by interactive calls.
        replica = object.__new__(Scenario)
        w = self.world
        replica.world = type(w)()
        replica.world.tools = w.tools
        replica.world.user_tools = type(w.user_tools)()
        replica.world.user_tools.db = w.user_tools.db.model_copy(deep=True)
        replica.tests,replica.speed = self.tests,self.speed
        return replica

    def _call(self,name,/,**params):
        require(name in ALLOWED,"mock methods only")
        result = getattr(self.world.user_tools,name)(**params)
        self.world.sync_tools()
        return result

    def ask(self):
        # The scripted user answers the location question explicitly. The device
        # response alone would not establish it.
        abroad = self.world.user_tools.surroundings.is_abroad
        answers = [self._call(k,app_name="messaging") if k=="check_app_permissions"
                   else self._call(k) for k in sim.READS]
        [preference] = [s for s in answers[0].splitlines() if s.startswith("Data Roaming Enabled: ")]
        enabled = sim.boolean(preference,"Data Roaming Enabled: Yes","Data Roaming Enabled: No")
        restricted = False
        if self.speed:
            restricted = sim.boolean(self._call("check_data_restriction_status"),
                                     "Data Saver mode is ON (limits data usage).",
                                     "Data Saver mode is OFF.")
        return Answers(self.speed,abroad,enabled,restricted,sim.answers(*answers))

    def terminal(self):
        checks = []
        for method,args,expected in self.tests:
            value = self._call(method,**args)
            require(type(value) is bool,"official terminal predicate")
            checks.append(value==expected)
        return all(checks)


def frame(user):
    frozen = protected(user)
    d = frozen["device"]
    d.pop("roaming_enabled")
    if user.speed:
        d.pop("data_saver_mode")
    return frozen,user.world.tools.db.model_dump()


def execute(initial,view,mask,adapt):
    user = initial.copy()
    reference = frame(user)
    require(user.ask()==view and frame(user)==reference,"user-visible reply")
    written = 0
    def check():
        require(frame(user)==reference,"protected fields")
    require(mask>=0 and mask<(16 if view.speed else 512),"requested operation set")
    for i in range(9):
        if mask&(1<<i):
            user.request(i)
            written += 1
            check()
    if adapt:
        for i,needed in enumerate((view.abroad and not view.preference,view.speed and view.saver)):
            if needed:
                user._call(MORE[i])
                written += 1
                check()
    if view.speed:
        user._call("run_speed_test")  # A single visible report, never used as the goal.
    else:
        user.available()
    passed = user.terminal()
    check()
    require(not user.world.user_tools.device.active_apn_settings.reset_at_reboot,"pending repair")
    return passed,written,user.world.user_tools.db

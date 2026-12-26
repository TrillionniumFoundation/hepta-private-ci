"""Order of the current short answers, decision, single service, and optional learning."""
from dataclasses import dataclass
import numpy as np

from ....data import require
from .. import fit
from ..queries.audit import protected
from ..simulator import Local,classes,inventory
from .learn import initial,decision,learn,coverage


@dataclass(frozen=True,repr=False)
class Result:
    reported: bool
    success: bool
    final: object


class Ordinary:
    """Per-process cache, keyed by the mock identity and an already chosen proposal."""
    def __init__(self,repo):
        roster,_ = fit.sources(repo)
        lib = classes(repo)
        self.inputs = [Local(lib,r) for r in inventory(repo,roster)[0]["train"]]
        self.answers = {}
        self.responses = {}

    def ask(self,index):
        if index not in self.answers:
            self.answers[index] = self.inputs[index].copy().read()
        return self.answers[index]

    def execute(self,index,chosen):
        key = (index,chosen)
        if key not in self.responses:
            user = self.inputs[index].copy()
            frozen = protected(user)
            account = user.world.tools.db.model_dump()
            for a in fit.SUBSETS[chosen]:
                user.request(a)
                require(protected(user)==frozen and user.world.tools.db.model_dump()==account,
                        "unexpected state change")
            reported = user.available()
            ok = user.terminal()
            require(reported==ok and not user.world.user_tools.device.active_apn_settings.reset_at_reboot,
                    "complete service")
            self.responses[key] = Result(reported,ok,user.world.user_tools.db)
        return self.responses[key]

    def routine(self,index):
        bits = self.ask(index)
        action = fit.hand(bits)
        observed = self.execute(index,action)
        require(observed.success,"strict routine")
        return bits,action,observed

    def cache(self):
        return len(self.answers),len(self.responses),sum(m.bit_count() for _,m in self.responses)


KEYS = ("teacher","teacher_writes","student","student_writes","independent",
        "drift","passed","before","first_cost","after","at5","at10","at20","at41")


def sequence(service,order,period=0,sync=None):
    live = initial()
    stats = dict.fromkeys(KEYS,0)
    stats["before"] = coverage(live)
    for t,index in enumerate(order,1):
        # The decision is based on a single contemporaneous answer and past successes.
        bits = service.ask(index)
        predicted = decision(live,bits)
        consulted = predicted<0
        action = fit.hand(bits) if consulted else predicted
        result = service.execute(index,action)
        role = "teacher" if consulted else "student"
        stats[role] += 1
        stats[role+"_writes"] += action.bit_count()
        if consulted:
            # Only successful ordinary teacher operations can supply a new label.
            live = learn(live,bits,action,result.reported)
        if t==1:
            stats["first_cost"] = 6+action.bit_count()
            stats["after"] = coverage(live)
        if t in (5,10,20,41):
            stats["at"+str(t)] = stats["teacher"]
        if period and (t%period==0 or t==len(order)):
            live = sync(live)
        # Strict independent audit after committing the next local model.
        _,reference,target = service.routine(index)
        changed = result.final!=target.final or action!=reference
        stats["drift"] += int(changed)
        stats["passed"] += int(result.success and not changed)
        stats["independent"] += int(not consulted and result.success and not changed)
    return live,stats


def replay(service,ids):
    live = initial()
    for index in ids:
        bits,action,observed = service.routine(index)
        live = learn(live,bits,action,observed.reported)
    return live


def order(seed):
    return np.random.default_rng(24123500+seed).permutation(82)

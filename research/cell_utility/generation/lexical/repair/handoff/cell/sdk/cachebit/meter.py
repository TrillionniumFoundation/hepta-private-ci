"""Purpose-limited, in-memory public fixture tariff. No raw return leaves this process."""
from dataclasses import dataclass, replace

from .......data import require
from ..... import simulator
from ..observation.model import BIND, USAGE, DETAILS
from .model import RECOVER, ENCODERS, bit
from .runner import PLAN, MISS

# Restricted to the pinned synthetic fixture with its constant scenario clock.
SCOPE = ("local-offline-action-set", simulator.REV)


@dataclass(frozen=True, repr=False)
class Cache:
    owner: str
    line: str
    plan: str
    scope: tuple
    limit: float

    def valid(self, owner, line, plan, scope):
        return (self.owner, self.line, self.plan, self.scope) == (owner, line, plan, scope)


def projection(line, cap):
    usage = line.data_used_gb >= cap+line.data_refueling_gb
    return int(usage) | (int(line.roaming_enabled) << 1) | (int(line.status.value.lower() == "suspended") << 2)


class Meter:
    def __init__(self, site, arm, selection, cache, codec):
        site.start()
        self.site, self.arm, self.selection = site, arm, selection
        self.codec = codec
        self.cache = cache
        # Simulate failures by changing only a control copy of cache metadata.
        if arm in ("expired", "limited"):
            self.cache = replace(cache, scope=())
        if arm == "mismatch":
            self.cache = replace(cache, plan=None)
        if arm == "no_store":
            self.cache = None
        self.plan = None
        self.observed = 0
        self.missed = False
        self.response = None

    def read(self, step):
        if step == BIND:
            return self.site.observe(step, "U")
        require(self.site.owner is not None, "identified public mock")
        if self.arm in ("R", "C"):
            self.response = self.site.observe(step, "R" if self.arm == "R" else self.selection)
            return self.response
        tools = self.site.site.tools
        number = self.site.binding.line
        if self.arm == "setup":
            if step == DETAILS:
                self.plan = tools.get_details_by_id(number).plan_id
                return 0
            require(self.plan and step == PLAN and self.cache is None, "explicit one-purpose cache grant")
            rate = tools.get_details_by_id(self.plan)
            self.cache = Cache(self.site.owner, number, self.plan, SCOPE, rate.data_limit_gb)
            return 0
        if self.arm == "two":
            if step == USAGE:
                self.observed = self.site.observe(USAGE, "U")
                return 0
            require(step == DETAILS, "fresh reference")
            self.response = self.observed | self.site.observe(DETAILS, "D")
            return self.response
        if step == USAGE:
            require(self.arm in RECOVER and self.missed, "permitted second read only")
            self.response = self.observed | self.site.observe(USAGE, "U")
            return self.response
        require(step == DETAILS, "authorized line projection")
        data = tools.get_details_by_id(number)
        if self.cache is None or not self.cache.valid(self.site.owner, number, data.plan_id, SCOPE):
            self.missed = True
            if self.arm in RECOVER:
                self.observed = (int(data.roaming_enabled) << 1) | (int(data.status.value.lower() == "suspended") << 2)
            return MISS
        x = projection(data, self.cache.limit)
        self.observed = x
        self.response = bit(self.codec, x) if self.arm in ENCODERS else x
        return self.response

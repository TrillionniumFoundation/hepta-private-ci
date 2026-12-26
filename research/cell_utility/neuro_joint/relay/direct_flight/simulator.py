"""Narrow read-only adapter to selected public τ² simulator code and flights."""
import ast
from dataclasses import dataclass
from datetime import date as Date
from hashlib import sha256
from itertools import combinations
import json
import re
import subprocess
from types import SimpleNamespace

REV = "9daa383b5fe51615248e320759c86a9e100ba5fa"
PINS = {
    "data_model.py": "1b65884c10349950a1fc31c8ad96a8d804e093a1",
    "tools.py": "c7726b561aeab186c4c2a5386604230c4a92542f",
    "db.json": "c6a1e817aa9102c5822e83affb3595acbc312701",
}
PROFILES = (("economy", 1), ("economy", 4), ("business", 1))
METHODS = ("search_direct_flight", "search_onestop_flight")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(obj):
    return sha256(encode(obj)).hexdigest()


def blob(repo, name):
    path = ("src/" if name.endswith(".py") else "data/") + "tau2/domains/airline/" + name
    cmd = ["git", "--no-lazy-fetch", "--no-replace-objects", "-C", str(repo)]
    oid = subprocess.check_output(cmd+["rev-parse", REV+":"+path]).decode().strip()
    check(oid == PINS[name], "pin for "+name)
    return subprocess.check_output(cmd+["cat-file", "blob", oid])


def classes(repo):
    names = {"AirportCode", "FlightDateStatusAvailable", "FlightDataStatusOnTime",
             "FlightDataStatusFlying", "FlightDateStatusLanded", "FlightDateStatusCancelled",
             "FlightDateStatusDelayed", "FlightBase", "Flight", "DirectFlight"}
    types = {"CabinClass", "AirportInfo", "SeatPrices", "AvailableSeats", "FlightDateStatus"}
    selected = [n for n in ast.parse(blob(repo, "data_model.py")).body
                if (isinstance(n, ast.ImportFrom) and n.module in {"typing", "pydantic"})
                or (isinstance(n, ast.ClassDef) and n.name in names)
                or (isinstance(n, ast.Assign) and len(n.targets) == 1
                    and isinstance(n.targets[0], ast.Name) and n.targets[0].id in types)]
    env = {"__name__": __name__}
    exec(compile(ast.Module(selected, []), "data_model.py", "exec"), env)
    check(names | types <= set(env), "type inventory")
    [cls] = [n for n in ast.parse(blob(repo, "tools.py")).body
             if isinstance(n, ast.ClassDef) and n.name == "AirlineTools"]
    reads = set(METHODS) | {"_search_direct_flight", "list_all_airports"}
    funcs = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in reads]
    check({f.name for f in funcs} == reads, "read methods")
    for f in funcs:
        f.decorator_list = []
    exec(compile(ast.Module(funcs, []), "tools.py", "exec"), env)
    return env["Flight"], type("ReadOnly", (), {k: env[k] for k in reads})


def extract_flights(data):
    # Only decode the inventory object. Ignore unrelated sections of the blob.
    [match] = list(re.finditer(rb'"flights"\s*:\s*(?=\{)', data))
    records, _ = json.JSONDecoder().raw_decode(data[match.end():].decode())
    check(type(records) is dict and len(records) > 0, "flight object")
    return records


class Counted(dict):
    scans = 0

    def values(self):
        self.scans += 1
        return super().values()


def fingerprint(tool):
    return digest({k: v.model_dump() for k, v in tool.db.flights.items()})


@dataclass(frozen=True)
class Request:
    origin: str
    dest: str
    date: str
    profile: int


def groups(codes):
    check(len(codes) == len(set(codes)) == 20, "airport catalog")
    pairs = sorted(combinations(sorted(codes), 2), key=lambda p: digest(["flight-pair-v1", p]))
    return pairs[:126], pairs[126:]


def requests(pairs, dates):
    for a, b in pairs:
        for u, v in ((a, b), (b, a)):
            for day in dates:
                for profile in range(len(PROFILES)):
                    yield Request(u, v, day, profile)


class World:
    def __init__(self, repo):
        self.flight, self.methods = classes(repo)
        self.records = extract_flights(blob(repo, "db.json"))
        self.original = digest(self.records)
        catalog = self.methods()
        catalog.regional_settings = None
        self.codes = sorted(a.iata for a in catalog.list_all_airports())
        self.train, self.held = groups(self.codes)
        calendar = sorted({d for f in self.records.values() for d, s in f["dates"].items()
                           if d.startswith("2024-05-") and s["status"] == "available"})
        check(len(calendar) >= 3 and all(Date.fromisoformat(d).isoformat() == d for d in calendar),
              "May calendar")
        self.dates = [calendar[0], calendar[len(calendar)//2], calendar[-1]]

    def fresh(self):
        tool = self.methods()
        tool.regional_settings = None
        tool.db = SimpleNamespace(flights=Counted(
            (k, self.flight.model_validate(v)) for k, v in self.records.items()))
        return tool

    def metadata(self):
        return dict(pin=REV, files=PINS, flights=len(self.records), inventory=self.original,
                    dates=self.dates, codes=self.codes, train=digest(self.train), held=digest(self.held))


def seconds(s):
    if "+1" in s:
        return None
    check(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d", s), "EST clock")
    h, m, sec = map(int, s.split(":"))
    return h*3600+m*60+sec


def quote(q, legs):
    cabin, n = PROFILES[q.profile]
    prev, arrival = q.origin, None
    seen = {prev}
    total = 0
    for leg in legs:
        if (leg.status != "available" or (leg.date is not None and leg.date != q.date)
                or leg.origin != prev or leg.destination in seen or leg.available_seats[cabin] < n):
            return None
        depart = seconds(leg.scheduled_departure_time_est)
        end = seconds(leg.scheduled_arrival_time_est)
        if (depart is None or end is None or end <= depart
                or (arrival is not None and depart < arrival+2700)):
            return None
        total += n*leg.prices[cabin]
        prev, arrival = leg.destination, end
        seen.add(prev)
    if prev != q.dest:
        return None
    return total, tuple(leg.flight_number for leg in legs)


def usable(q, arm, found):
    return sorted(fare for row in found if (fare := quote(q, row if arm else [row])) is not None)


def independent(records, q):
    """Separate implementation on raw inventory. Never use a search result here."""
    from datetime import datetime, timedelta
    cabin, party = PROFILES[q.profile]
    first, last = [], []
    for f in records.values():
        u, v = f["origin"], f["destination"]
        if u == v or (u != q.origin and v != q.dest):
            continue
        state = f["dates"].get(q.date)
        if not state or state["status"] != "available" or state["available_seats"][cabin] < party:
            continue
        start, end = (f["scheduled_"+k+"_time_est"] for k in ("departure", "arrival"))
        if "+" in start or "+" in end:
            continue
        t, a = (datetime.fromisoformat(q.date+"T"+s) for s in (start, end))
        if t >= a:
            continue
        num, price = f["flight_number"], state["prices"][cabin]
        if u == q.origin:
            first.append((v, a, num, price))
        if v == q.dest:
            last.append((u, t, num, price))
    direct = sorted((p*party, (n,)) for v, _, n, p in first if v == q.dest)
    transfer = sorted(((p+r)*party, (n, m)) for v, a, n, p in first
                      for u, t, m, r in last if v == u and u not in (q.origin, q.dest)
                      and t-a >= timedelta(minutes=45))
    return [direct, transfer]

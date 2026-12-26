"""The three pinned read-only methods, plus an independent raw table scorer."""
import ast
from collections import defaultdict
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated, Dict, Literal, Optional, Union

from pydantic import BaseModel, Field
import numpy as np

from teachers import require

REVISION = "9daa383b5fe51615248e320759c86a9e100ba5fa"
PINS = {
    "tools.py": "6ec01c8c362ab0242eff658fc79547cf9519b93422ab113b6930cb627d202779",
    "data_model.py": "a8083e2f590e4b9b66a65d7cd50b7a0247e4fa33d6961aaeb02e4d92488b3cff",
    "db.json": "1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b",
}
TOOLS = ("_search_direct_flight", "search_direct_flight", "search_onestop_flight")
CABINS = ("basic_economy", "economy", "business")
PARTIES = (1, 4)
DAYS = ("2024-05-18", "2024-05-24", "2024-05-29")
CUTS = (60, 90, 120, 150, 180, 220, 260, 300, 350, 400, 500, 600, 800, 1000)


def pinned(folder, name):
    raw = (Path(folder)/name).read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], "simulation file identity")
    return raw


def reader(folder):
    # Load only the given, digest-verified flight types and reviewed search code.
    # No task contents, operator input, credentials or trace text are executed.
    models = ast.parse(pinned(folder, "data_model.py"))
    functions = ast.parse(pinned(folder, "tools.py"))
    cls, = [c for c in functions.body if isinstance(c, ast.ClassDef) and c.name == "AirlineTools"]
    defs = [m for m in cls.body if isinstance(m, ast.FunctionDef) and m.name in TOOLS]
    require(tuple(f.name for f in defs) == TOOLS, "search API")
    for f in defs:
        f.decorator_list = []
    selected = [n for n in models.body if n.lineno == 9 or 85 <= n.lineno <= 174]
    ns = dict(Dict=Dict, Literal=Literal, Annotated=Annotated, Field=Field, Union=Union,
              BaseModel=BaseModel, Optional=Optional, __name__="pinned_flight_read")
    source = ast.Module(body=selected+defs, type_ignores=[])
    exec(compile(source, "pinned_airline_read", "exec", dont_inherit=True), ns)
    return ns["Flight"], type("FlightRead", (), {k: ns[k] for k in TOOLS})


def minimum(*prices):
    return min((v for v in prices if v is not None), default=None)


def itinerary_price(itinerary, cabin, party):
    return (sum(leg.prices[cabin] for leg in itinerary)
            if all(leg.available_seats[cabin] >= party for leg in itinerary) else None)


def features(airports, pair, cabin, party, count, prices):
    require(all(k in airports for k in pair) and len(airports) == 20, "airport vocabulary")
    require(cabin in CABINS and party in PARTIES, "request")
    z = [a == k for k in pair for a in airports]
    z += [c == cabin for c in CABINS] + [party >= 2, party >= 4]
    z += [count >= n for n in (1, 2, 4)] + [len(prices) >= n for n in (1, 2)]
    best = minimum(*prices)
    z += [best is not None and best >= p for p in CUTS]
    require(len(z) == 64, "width")
    return np.array([*z, 1], dtype=np.int64)


class Environment:
    """No mutating method or path from the policy to the underlying tables."""
    def __init__(self, folder):
        Flight, Read = reader(folder)
        tables = json.loads(pinned(folder, "db.json"))["flights"]
        self.read = Read()
        self.read.db = SimpleNamespace(flights={k: Flight.model_validate(v) for k, v in tables.items()})
        self.airports = sorted({x[k] for x in tables.values() for k in ("origin", "destination")})
        self.original = self.snapshot()
        self.calls = [0, 0]

    def snapshot(self):
        table = {k: v.model_dump() for k, v in self.read.db.flights.items()}
        return sha256(json.dumps(table, sort_keys=True).encode()).digest()

    def unchanged(self):
        require(self.snapshot() == self.original, "mutation")

    def direct(self, query):
        src, dst, day, cabin, party = query
        offers = self.read.search_direct_flight(src, dst, day)
        prices = [p for f in offers if (p := itinerary_price([f], cabin, party)) is not None]
        self.calls[0] += 1
        return features(self.airports, (src, dst), cabin, party, len(offers), prices), minimum(*prices)

    def connection(self, query):
        src, dst, day, cabin, party = query
        choices = self.read.search_onestop_flight(src, dst, day)
        self.calls[1] += 1
        return minimum(*(itinerary_price(it, cabin, party) for it in choices))


class Judge:
    """Build a separate origin/day table. No access to policy or simulation methods."""
    def __init__(self, folder):
        self.by_origin = defaultdict(list)
        for f in json.loads(pinned(folder, "db.json"))["flights"].values():
            for date, item in f["dates"].items():
                if item["status"] == "available":
                    self.by_origin[f["origin"], date].append(
                        (f["destination"], f["scheduled_departure_time_est"],
                         f["scheduled_arrival_time_est"], item["available_seats"], item["prices"]))

    def solve(self, request):
        start, goal, date, cabin, n = request
        direct = []
        transfers = []
        for middle, _, arrive, seats, price in self.by_origin.get((start, date), ()):
            if seats[cabin] < n:
                continue
            if middle == goal:
                direct.append(price[cabin])
            # Mirror the fixed simulator's string comparison, including +1.
            next_day = ("2024-05-" + str(int(date[-2:])+1)) if "+1" in arrive else date
            for end, leave, _, seats2, price2 in self.by_origin.get((middle, next_day), ()):
                if end == goal and leave >= arrive and seats2[cabin] >= n:
                    transfers.append(price[cabin] + price2[cabin])
        return min(direct, default=None), min(transfers, default=None)


def needs_more(direct, connecting):
    return direct is None or (connecting is not None and connecting < direct)


def correct(direct, used_transfer, observed_transfer, truth):
    if not used_transfer:
        require(observed_transfer is None, "unobserved result")
    answer = minimum(direct, observed_transfer)
    return bool((answer is not None or used_transfer) and answer == truth)


def split(airports, exposed):
    all_pairs = set(combinations(airports, 2))
    available = sorted(all_pairs-exposed, key=lambda x: sha256(
        ("hepta-flight-v1/"+"/".join(x)).encode()).digest())
    cut = len(available)//3
    return available[:cut], available[cut:]


def tasks(pair):
    for direction, day, cabin, n in product((pair, pair[::-1]), DAYS, CABINS, PARTIES):
        yield (*direction, day, cabin, n)

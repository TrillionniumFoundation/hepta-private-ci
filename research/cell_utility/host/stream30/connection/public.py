"""Pinned, read-only schedule and a separate implementation of the ordered lookup."""
import ast
import hashlib
import json
from pathlib import Path
import re
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field
from stream_owner import require

DIGESTS = {
    "data/tau2/domains/airline/db.json": "1af9fea6e03ca7ca15a22bb3fcaf3e351393e3fc9070b6777947da8996f7531b",
    "data/tau2/domains/airline/policy.md": "10dc0525421521208be39cee235bba84a16e2bcba9899eb93d92cd81d2f62fc4",
    "src/tau2/domains/airline/tools.py": "6ec01c8c362ab0242eff658fc79547cf9519b93422ab113b6930cb627d202779",
    "src/tau2/domains/airline/data_model.py": "a8083e2f590e4b9b66a65d7cd50b7a0247e4fa33d6961aaeb02e4d92488b3cff",
}
DIRECT, CONNECTION = "search_direct_flight", "search_onestop_flight"


def source(root, name):
    path, = (p for p in DIGESTS if p.endswith("/"+name))
    raw = (Path(root)/path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == DIGESTS[path], "wrong flight snapshot")
    return raw.decode()


def schedule(root):
    raw = source(root, "db.json")
    start = re.match(r'\s*\{\s*"flights"\s*:\s*', raw)
    require(start is not None, "public schedule first")
    rows, _ = json.JSONDecoder().raw_decode(raw, start.end())
    require(len(rows) == 300, "fixed schedule")
    return rows


def prepare(root):
    source(root, "policy.md")
    names = {"AirportCode", "CabinClass", "AvailableSeats", "SeatPrices", "FlightBase", "DirectFlight"}
    definitions = ast.parse(source(root, "data_model.py")).body
    selected = [n for n in definitions if
                (isinstance(n, ast.ClassDef) and n.name in names)
                or (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                    and n.targets[0].id in names)]
    methods = (DIRECT, CONNECTION, "_search_direct_flight")
    for node in ast.walk(ast.parse(source(root, "tools.py"))):
        if isinstance(node, ast.FunctionDef) and node.name in methods:
            node.decorator_list = []
            selected.append(node)
    require(len(selected) == len(names)+len(methods), "read-only subset")
    env = dict(BaseModel=BaseModel, Field=Field, Annotated=Annotated, Literal=Literal,
               Optional=Optional, __name__=__name__)
    exec(compile(ast.Module(selected, type_ignores=[]), "<pinned-flight-reads>", "exec"), env)
    for name in ("AirportCode", "FlightBase", "DirectFlight"):
        env[name].model_rebuild(_types_namespace=env)
    raw = schedule(root)
    flights = {k: SimpleNamespace(**{**r, "dates": {d: SimpleNamespace(**v)
               for d, v in r["dates"].items()}}) for k, r in raw.items()}
    proxy = type("Schedule", (), {name: env[name] for name in methods})()
    proxy.db = SimpleNamespace(flights=flights)
    return proxy, raw


def classify(options):
    return min(len(options), 2), int(any(v.available_seats.get("economy", 0) > 0 for v in options))


def answer(raw, key, *, connect):
    """Reference in archive order, including the pinned function's clock-string comparison."""
    origin, destination, day = key

    def find(start, end, date, after=None):
        for row in raw.values():
            if row["origin"] != start or end is not None and row["destination"] != end:
                continue
            if after is not None and row["scheduled_departure_time_est"] < after:
                continue
            instance = row["dates"].get(date)
            if not instance or instance["status"] != "available":
                continue
            out = {k: row[k] for k in ("flight_number", "origin", "destination",
                   "scheduled_departure_time_est", "scheduled_arrival_time_est")}
            out.update({k: instance[k] for k in ("available_seats", "prices", "status")})
            out["date"] = date if connect else None
            yield out

    if not connect:
        return list(find(origin, destination, day))
    result = []
    for leg in find(origin, None, day):
        arrival = leg["scheduled_arrival_time_est"]
        following = "2024-05-"+str(int(day[-2:])+1) if "+1" in arrival else day
        for tail in find(leg["destination"], destination, following, arrival):
            result.append([leg, tail])
    return result

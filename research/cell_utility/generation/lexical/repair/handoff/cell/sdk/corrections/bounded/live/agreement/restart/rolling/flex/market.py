"""Read-only public flight schedule. One canonical query and a three-outcome answer."""
from __future__ import annotations

import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter_ns as wall, process_time_ns as cpu
from types import SimpleNamespace
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field
from prefix import encoded
from stream_owner import require

PINS = {
    "data/tau2/domains/airline/db.json":"c6a1e817aa9102c5822e83affb3595acbc312701",
    "data/tau2/domains/airline/policy.md":"8098be7db3f47de943fad39d1e057ede6cc6cd04",
    "src/tau2/domains/airline/tools.py":"c7726b561aeab186c4c2a5386604230c4a92542f",
    "src/tau2/domains/airline/data_model.py":"1b65884c10349950a1fc31c8ad96a8d804e093a1",
}
PORTS = "ATL BOS CLT DEN DFW DTW EWR IAH JFK LAS LAX LGA MCO MIA MSP ORD PHL PHX SEA SFO".split()
METHOD = "search_direct_flight"
PURPOSE = "public-direct-options-economy-250-one-seat-v1"


def source(root, path):
    data = (Path(root)/path).read_bytes()
    header = b"blob "+str(len(data)).encode()+b"\0"
    require(hashlib.sha1(header+data).hexdigest() == PINS[path],"unrecognized public file")
    return data.decode()


def inventory(root):
    raw = source(root,next(iter(PINS)))
    start = re.match(r'\s*\{\s*"flights"\s*:\s*',raw)
    require(start is not None, "flights must be the first section")
    rows, _ = json.JSONDecoder().raw_decode(raw,start.end())
    require(len(rows) == 300, "flight inventory")
    return rows


def service(root):
    """Extract pinned read methods and direct-flight types, never the account or write methods."""
    source(root,"data/tau2/domains/airline/policy.md")
    definitions = ast.parse(source(root,"src/tau2/domains/airline/data_model.py"))
    names = {"AirportCode","CabinClass","AvailableSeats","SeatPrices","FlightBase","DirectFlight"}
    selected = [node for node in definitions.body if
                isinstance(node,ast.ClassDef) and node.name in names or
                isinstance(node,ast.Assign) and isinstance(node.targets[0],ast.Name) and node.targets[0].id in names]
    methods = ast.parse(source(root,"src/tau2/domains/airline/tools.py"))
    for node in ast.walk(methods):
        if isinstance(node,ast.FunctionDef) and node.name in (METHOD,"_search_direct_flight","list_all_airports"):
            node.decorator_list = []
            selected.append(node)
    require(len(selected) == len(names)+3, "pinned read-only subset")
    scope = dict(BaseModel=BaseModel, Field=Field, Annotated=Annotated, Literal=Literal,
                 Optional=Optional, __name__=__name__)
    exec(compile(ast.Module(selected,type_ignores=[]),"<local-public-flight-reads>","exec"),scope)
    for name in ("AirportCode","FlightBase","DirectFlight"):
        scope[name].model_rebuild(_types_namespace=scope)
    options = {}
    for key, row in inventory(root).items():
        options[key] = SimpleNamespace(**{**row,"dates":{day:SimpleNamespace(**item)
                                      for day,item in row["dates"].items()}})
    proxy = type("Lookup",(),{k:scope[k] for k in (METHOD,"_search_direct_flight","list_all_airports")})()
    proxy.db, proxy.regional_settings = SimpleNamespace(flights=options),None
    require(sorted(x.iata for x in proxy.list_all_airports()) == PORTS,"public menu")
    return proxy


def cases(side, mini=False):
    airports = PORTS[side::2]
    choices = []
    for i,origin in enumerate(airports):
        others = [a for a in airports if a != origin]
        for j in range(7):
            offset = (i+j)%9
            rotated = others[offset:]+others[:offset]
            for a,b in zip(rotated[0:8:2],rotated[1:8:2],strict=True):
                date = f"2024-05-{16+2*j:02}"
                later = f"2024-05-{17+2*j:02}"
                choices.append(((origin,a,date),(origin,a,later),(origin,b,date)))
    require(len(choices)==280 and len({q for c in choices for q in c})==840,"disjoint queries")
    return choices[:16] if mini else choices


def arguments(q):
    return dict(origin=q[0],destination=q[1],date=q[2])


def line(data):
    return encoded(data)+b"\n"


def synthetic(q):
    return "EPY"[(PORTS.index(q[0])+PORTS.index(q[1])+int(q[2][-2:]))%3]


def lookup(api, q):
    if api is None:
        return synthetic(q)
    rows = api.search_direct_flight(**arguments(q))
    if not rows:
        return "E"
    yes = any(x.available_seats["economy"] >= 1 and x.prices["economy"] <= 250 for x in rows)
    return "Y" if yes else "P"


def respond(root):
    inp,out = sys.stdin.buffer,sys.stdout.buffer
    opener = inp.readline(4096)
    config = json.loads(opener)
    require(config["approved"] is True and config["purpose"] == PURPOSE,"synthetic approval")
    start,c0 = wall(),cpu()
    mini = root == "--synthetic"
    menu = {q for c in cases(config["side"],mini) for q in c}
    api = None if mini else service(root)
    ready = b"K\n"
    out.write(ready)
    out.flush()
    stats = Counter(load_ns=wall()-start,cpu_load_ns=cpu()-c0,received=len(opener),sent=len(ready))
    while True:
        msg = inp.readline(4096)
        require(msg.endswith(b"\n"),"complete read request")
        stats.update(received=len(msg))
        if msg == b"Z\n":
            out.write(line(stats))
            out.flush()
            break
        t,c = wall(),cpu()
        data = json.loads(msg)
        args = data["arguments"]
        q = args["origin"],args["destination"],args["date"]
        require(q in menu and data == dict(method=METHOD,arguments=arguments(q)),"approved query")
        result = lookup(api,q).encode()+b"\n"
        menu.remove(q)
        out.write(result)
        out.flush()
        stats.update(sent=len(result),requests=1,ns=wall()-t,cpu_ns=cpu()-c)


class Market:
    def __init__(self, root, side, *, approved=False):
        require(approved is True, "no schedule permission")
        self.costs = Counter()
        self.proc = subprocess.Popen([sys.executable,"-B","-m",__package__+".market",str(root)],
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        config = line(dict(approved=True,side=side,purpose=PURPOSE))
        require(self.rpc(config,"activate")==b"K\n","service opening")

    def rpc(self, msg, key):
        t,c = wall(),cpu()
        self.proc.stdin.write(msg)
        self.proc.stdin.flush()
        response = self.proc.stdout.readline(4096)
        require(response.endswith(b"\n"),"missing response")
        self.costs.update({key+"_sent":len(msg),key+"_received":len(response),
                           key+"_ns":wall()-t,key+"_cpu_ns":cpu()-c})
        return response

    def probe(self, q):
        wire = line(dict(method=METHOD,arguments=arguments(q)))
        value = self.rpc(wire,"search").decode().strip()
        require(value in ("Y","E","P"),"unrecognized outcome")
        self.costs.update(requests=1)
        return value

    def close(self):
        result = json.loads(self.rpc(b"Z\n","close"))
        self.proc.stdin.close()
        self.proc.stdout.close()
        require(self.proc.wait(timeout=30)==0, "market status")
        require(result["received"] == sum(self.costs[key+"_sent"] for key in ("activate","search","close"))
                and result["sent"] == self.costs["activate_received"]+self.costs["search_received"]
                and result["requests"] == self.costs["requests"], "independent business counters")
        return dict(host=self.costs,service=result)


if __name__ == "__main__":
    respond(sys.argv[1])

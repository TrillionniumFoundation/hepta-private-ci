"""Disjoint airport pairs. Only synthetic or pinned public schedule options."""
from contextlib import contextmanager, ExitStack
import asyncio
from collections import Counter
from importlib.metadata import version
import json
from struct import Struct
import subprocess
import sys
from tempfile import gettempdir
from time import perf_counter_ns as wall
from unittest.mock import patch

from host.native_cell.exercise import offline
from prefix import encoded
from stream_owner import require
from . import agent, audit, market, policy, study
from .market import PORTS, arguments, synthetic
from .summary import summary
from .randomization import review

LIMIT = 120
PURPOSE = "public-direct-options-economy-120-one-seat-v1"
PAIR = Struct(">HH")


def menus(side,mini=False,teaching=False):
    result = []
    for parity in (0,1):
        destinations = PORTS[1-parity::2]
        for i,origin in enumerate(PORTS[parity::2]):
            pool = [p for n,p in enumerate(destinations) if (i+n)%2==side]
            for j in range(7):
                shift = (i+j)%5
                a,b,c,d,e = pool[shift:]+pool[:shift]
                day,next_day = (f"2024-05-{16+2*j+s:02}" for s in (0,1))
                for k,(x,y,u,v) in enumerate(((a,d,day,next_day),(b,e,day,next_day),(c,d,next_day,day))):
                    if teaching and k == (i+j)%3:
                        continue
                    result.append(((origin,x,u),(origin,x,v),(origin,y,u)))
    n = 280 if teaching else 420
    require(len(result)==n and len({q for case in result for q in case})==3*n, "disjoint alternatives")
    return result[:16] if mini else result


def lookup(api,q):
    if api is None:
        return synthetic(q)
    rows = api.search_direct_flight(**arguments(q))
    if not rows:
        return "E"
    return "Y" if any(row.available_seats["economy"]>0 and row.prices["economy"]<=LIMIT
                      for row in rows) else "P"


def reference(root):
    if root=="--synthetic":
        return synthetic
    all_services,eligible = set(), set()
    for flight in market.inventory(root).values():
        for date, leg in flight["dates"].items():
            if leg["status"]=="available":
                key = flight["origin"],flight["destination"],date
                all_services.add(key)
                if leg["prices"]["economy"] <= LIMIT and leg["available_seats"]["economy"] >= 1:
                    eligible.add(key)
    return lambda q: "Y" if q in eligible else ("P" if q in all_services else "E")


def command(operation,*args):
    return [sys.executable,"-B","-m",__package__+".cross",operation,*map(str,args)]


class CrossMarket(market.Market):
    def __init__(self,root,side,*,approved=False):
        require(approved is True,"no permission")
        self.costs = Counter()
        self.proc = subprocess.Popen(command("market",root),stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)
        config = market.line(dict(approved=True,side=side,purpose=PURPOSE))
        require(self.rpc(config,"activate")==b"K\n","schedule opening")


def ticket(config):
    require(config["approved"] is True and config["purpose"]==PURPOSE,"explicit priority")
    require(set(config["shadows"]) == set(policy.PARTS),"four readers")
    first,second = (config[x].encode() for x in ("folder","worker"))
    owners = b"".join(bytes.fromhex(key) for tag in policy.PARTS for key in config["shadows"][tag])
    require(len(owners)==4*3*32,"complete leases")
    return b"\x01"+PURPOSE.encode()+PAIR.pack(len(first),len(second))+first+second+owners


def unpack(data):
    start = b"\x01"+PURPOSE.encode()
    require(data.startswith(start),"purpose")
    body = data[len(start):]
    u,v = PAIR.unpack(body[:4])
    body = body[4:]
    require(len(body)==u+v+384,"length")
    path = body[:u].decode()
    worker = body[u:u+v].decode()
    grants = body[u+v:]
    rows = {}
    for i,key in enumerate(policy.PARTS):
        rows[key] = [grants[96*i+32*j:96*i+32*j+32].hex() for j in range(3)]
    result = dict(approved=True,purpose=PURPOSE,folder=path,worker=worker,shadows=rows)
    require(ticket(result)==data,"canonical ticket")
    return result


def child(module,args,data):
    t = wall()
    if module == ".study":
        packet = ticket(data)
        require(encoded(unpack(packet)) == encoded(data),"credential fidelity")
        argv = command(*args)
    else:
        require(module==".audit","audit only")
        packet = encoded(data)
        argv = command("audit",*args)
    proc = subprocess.run(argv,input=packet,stdout=subprocess.PIPE,check=True,timeout=480)
    return json.loads(proc.stdout),dict(sent=len(packet),received=len(proc.stdout),
                                       json_bytes=len(encoded(data)),ns=wall()-t)


@contextmanager
def using(teaching):
    selected = lambda side,mini=False: menus(side,mini,teaching)
    with ExitStack() as stack:
        for module,key,fn in ((market,"cases",lambda side,mini=False: menus(side)),(market,"PURPOSE",PURPOSE),
                              (market,"lookup",lookup),(agent,"cases",selected),
                              (agent,"Market",CrossMarket),(audit,"cases",selected),
                              (audit,"reference",reference),(policy,"PURPOSE",PURPOSE),
                              (study,"child",child)):
            stack.enter_context(patch.object(module,key,fn))
        yield


if __name__ == "__main__":
    op = sys.argv[1]
    if op=="market":
        with using(False):
            market.respond(sys.argv[2])
    elif op=="audit":
        rows = json.load(sys.stdin)
        with using("training" in rows):
            result = audit.inspect(sys.argv[2],int(sys.argv[3]),rows)
        sys.stdout.buffer.write(encoded(result))
    elif op=="summary":
        with open(sys.argv[2]) as file:
            results = json.load(file)
        print(json.dumps(dict(study=summary(results),distribution=review(results)),sort_keys=True,indent=2))
    else:
        require(version("openai-agents")=="0.28.0" and op in ("fit","client"),"pinned SDK")
        if op=="fit":
            gettempdir()
        with offline(), using(op=="fit"):
            if op=="fit":
                result = asyncio.run(study.study(*sys.argv[2:]))
            else:
                config = unpack(sys.stdin.buffer.read())
                result = asyncio.run(study.client(sys.argv[2],int(sys.argv[3]),config))
        sys.stdout.buffer.write(encoded(result))

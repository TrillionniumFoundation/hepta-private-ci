"""Full replay timing on the noisy ring, including all graph updates and message handling."""
import json
from itertools import permutations
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns
from .desk_forced import Forced,Incomplete,wire,parse,ORDERS,build,play,need


def clock(args):
    models,groups,stream = build(args)
    def read(tag):
        return json.loads(Path(__file__).with_name("desk_"+tag+".json").read_bytes())
    certified = read("forced")
    heuristic = read("complement")
    orders = list(permutations(("joint","unique","all")))
    for k,o in enumerate(ORDERS):
        for r,triplet in enumerate(orders):
            for i,m in enumerate(triplet):
                key = f"7.distinct.{o}.2.ring.{m}"
                expected = (heuristic if m=="joint" else certified)[key]
                cls = Incomplete if m=="joint" else Forced
                cpu = process_time_ns()
                start = perf_counter_ns()
                out = play(models["7.distinct"],groups,stream,o,m,"ring",2,cls,None,wire,parse)
                elapsed = perf_counter_ns()-start
                used = process_time_ns()-cpu
                need(all(out[v]==expected[v] for v in
                         ("trace","wins","calls","net","resolved","invalid","bytes")),"replay")
                yield [key,r,i,elapsed,used]


if __name__=="__main__":
    print(json.dumps(list(clock(sys.argv[1:])),separators=(",",":")))

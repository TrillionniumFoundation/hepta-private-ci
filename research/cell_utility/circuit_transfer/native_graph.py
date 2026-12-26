"""Compile the locked conditional graph to one HIA v8 transition operator."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import json
import sys

import numpy as np

from flex_data import INF, STOP, Environment, Judge, observe, query
from native_head import compile_head
from table_dp import execute, fold
from table_trial import panel_cases, prepare
from teachers import HERE, require


def generate(nodes):
    require(1 < len(nodes) < 128 and nodes[0] == (STOP,), "nodes")
    require(all(len(v) == 4 and 0 <= v[0] < 6 and all(0 <= k < i for k in v[1:])
                for i, v in enumerate(nodes[1:], start=1)), "topological order")
    lines = ["""hia-asm.v1 hepta.hia.program.v8 flight_stopping_graph_v1
fn f0(input:readbuf,output:mutbuf,scratch:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,scratch:mutbuf)
  length:usize = buffer.len(input)
  size:usize = buffer.len(output)
  two:usize = const() {"value":2}
  one:usize = const() {"value":1}
  in_ok:bool = compare.eq(length,two)
  out_ok:bool = compare.eq(size,one)
  shape:bool = bool.and(in_ok,out_ok)
  branch shape parse(input,output) bad_length()
block parse(src:readbuf,dst:mutbuf)
  first:usize = const() {"value":0}
  second:usize = const() {"value":1}
  raw_node:u8 = buffer.load(src,first)
  slot8:u8 = buffer.load(src,second)
  id:u64 = int.cast(raw_node) {"mode":"wrap"}
  slot:u64 = int.cast(slot8) {"mode":"wrap"}
  zero:u64 = const() {"value":0}
  three:u64 = const() {"value":3}
  stride:u64 = const() {"value":8}
  shift:u64 = int.mul.wrap(slot,stride)
  is_action:bool = compare.eq(slot,zero)
  in_range:bool = compare.le(slot,three)
  next_ok:bool = compare.gt(id,zero)
  valid:bool = bool.or(is_action,next_ok)
  accepted:bool = bool.and(in_range,valid)
  branch accepted n0(id,shift,dst) bad_id()"""]
    for i, row in enumerate(nodes):
        word = int.from_bytes(bytes(row), "little")
        next_block = f"n{i+1}(id{i},s{i},out{i})" if i+1 < len(nodes) else "bad_id()"
        lines.extend([
            f"block n{i}(id{i}:u64,s{i}:u64,out{i}:mutbuf)",
            f'  test{i}:u64 = const() {{"value":{i}}}',
            f'  word{i}:u64 = const() {{"value":{word}}}',
            f"  hit{i}:bool = compare.eq(id{i},test{i})",
            f"  branch hit{i} emit(word{i},s{i},out{i}) {next_block}"])
    lines.append("""block emit(code:u64,amount:u64,buf:mutbuf)
  offset:usize = const() {"value":0}
  selected:u64 = int.shr.checked(code,amount)
  byte:u8 = int.cast(selected) {"mode":"wrap"}
  _ = buffer.store(buf,offset,byte)
  success:u32 = const() {"value":0}
  ret(success)
block bad_length()
  invalid:u32 = const() {"value":100}
  ret(invalid)
block bad_id()
  invalid_id:u32 = const() {"value":101}
  ret(invalid_id)
end
""")
    return "\n".join(lines).encode()


def apply(native, node, symbol):
    status, result = native.call(bytes((node, symbol)), 1)
    require(status == 0, "transition refused")
    return result[0]


def qualify(native, nodes, root):
    accepted = refusals = decisions = 0
    for i in range(256):
        for j in range(256):
            status, value = native.call(bytes((i, j)), 1)
            if i < len(nodes) and j < len(nodes[i]):
                require(status == 0 and value[0] == nodes[i][j], "wrong transition")
                accepted += 1
            else:
                require(status == 101 and value == b"\xa5", "invalid pair")
                refusals += 1
    for data, n in ((b"", 1), (b"x", 1), (b"xyz", 1), (b"xx", 0), (b"xx", 2)):
        status, out = native.call(data, n)
        require(status == 100 and out == b"\xa5"*n, "invalid shape")
    for world in product(range(1, 4), repeat=6):
        current = root
        used = set()
        for _ in range(7):
            k = apply(native, current, 0)
            decisions += 1
            require(k == nodes[current][0], "different choice")
            if k == STOP:
                break
            require(k not in used, "duplicate")
            used.add(k)
            current = apply(native, current, world[k])
        else:
            raise ValueError("exhaustion")
    return dict(accepted=accepted, invalid=refusals, bad_lengths=5,
                worlds=729, decisions=decisions)


def drive(folder, tasks, tree, native, root):
    service, judge = Environment(folder), Judge(folder)
    transitions = []
    count = hits = 0
    masks, real, audit = [], [], []
    for case in tasks:
        at, price, mask = root, INF, 0
        for _ in range(7):
            action = apply(native, at, 0)
            transitions.append((at, 0))
            if action == STOP:
                break
            require(0 <= action < 6 and not (mask & (1 << action)), "invalid query")
            value = observe(service, case, action)
            count += 1
            mask |= 1 << action
            price = min(price, value)
            category = 1 if value == INF else 2+int(value > tree.cut)
            transitions.append((at, category))
            at = apply(native, at, category)
        else:
            raise ValueError("runtime limit")
        require(price < INF or mask == 63, "no answer")
        # The query order and stop have been fixed before reading truth.
        values = [INF if v is None else v for i in (0, 2, 4) for v in judge.solve(query(case, i))]
        hits += int(price == min(values))
        audit.append(values)
        masks.append(mask)
        real.append(price)
    service.unchanged()
    table = np.array(audit)
    net, ok, counts, expected = execute(tree, table)
    require(np.array_equal(masks, expected), "visited states")
    require(np.array_equal(ok, np.array(real) == table.min(axis=1)), "terminal match")
    require(int(counts.sum()) == count == sum(service.calls), "calls")
    require(len(transitions) == 2*count+len(tasks), "native trace")
    return (dict(cases=len(tasks), calls=count, correct=hits, net=int(net.sum()),
                 native_invocations=len(transitions), observed_calls=service.calls), transitions)


def latency(native, nodes, trace):
    def py():
        return bytes(nodes[i][j] for i, j in trace)
    def compiled():
        return bytes(apply(native, i, j) for i, j in trace)
    ref = py()
    require(compiled() == ref, "initial timing run")
    result = {"tuple_ns": [], "hia_ns": []}
    methods = (("tuple_ns", py), ("hia_ns", compiled))
    for i in range(5):
        for name, fn in methods[::1 if i%2 == 0 else -1]:
            t = perf_counter_ns()
            raw = fn()
            result[name].append(perf_counter_ns()-t)
            require(raw == ref, "different timing sequence")
    return result


def run(folder, checkout, compiler, result, timing):
    bank, held, lock = prepare(folder)
    require(lock == json.loads((HERE/"table_lock.json").read_bytes()), "table lock")
    baseline = json.loads((HERE/"table_score.json").read_bytes())
    tree = bank["dedup"]
    nodes, root, _ = fold(tree)
    require(tree.cut == 200 and len(nodes) == 27, "expected profile")
    out, times = {}, {}
    trace = []
    with TemporaryDirectory() as work:
        t = perf_counter_ns()
        kernel, meta = compile_head(checkout, compiler, Path(work), 1, generator=lambda _: generate(nodes))
        times["compile_ns"] = perf_counter_ns()-t
        out.update(build=meta, qualification=qualify(kernel, nodes, root),
                   lock_sha256=sha256((HERE/"table_lock.json").read_bytes()).hexdigest())
        for panel in ("old", "shifted"):
            tasks = panel_cases(held, panel == "shifted")
            t = perf_counter_ns()
            current, partial = drive(folder, tasks, tree, kernel, root)
            times[panel+"_ns"] = perf_counter_ns()-t
            require(all(current[k] == v for k, v in baseline[panel]["metrics"]["dedup"].items()),
                    "table divergence")
            out[panel] = current
            trace.extend(partial)
        times.update(latency(kernel, nodes, trace))
    for path, values in ((result, out), (timing, times)):
        with path.open("x") as f:
            json.dump(values, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))

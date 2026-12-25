"""Build and independently load one pinned Linux x86-64 research artifact set."""
from collections import Counter
import ctypes
import fcntl
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

import numpy as np

from batch_gate import pack
from bridge import select_orders
from circuit import Circuit, HERE, digest, encode
from evaluate import require
from evaluator import held, qualify as check_deletions
from paid import neighbors, vote, write
from shared import FIELD, evidence, terms
from replay import COMPILER, read, same

COMPILER_TREE = "5ce608adbd4992fe545ec1558fa1842155e6409b"
ARITY = {"control": 4, "perceive": 4, "remember": 4, "predict": 3, "verify": 4, "local_credit": 5,
         "read_gate": 4, "temporal_q24": 4, "eligibility_q24": 3, "shared_credit": 5,
         "read_batch": 4, "online_cdf": 4, "held_out": 3}
MODULES = {"roles": "roles", "credit": "local_credit", "read": "read_gate", "temporal": "temporal_q24",
           "eligibility": "eligibility_q24", "read_batch": "read_special", "shared_credit": "shared_credit",
           "online_cdf": "online_cdf", "held_out": "held_out"}
# Linux UAPI values on the measured x86-64 host. Some Python distributions
# omit the named constants. Require all four irreversible seals.
ADD = getattr(fcntl, "F_ADD_SEALS", 1033)
GET = getattr(fcntl, "F_GET_SEALS", 1034)
SEALS = 1 | 2 | 4 | 8


def pins():
    return {**read("circuit.json")["libraries"], "temporal": read("trace.json")["library"],
            "eligibility": read("rounding.json")["eligibility_sha256"],
            "shared_credit": read("shared_lock.json")["kernel"],
            "read_batch": read("batch_special.json")["batch"],
            "held_out": read("evaluator.json")["library"],
            "online_cdf": "67f094131b16004d945ed7194ec51cc20f86aa658fbc9ff90ac3aa7dc98f6ec9"}


def compiler_tree(root):
    def git(*argv):
        return subprocess.check_output(["git", *argv], cwd=root)
    same(git("rev-parse", "HEAD").decode().strip(), COMPILER, "revision")
    same(git("rev-parse", "HEAD:hepta").decode().strip(), COMPILER_TREE, "package")
    entries = git("ls-tree", "-r", "-z", "HEAD", "hepta").split(b"\0")[:-1]
    members = set()
    for item in entries:
        meta, name = item.split(b"\t", 1)
        path = root/name.decode()
        require(not path.is_symlink() and path.is_file(), "compiler member")
        payload = path.read_bytes()
        value = sha1(b"blob "+str(len(payload)).encode()+b"\0"+payload).hexdigest()
        same(value, meta.split()[-1].decode(), "package blob "+name.decode())
        members.add(path)
    observed = {p for p in (root/"hepta").rglob("*") if p.is_file()}
    same(observed, members, "exact compiler package, use fresh tree and -B")
    return len(entries)


def layout(path, exports):
    # Read layout only after comparing the complete file to the previously
    # built, pinned project libraries.
    table = subprocess.check_output(["readelf", "-WS", path], text=True)
    section = re.search(r"\]\s+\.text\s+PROGBITS\s+(\w+)\s+(\w+)\s+(\w+)\s+\d+\s+AX\s", table)
    require(section is not None, "text layout")
    addr, offset, size = [int(k, 16) for k in section.groups()]
    output = subprocess.check_output(["nm", "-D", "--defined-only", path], text=True)
    symbols = {}
    for line in output.splitlines():
        pos, kind, func = line.split()
        require(kind == "T" and addr <= int(pos, 16) < addr+size, "own text export")
        symbols[func] = int(pos, 16)-addr
    same(sorted(symbols), sorted(exports), "ELF exports")
    data = path.read_bytes()[offset:offset+size]
    require(len(data) == size and size > 0, "text length")
    return dict(symbols=symbols, text_bytes=size, text_sha256=sha256(data).hexdigest())


def build_all(compiler, folder):
    return build_pinned(compiler, folder, MODULES, ARITY, pins())


def build_pinned(compiler, folder, sources, arities, hashes):
    same(sorted(sources), sorted(hashes), "module pins")
    folder.mkdir(mode=0o700)
    count = compiler_tree(compiler)
    def tool(*args):
        result = subprocess.check_output([sys.executable, "-B", "-E", "-s", "-m", "hepta", *args],
                                         cwd=compiler)
        return json.loads(result)
    modules = {}
    for base, stem in sources.items():
        src, obj, lib = HERE/(stem+".hepta"), folder/(base+".o"), folder/(base+".so")
        ast, core = tool("check-assembly", src), tool("verify", src)
        require(ast["accepted"] and core["ok"] and core["status"] == "standalone_core_checked", "core")
        same(ast["source_sha256"], digest(src), "source")
        report = tool("build", "--backend", "native", "--kind", "object", src, "-o", obj)
        same(ast["core_sha256"], core["program_sha256"], "parse")
        same(ast["core_sha256"], report["core_sha256"], "build")
        same(digest(obj), report["object_sha256"], "object")
        claim = report["claims"]
        require(claim["direct_machine_code"] and claim["standalone_core_reverified"]
                and not claim["fallback_used"], "machine code")
        subprocess.run(["ld", "-shared", "-z", "noexecstack", "-o", lib, obj], check=True)
        same(digest(lib), hashes[base], "prior ELF "+base)
        modules[base] = dict(source=stem+".hepta", source_sha256=digest(src), core=ast["core_sha256"],
                             profile=core["profile"], assembly=ast["core_schema"], object=digest(obj),
                             implementation=report["implementation_sha256"],
                             machine_sha256=report["machine_text_sha256"], elf=digest(lib),
                             elf_bytes=lib.stat().st_size, **layout(lib, report["exports"]))
    same(sorted(k for item in modules.values() for k in item["symbols"]), sorted(arities), "interface")
    manifest = dict(compiler=COMPILER, tree=COMPILER_TREE, files=count, artifacts=modules,
                    arguments_u64=arities, return_type="u64", abi="Linux SysV AMD64",
                    production=False, authority=False)
    write(folder/"manifest.json", (json.dumps(manifest, sort_keys=True, indent=2)+"\n").encode())
    return manifest


def sealed_load(path, item, owned, arities=ARITY):
    payload = path.read_bytes()
    same(sha256(payload).hexdigest(), item["elf"], "load identity")
    fd = os.memfd_create("hepta-research", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    owned.append(fd)
    require(os.write(fd, payload) == len(payload), "write")
    fcntl.fcntl(fd, ADD, SEALS)
    require(fcntl.fcntl(fd, GET) == SEALS, "all seals")
    same(os.pread(fd, len(payload), 0), payload, "sealed image")
    # All descriptors remain open in this worker to avoid path reuse by dlopen.
    handle = ctypes.CDLL(f"/proc/self/fd/{fd}", mode=os.RTLD_LOCAL | os.RTLD_NOW)
    funcs, origins = {}, set()
    for name, delta in item["symbols"].items():
        fn = getattr(handle, name)
        fn.argtypes, fn.restype = [ctypes.c_uint64]*arities[name], ctypes.c_uint64
        origins.add(ctypes.cast(fn, ctypes.c_void_p).value-delta)
        funcs[name] = fn
    require(len(origins) == 1, "coherent addresses")
    # Limit this check to our own pinned shared object's text section.
    address = origins.pop()
    text = ctypes.string_at(address, item["text_bytes"])
    same(sha256(text).hexdigest(), item["text_sha256"], "mapped project .text")
    return funcs


class Loaded(Circuit):
    def __init__(self, folder, expected):
        # A fresh worker accepts only the committed manifest, never layout
        # arguments supplied by a candidate.
        self.load_set(folder, expected, "artifact_lock.json", MODULES, ARITY, pins())

    def load_set(self, folder, expected, record, sources, arities, hashes):
        same((folder/"manifest.json").read_bytes(), (HERE/record).read_bytes(), "manifest")
        same(expected, read(record), "fixed input")
        same(expected["arguments_u64"], arities, "ABI")
        same(sorted(expected["artifacts"]), sorted(sources), "module set")
        self.calls, self.ops, self.owned = Counter(), {}, []
        for base in sources:
            item = expected["artifacts"][base]
            same(item["elf"], hashes[base], "prior lock")
            same(item["source"], sources[base]+".hepta", "source path")
            same(digest(HERE/item["source"]), item["source_sha256"], "current source")
            self.ops.update(sealed_load(folder/(base+".so"), item, self.owned, arities))
        same(sorted(self.ops), sorted(arities), "loaded exports")


def check_keys(api, replay, queries):
    # Recompute all C perception from inexpensive inputs only.
    with np.load(replay/"live"/"visible.npz", allow_pickle=False) as visible:
        for key, metric, _, width, prediction, groups in queries:
            bank, y = visible[key], visible[key+"_y"]
            a, c = visible[key+"_a"], visible[key+"_c"]
            light = bank[:, :-width]
            _, radius = neighbors(a, light, metric)
            median = int(np.sort(radius)[(len(radius)-1)//2])
            ids, r = neighbors(c, light, metric)
            pred, count = vote(y, ids)
            same(pred.tolist(), prediction, "cheap query")
            calculated = [api.call("perceive", int(t), int(y[ids[i,0]] == pred[i]),
                                   int(r[i]), median) for i, t in enumerate(count)]
            same(calculated, groups, "visible group")


def reconstruct(api, row):
    # These synthetic records reconstruct only (n,w,l,d), not the old event order.
    n,w,l,_,d = row
    v = 0
    for count, cheap, full in ((w, 1, 0), (l, 0, 1), (d-w-l, 1, 2), (n-d, 0, 0)):
        for _ in range(count):
            v = api.call("remember", v, cheap, full, 0)
    same(v, n+(w<<16)+(l<<32)+(d<<48), "sufficient statistics")
    return v


def exercise(api, replay):
    staged = replay/"native-input"
    result = replay/"population"/"results.json"
    lock = read("bridge_lock.json")
    same(digest(staged/"projection.json"), lock["projection"], "A/B tables")
    same(digest(staged/"queries"), lock["queries"], "queries")
    same(digest(result), read("combined.json")["cli"]["results_sha256"], "Rust reply")
    data = json.loads((staged/"projection.json").read_bytes())
    queries = json.loads((staged/"queries").read_bytes())
    outputs = json.loads(result.read_bytes())
    check_keys(api, replay, queries)
    selection_score, loo = 0, 0
    def deletion(*args):
        return api.call("held_out", *args)
    for a, b, _, parent, proposal, chosen in data:
        ta = [reconstruct(api, row) for row in a]
        for i, (n,w,l,_,d) in enumerate(a):
            args = n,w,l,d,parent>>i & 1
            required = sum(v*FIELD**j for j, v in enumerate(terms(evidence(*args))))
            same(api.call("shared_credit", *args), required, "shadow costs")
        tb = [n+(w<<16)+(l<<32)+((w+l)<<48) for n,w,l in b]
        same(api.select(ta, tb), [parent, proposal, chosen], "A/B selection")
        gap = sum(((proposal>>i & 1)-(parent>>i & 1))*(16*(w-l)-n)
                  for i, (n,w,l) in enumerate(b))
        selection_score += max(0, gap)
        loo += held([row+[0,0] for row in b], parent, proposal, gap, deletion)
    require(selection_score >= loo, "held-out diagnostic")
    orders = select_orders(api, queries, outputs)
    same(sha256(encode(orders)).hexdigest(), read("circuit.json")["matched"]["order"], "orders")
    for q, row, order in zip(queries, outputs, orders, strict=True):
        groups, width, picks = q[-1], q[3], []
        mask = sum(value<<g for g, value in row["groups"])
        left = len(groups)*width
        for k in range(0, len(groups), 12):
            parts = groups[k:k+12]
            value = api.call("read_batch", mask, pack(parts), width, left)
            left -= value.bit_count()*width
            picks.extend(k+j for j in range(len(parts)) if value>>j & 1)
        same(picks, order[-1], "batch selections")
    return [len(data), len(orders), sum(len(o[-1]) for o in orders)], [selection_score, loo]


def probe(folder, replay):
    manifest = read("artifact_lock.json")
    api = Loaded(folder, manifest)
    return check_roles(folder, replay, manifest, api)


def check_roles(folder, replay, manifest, api):
    same(api.call("remember", 0, 0, 1, 1), 1+(1<<16)+(1<<48), "MEM")
    same(api.call("perceive", 5, 1, 82, 81), 23, "PERC")
    same(api.call("shared_credit", 3, 3, 0, 3, 0), 45<<34, "shared")
    h = 8<<24
    same(api.call("temporal_q24", h+8, h-4, 1, 1), h+2, "tempo")
    same(api.call("eligibility_q24", h+10, h+12, 512), h+8, "derivative")
    u = 1<<44
    cases = 0
    for n in (0, 1, 2, 17, 255, 8192):
        for prior in (1, 8, 64, 262144):
            last = -1
            for k in range(n+1):
                old = u*k*k//(n*n) if n else u//3
                den = 8*n+prior
                expected = (8*k*u+prior*old+den//2)//den
                v = api.call("online_cdf", old, k, n, prior)
                require(last <= v <= u and v == expected, "CDF")
                cases += 1
                last = v
    for args in ((u+1, 0, 1, 1), (u, 2, 1, 1), (0, 0, 8193, 1),
                 (0, 0, 1, 0), (0, 0, 1, 262145)):
        same(api.call("online_cdf", *args), u+1, "CDF invalid")
    # A deterministic bounded stream exercises both signs and 961 sensitivities.
    for m in range(32, 993):
        x, e = 0, 0
        for i in range(48):
            y = (i*13249303 + m*983171) % (8<<24) - (4<<24)
            step = m*(1024*e+(1024-m)*(x-y))
            nxt = m*x+(1024-m)*y
            actual = api.call("eligibility_q24", e+h, x-y+h, m)-h
            observed = api.call("temporal_q24", x+h, y+h, m, 1024-m)-h
            e = (1 if step >= 0 else -1)*(abs(step)//(1024**2))
            x = (1 if nxt >= 0 else -1)*(abs(nxt)//1024)
            same((observed, actual), (x, e), "dynamic state")
    test_counts = check_deletions(api.ops["held_out"])
    result, evaluation = exercise(api, replay)
    same(sorted(api.calls), sorted(ARITY), "used")
    return dict(calls=api.calls, cdf_valid=cases, cdf_invalid=5, selections_orders_reads=result,
                separate_deletion_checks=test_counts, same_b_and_delete_one=evaluation,
                text_bytes=sum(v["text_bytes"] for v in manifest["artifacts"].values()),
                elf_bytes=sum(v["elf_bytes"] for v in manifest["artifacts"].values()),
                sealed=len(api.owned), lock=digest(folder/"manifest.json"))


def qualify(compiler, replay, folder):
    manifest = build_all(compiler, folder)
    same(manifest, read("artifact_lock.json"), "rebuild")
    def restart():
        return json.loads(subprocess.check_output([sys.executable, "-B", __file__, "probe", folder, replay]))
    first = restart()
    same(first, restart(), "cold load")
    return dict(workers=2, per_worker=first)


if __name__ == "__main__":
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 only")
    job = {"build": build_all, "probe": probe, "qualify": qualify}[sys.argv[1]]
    print(json.dumps(job(*(Path(p).resolve() for p in sys.argv[2:])), sort_keys=True, indent=2))

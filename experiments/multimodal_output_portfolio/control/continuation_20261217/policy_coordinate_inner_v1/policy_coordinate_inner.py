#!/usr/bin/env python3
"""One frozen train-only coordinate scan of a shared F32 policy.
Saved complete trees are reused. No generator, encoder, decoder or optimizer runs.
"""
import array
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import struct
import sys
import time
import types
from fractions import Fraction as F

SELF = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-policy-coordinate-inner-20261218-v1.py")
TASK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-three-root-hildreth-slot-batch-20261218-v2")
ROOT = TASK / "run_01"
OUT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-policy-coordinate-inner-20261218-v1")
PYTHON = "/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
TRAIN = ("P06_02","P09_01","P14_03","P08_25","P15_11","P16_02","P12_05","P22_105")
EVAL = ("P03_26","P26_30","P28_23","P32_07","P02_13","P11_21","P04_26","P07_18")
MODES = ("text","image","audio","video")
STEPS = (F(1,64), F(1,16), F(1,4), F(1))
UNQUANTIZED_MARGIN = F(1, 1 << 32)
BASE_SHA = "dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e"
POLICY_OFFSET, POLICY_BYTES, FULL_BYTES = 57088, 460, 3308492
T0, C0 = time.monotonic(), time.process_time()
WORK_END, END = T0+150, T0+175
READS, FILES, R = {}, {}, {}
TOTAL = 16 << 20
codec = types.SimpleNamespace()

def need(ok, why):
    if not ok:
        raise ValueError(why)
codec.need = need

def check(final=False):
    if time.monotonic() >= (END if final else WORK_END):
        raise TimeoutError("shared publication deadline" if final else "shared work deadline")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()
codec.digest = digest

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")

def parse(raw):
    def unique(pairs):
        result = {}
        for k,v in pairs:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def invalid(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)

def fingerprint(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink]

def hex_word(value, size):
    need(type(value) is str and len(value) == 2*size
         and all(c in "0123456789abcdef" for c in value), "canonical byte hexadecimal")
    return bytes.fromhex(value)

def read_file(path, pin, cap, final=False):
    check(final)
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts and path != OUT
         and OUT not in path.parents, "absolute original outside output")
    need(type(pin) is dict and set(pin) >= {"bytes","sha256"} and type(pin["bytes"]) is int
         and 0 <= pin["bytes"] <= cap, "complete input identity")
    hex_word(pin["sha256"],32)
    fd = os.open("/",os.O_RDONLY|os.O_DIRECTORY)
    try:
        for part in path.parts[1:-1]:
            nxt = os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd); fd = nxt
        child = os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        try:
            before = os.fstat(child)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                 and before.st_size == pin["bytes"], "regular pinned single-link original")
            with os.fdopen(child,"rb",closefd=False) as stream:
                raw = stream.read(cap+1)
            after = os.fstat(child)
            current = os.stat(path.name,dir_fd=fd,follow_symlinks=False)
            need(fingerprint(before) == fingerprint(after) == fingerprint(current),
                 "stable opened original")
        finally:
            os.close(child)
    finally:
        os.close(fd)
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "complete original SHA")
    if "git_blob" in pin:
        need(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
             == pin["git_blob"], "complete original Git identity")
    key = str(path)
    item = {"bytes":len(raw),"sha256":digest(raw),"before":fingerprint(before),
            "after":fingerprint(after)}
    if key in READS:
        need(READS[key] == item, "original changed across observations")
    READS[key] = item
    return raw

def save(name, raw, cap=4 << 20):
    check(True)
    need(type(name) is str and "/" not in name and name not in (".","..")
         and name not in FILES and type(raw) is bytes and len(raw) <= cap <= 4 << 20,
         "bounded flat create-only artifact")
    need(len(FILES) < 63 and sum(x["bytes"] for x in FILES.values())+len(raw) <= TOTAL-131072,
         "bounded aggregate artifacts with final publication reserve")
    with open(OUT/name,"x+b") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        before = os.fstat(stream.fileno()); stream.seek(0)
        need(stream.read(cap+1) == raw and fingerprint(before) == fingerprint(os.fstat(stream.fileno()))
             == fingerprint(os.lstat(OUT/name)), "complete stable output readback")
    item = {"name":name,"bytes":len(raw),"sha256":digest(raw)}
    FILES[name] = item
    return item

def save_json(name, value, cap=1 << 20):
    return save(name,canonical(value)+b"\n",cap)

def limit(kind, soft, hard):
    old = resource.getrlimit(kind)
    new = tuple(min(want, have) if have != resource.RLIM_INFINITY else want
                for want,have in zip((soft,hard),old))
    resource.setrlimit(kind,new)
    return list(new)

def bounds():
    need(sys.executable == PYTHON and platform.python_version() == "3.12.3"
         and sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,
         "fixed isolated restored CPU runtime")
    groups = [x.split(":",2)[2] for x in Path("/proc/self/cgroup").read_text().splitlines()
              if x.startswith("0::")]
    need(len(groups) == 1 and ".." not in Path(groups[0]).parts, "cgroup v2 identity")
    cg = Path("/sys/fs/cgroup")/groups[0].lstrip("/")
    mem, cpu = (cg/"memory.max").read_text().strip(), (cg/"cpu.max").read_text().split()
    need(mem.isdecimal() and 0 < int(mem) <= 1 << 30, "actual MemoryMax <=1GiB")
    need(len(cpu) == 2 and all(x.isdecimal() for x in cpu)
         and 0 < int(cpu[0]) <= int(cpu[1]), "actual one CPU quota")
    os.nice(max(0,15-os.nice(0)))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    caps = {"cpu":limit(resource.RLIMIT_CPU,165,166),
            "fsize":limit(resource.RLIMIT_FSIZE,4 << 20,4 << 20),
            "core":limit(resource.RLIMIT_CORE,0,0)}
    def alarm(_s,_f):
        raise TimeoutError("175 second publication alarm")
    signal.signal(signal.SIGALRM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,END-time.monotonic()))
    return {"memory_max":int(mem),"cpu_max":cpu,"affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.nice(0),"rlimits":caps}

ONE_BITS, ZERO_BITS = "3ff0000000000000", "0000000000000000"

def pair(q):
    return [str(q.numerator), str(q.denominator)]

def rational(record):
    return F(int(record["numerator"]), int(record["denominator"]))

def legal_actions(requested, complete, remaining):
    codec.need(type(remaining) is int and 0 <= remaining <= 2
               and len(requested) == len(complete) == 4
               and all(type(v) is bool for v in requested + complete)
               and any(requested), "public completion state")
    actions = [m for m in range(4) if requested[m] and remaining > 0]
    if all(not requested[m] or complete[m] for m in range(4)):
        actions.append(4)
    return tuple(actions)

def integer_policy(probabilities, legal):
    values = [F.from_float(float(v)) for v in probabilities.detach().tolist()]
    codec.need(len(values) == 5 and all(v > 0 for v in values), "positive policy words")
    codec.need(legal and tuple(sorted(set(legal))) == legal
               and all(type(j) is int and 0 <= j < 5 for j in legal), "nonempty legal menu")
    total = sum(values[j] for j in legal)
    normalized = [values[j]/total if j in legal else F(0) for j in range(5)]
    quotas = [(16-len(legal)) * v for v in normalized]
    floors = [q.numerator // q.denominator for q in quotas]
    left = 16-len(legal)-sum(floors)
    order = sorted(legal, key=lambda j: (-(quotas[j]-floors[j]), j))
    for j in order[:left]:
        floors[j] += 1
    counts = [floors[j] + int(j in legal) for j in range(5)]
    codec.need(sum(counts) == 16 and all(counts[j] >= 1 for j in legal)
               and all(counts[j] == 0 for j in range(5) if j not in legal), "legal dyadic policy")
    return counts, [pair(p) for p in normalized]


def strict_batch(core, trees):
    codec.need(len(trees) == 8, "fixed eight-context mixture")
    atoms = [{"count": leaf["count"], "reward_q32_raw": leaf["reward_q32_raw"],
              "continuation_f64_bits": ZERO_BITS}
             for tree in trees for leaf in tree["leaves"] if leaf["count"] > 0]
    codec.need(1 <= len(atoms) <= 584 and sum(a["count"] for a in atoms) == 8192,
               "complete positive-mass law, including failure")
    raw = json.dumps({"eta_f64_bits": ONE_BITS, "atoms": atoms},
                     sort_keys=True, separators=(",", ":")).encode("ascii")
    report = core.enclose(raw)
    codec.need(report["input_sha256"] == codec.digest(raw)
               and report["atom_count"] == len(atoms) and report["total_count"] == 8192,
               "exact core result binding")
    return raw, report

def improvement(old, new):
    lower = rational(new["ce_interval"]["lower"]) - rational(old["ce_interval"]["upper"])
    return {"new_minus_old_quantized_ce_lower": pair(lower),
            "required_unquantized_margin": pair(UNQUANTIZED_MARGIN),
            "strictly_accepted": lower > UNQUANTIZED_MARGIN,
            "unquantized_ce_gain_lower": pair(lower - UNQUANTIZED_MARGIN)}

def tensor_words(value):
    codec.need(value.dtype == torch.float32 and value.device.type == "cpu", "F32 CPU words")
    a = array.array("f", value.detach().contiguous().view(-1).tolist())
    codec.need(a.itemsize == 4, "four-byte float")
    if sys.byteorder != "little":
        a.byteswap()
    return a.tobytes()

class Policy:
    def __init__(self, words):
        need(words.dtype == torch.float32 and tuple(words.shape) == (115,), "115 policy words")
        self.weights = {"policy_w":words[:110].reshape(5,22), "policy_b":words[110:]}

    def linear(self, prefix, x):
        return TF.linear(x, self.weights[prefix + "_w"], self.weights[prefix + "_b"])

    def policy(self, h, remaining, mask):
        extra = h.new_tensor([remaining / 2, (2 - remaining) / 2])
        return torch.softmax(1.5 * torch.tanh(
            self.linear("policy", torch.cat((h, extra, mask)))), dim=0)


def f32(raw):
    need(len(raw) % 4 == 0, "whole F32 words")
    values = torch.frombuffer(bytearray(raw),dtype=torch.float32).clone()
    need(bool(torch.isfinite(values).all()), "finite represented words")
    return values

def checkpoint_admission(raw, layout):
    need(len(raw) == FULL_BYTES and digest(raw) == BASE_SHA, "frozen accepted generator")
    shapes = [("adapter_w",[4,4,768]),("adapter_b",[4,4]),
              ("flow1_w",[32,44]),("flow1_b",[32]),("flow2_w",[16,32]),("flow2_b",[16]),
              ("policy_w",[5,22]),("policy_b",[5])]
    shapes += [(f"head{m}_{kind}",[d,16] if kind == "w" else [d])
               for m,d in enumerate((16448,3072,16000,12288)) for kind in ("w","b")]
    expected, offset = [], 0
    for name,shape in shapes:
        size = 4*math.prod(shape)
        expected.append({"name":name,"shape":shape,"offset":offset,"bytes":size})
        offset += size
    need(layout == {"layout":expected,"parameters":827123,
                    "initial_fusion":"typed-text-image-audio-video-4x768-to-4x4-v2",
                    "static_output_feedback":False,"sha256":BASE_SHA}, "complete original layout")
    values = f32(raw)
    need(bool((values.abs() <= 4).all()) and offset == FULL_BYTES, "all original parameter box")
    return values[POLICY_OFFSET//4:(POLICY_OFFSET+POLICY_BYTES)//4].clone()

def ratio_pair(value):
    need(type(value) is list and len(value) == 2 and all(type(x) is str for x in value),
         "two exact rational strings")
    q = F(int(value[0]),int(value[1]))
    need(pair(q) == value, "canonical rational pair")
    return q

def canonical_paths():
    rows = [["STOP"]]
    for a in range(4):
        for s in (-1,1):
            rows.append([a,s,"STOP"])
            rows += [[a,s,b,t] for b in range(4) for t in (-1,1)]
    return rows

def leaf_counts(counts):
    need(len(counts) == 9, "nine node count vectors")
    k, result = counts[0], [64*counts[0][4]]
    for branch in range(8):
        ell, a = counts[branch+1], branch//2
        result.append(2*k[a]*ell[4])
        result.extend(k[a]*ell[b] for b in range(4) for _ in (-1,1))
    need(len(result) == 73 and sum(result) == 1024, "all 73 paths and mass retained")
    return result

def validate_tree(tree, expected_id):
    need(tree["schema"] == "neural-media-actual-tree-completion-v1"
         and tree["video_id"] == expected_id and tree["requested_modalities"] == [True]*4
         and tree["payloads_fully_saved"] is False
         and tree["all_canonical_paths_constructed"] is True
         and tree["integer_total"] == 1024 and tree["failure_net_reward"] == ["-1","1"]
         and (tree["actual_head_outputs"],tree["actual_byte_decodes"],tree["policy_calls"],
              tree["leaf_scores"],tree["rng_calls"]) == (76,76,9,73,0), "original tree profile")
    payloads, nodes, leaves = tree["payloads"], tree["policy_nodes"], tree["leaves"]
    need((len(payloads),len(nodes),len(leaves),len(tree["first_branches"])) == (76,9,73,8),
         "complete original canonical tree")
    need(len(tree["targets_sha256"]) == 4, "four score-source identities")
    for value in tree["targets_sha256"]:
        hex_word(value,32)
    quality, states = [], []
    expected_modes = list(range(4))
    for a in range(4):
        for _ in (-1,1):
            expected_modes += [a]+[b for b in range(4) for _ in (-1,1)]
    for p,mode in zip(payloads,expected_modes):
        need(p["mode"] == MODES[mode] and type(p["bytes"]) is int and 0 <= p["bytes"] <= 65536
             and type(p["structural_complete"]) is bool and type(p["decoded_valid"]) is bool,
             "retained payload metadata")
        hex_word(p["sha256"],32); hex_word(p["head_f32_sha256"],32)
        need(all(math.isfinite(v) for v in struct.unpack("<16d",hex_word(p["feedback_f64_hex"],128))),
             "finite stored feedback observations")
        q = ratio_pair(p["quality"]); need(0 <= q <= 1,"bounded original payload score")
        quality.append(q)
    currents = [list(range(4))]
    expected_ids = [list(range(4))]
    for branch in range(8):
        a,first = branch//2, 4+9*branch
        current = list(range(4)); current[a] = first
        currents.append(current); expected_ids.append(current)
        for b in range(4):
            for sign in range(2):
                final = list(current); final[b] = first+1+2*b+sign
                expected_ids.append(final)
    for i,node in enumerate(nodes):
        raw = hex_word(node["state_f32_hex"],64); h = f32(raw)
        need(bool((h.abs() <= 1).all()), "bounded original public actor state")
        hex_word(node["policy_f32_hex"],20); hex_word(node["public_history_sha256"],32)
        remaining = 2 if i == 0 else 1
        complete = tuple(payloads[j]["structural_complete"] for j in currents[i])
        legal = legal_actions((True,)*4,complete,remaining)
        need(node["remaining_refines"] == remaining and node["completed_modalities"] == list(complete)
             and node["legal_actions"] == list(legal), "menu derived from saved completion")
        states.append((h,remaining,legal))
    need(tree["root_legal_actions"] == nodes[0]["legal_actions"]
         and tree["initial_public_sha256"] == nodes[0]["public_history_sha256"], "root linkage")
    root_digest = hashlib.sha256()
    for raw in (bytes.fromhex(nodes[0]["state_f32_hex"]),struct.pack("<4f",1,1,1,1)):
        root_digest.update(len(raw).to_bytes(8,"big")); root_digest.update(raw)
    need(root_digest.hexdigest() == tree["initial_public_sha256"], "original root state/mask digest")
    for i,branch in enumerate(tree["first_branches"]):
        start = 1+9*i
        need(branch == {"first_action":i//2,"public_key":nodes[i+1]["public_history_sha256"],
                        "legal_actions":nodes[i+1]["legal_actions"],"stop_leaf":start,
                        "refine_leaves":[[start+1+2*b,start+2+2*b] for b in range(4)]},
             "canonical branch/node linkage")
    counts = leaf_counts([n["integer_counts"] for n in nodes])
    for i,(leaf,path,ids,count) in enumerate(zip(leaves,canonical_paths(),expected_ids,counts)):
        depth = 0 if i == 0 else 1 if (i-1)%9 == 0 else 2
        complete = all(payloads[j]["structural_complete"] for j in ids)
        q = sum(quality[j] for j in ids)/8 + min(quality[j] for j in ids)/2
        charge = F(8+5*depth+1+int(depth<2),64)
        reward = q-charge if complete else F(-1)
        need(leaf["path"] == path and leaf["payload_ids"] == ids and leaf["depth"] == depth
             and type(leaf["count"]) is int and leaf["count"] == count
             and leaf["structural_complete"] is complete
             and leaf["terminal_status"] == ("complete" if complete else
                                             "horizon_failure" if depth == 2 else "illegal_stop")
             and (depth == 2 or not count or complete), "all original paths, including failure/zero mass")
        need(ratio_pair(leaf["quality"]) == q and ratio_pair(leaf["fee"]) == charge
             and ratio_pair(leaf["reward"]) == reward
             and type(leaf["reward_q32_raw"]) is int
             and leaf["reward_q32_raw"] == round(reward*(1 << 32)), "exact stored score arithmetic")
    need(tree["failure_probability_count"] == sum(l["count"] for l in leaves
                                                if not l["structural_complete"]), "failure mass")
    return states

def replay(words, trees, states, baseline=False):
    policy, mask, shared = Policy(words), torch.ones(4,dtype=torch.float32), {}
    pbytes, all_counts, all_leaf_counts = [], [], []
    for tree,items in zip(trees,states):
        check()
        counts = []
        for node,(h,remaining,legal) in zip(tree["policy_nodes"],items):
            p = policy.policy(h,remaining,mask)
            R["actor_node_calls"] += 1
            need(p.dtype == torch.float32 and p.device.type == "cpu"
                 and tuple(p.shape) == (5,) and bool(torch.isfinite(p).all()), "actual finite F32 policy")
            actual = tensor_words(p)
            k,normalized = integer_policy(p,legal)
            key = node["public_history_sha256"]
            binding = (node["state_f32_hex"],remaining,tuple(legal),actual,tuple(k))
            need(shared.setdefault(key,binding) == binding, "same observed history has one actor")
            if baseline:
                need(actual.hex() == node["policy_f32_hex"] and k == node["integer_counts"]
                     and normalized == node["normalized_represented_probabilities"],
                     "baseline exact F32 policy and counts replay")
            pbytes.append(actual); counts.append(k)
        all_counts.extend(counts); all_leaf_counts.extend(leaf_counts(counts))
    need(len(all_counts) == 72 and len(all_leaf_counts) == 584 and sum(all_leaf_counts) == 8192,
         "complete cohort replay")
    return b"".join(pbytes).hex(),all_counts,all_leaf_counts

def as_law_trees(trees, counts):
    return [{**t,"leaves":[{**leaf,"count":n} for leaf,n in
                           zip(t["leaves"],counts[73*i:73*(i+1)])]} for i,t in enumerate(trees)]

def quantities(trees, counts):
    denominator, mu_denominator = sum(counts), 73*len(trees)
    need(denominator == 1024*len(trees), "complete equal context mixture")
    q,charge,reward,failed = [F(0)]*4,F(0),F(0),0
    mu = [F(0)]*4
    for i,tree in enumerate(trees):
        for j,leaf in enumerate(tree["leaves"]):
            n = counts[73*i+j]
            for m,p in enumerate(leaf["payload_ids"]):
                value = ratio_pair(tree["payloads"][p]["quality"])
                q[m] += n*value; mu[m] += value
            charge += n*ratio_pair(leaf["fee"]); reward += n*ratio_pair(leaf["reward"])
            if not leaf["structural_complete"]: failed += n
    return {"policy_weighted_quality":[pair(v/denominator) for v in q],
            "policy_weighted_fee":pair(charge/denominator),"policy_weighted_net_reward":pair(reward/denominator),
            "failure_probability":pair(F(failed,denominator)),
            "fixed_mu_quality":[pair(v/mu_denominator) for v in mu],"fixed_mu_denominator":mu_denominator,
            "zero_mass_and_unselected_paths_retained":True}

class CachedIntervals:
    def __init__(self, core, trees, baseline_counts):
        self.core, self.trees = core, trees
        self.q = [l["reward_q32_raw"] for t in trees for l in t["leaves"]]
        self.support = tuple(i for i,n in enumerate(baseline_counts) if n > 0)
        self.center = F(min(self.q[i] for i in self.support),1 << 32)
        self.maximum = F(max(self.q[i] for i in self.support),1 << 32)
        self.work = {"exp_terms":0,"exp_squares":0,"log_terms":0}
        self.exps, self.cache = {}, {}
        for q in sorted({self.q[i] for i in self.support}):
            check()
            self.exps[q] = core.exp_negative(core.bounded(F(q,1 << 32)-self.center),self.work)
        self.log_two = core.log_unit(F(2),self.work)

    def enclose(self, counts):
        check()
        need(len(counts) == 584 and sum(counts) == 8192
             and tuple(i for i,n in enumerate(counts) if n > 0) == self.support,
             "fixed complete positive support")
        key = tuple(counts)
        if key in self.cache:
            return self.cache[key], True
        lo = sum(counts[i]*self.exps[self.q[i]][0] for i in self.support)
        hi = sum(counts[i]*self.exps[self.q[i]][1] for i in self.support)
        core = self.core
        pl,pu = max(F(1,8192),F(lo,8192*core.GRID)), min(F(1),F(hi,8192*core.GRID))
        need(0 < pl <= pu <= 1,"partition endpoint ordering")
        log_lo = F(core.log_positive(pl,self.log_two,self.work)[0],core.GRID)
        log_hi = F(core.log_positive(pu,self.log_two,self.work)[1],core.GRID)
        lower,upper = max(self.center,core.bounded(self.center-log_hi)), min(
            self.maximum,core.bounded(self.center-log_lo))
        need(lower <= upper and upper-lower <= core.MAX_WIDTH,"original CE width gate")
        atoms = [{"count":counts[i],"reward_q32_raw":self.q[i],"continuation_f64_bits":ZERO_BITS}
                 for i in self.support]
        raw = canonical({"eta_f64_bits":ONE_BITS,"atoms":atoms})
        report = {"input_sha256":digest(raw),"atom_count":len(atoms),"total_count":8192,
                  "center":core.rational_record(self.center),"maximum":core.rational_record(self.maximum),
                  "partition_interval":core.pair_record(pl,pu),"ce_interval":core.pair_record(lower,upper)}
        self.cache[key] = report
        return report, False

    def reference(self, counts, report):
        check()
        raw, actual = strict_batch(self.core,as_law_trees(self.trees,counts))
        need(all(actual[k] == v for k,v in report.items()), "cached endpoints equal original enclose")
        R["original_reference_calls"] += 1
        return raw,actual

def runtime(plan):
    global torch, TF
    need(sys.byteorder == "little" and sys.platform == "linux", "fixed Linux F32LE host")
    original = read_file(Path(PYTHON).resolve(strict=True),plan["python"]["resolved_file"],16 << 20)
    lock = parse(read_file(plan["runtime_lock"]["path"],plan["runtime_lock"]["identity"],65536))
    actual = {}
    for dist in importlib.metadata.distributions():
        name = dist.metadata.get("Name")
        if name:
            name = name.lower().replace("_","-").replace(".","-")
            need(name not in actual,"unambiguous installed distributions")
            actual[name] = dist.version
    need(lock["schema"] == "hepta.encoder.environment-lock.v1"
         and lock["python"] == "3.12.3" and lock["python_executable"] == PYTHON
         and actual == lock["packages"]
         and actual["torch"] == "2.14.1+cpu", "original restored complete version map")
    import torch
    from torch.nn import functional as TF
    need(torch.__version__ == "2.14.1+cpu" and torch.get_default_dtype() == torch.float32,
         "fixed CPU Torch implementation")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True); torch.set_grad_enabled(False)
    R["runtime"] = {"python_sha256":digest(original),"packages":actual,"torch":torch.__version__,
                    "torch_threads":torch.get_num_threads(),"package_binary_integrity_proved_here":False}

def retained_candidate(index, coordinate, step, sign, words, phex, nodes, counts, interval):
    return {"index":index,"coordinate":coordinate,"step":pair(step),"sign":sign,
            "words":words.clone(),"policy_f32le_hex":tensor_words(words).hex(),
            "node_policy_f32le_hex":phex,"node_counts":nodes,"counts":counts,"interval":interval}

def count_patterns(nodes, baseline_nodes):
    frequencies = {}
    for row in nodes:
        code = sum(value*17**a for a,value in enumerate(row))
        frequencies[code] = frequencies.get(code,0)+1
    return {"distinct_count_patterns":len(frequencies),
            "count_pattern_frequencies":[[k,frequencies[k]] for k in sorted(frequencies)],
            "changed_node_positions":[i for i,(a,b) in enumerate(zip(nodes,baseline_nodes)) if a != b]}

def summarize(item, trees, baseline_interval, baseline_nodes):
    return {"candidate_index":item["index"],"coordinate":item["coordinate"],
            "step":item["step"],"sign":item["sign"],
            "policy_f32le_sha256":digest(bytes.fromhex(item["policy_f32le_hex"])),
            "node_policy_f32le_hex":item["node_policy_f32le_hex"],
            "node_counts":item["node_counts"],"all_canonical_leaf_counts":item["counts"],
            "interval":item["interval"],"versus_baseline":improvement(baseline_interval,item["interval"]),
            "qualities_and_cost":quantities(trees,item["counts"]),
            **count_patterns(item["node_counts"],baseline_nodes)}

def patch_checkpoint(raw, baseline_words, chosen):
    patch = bytes.fromhex(chosen["policy_f32le_hex"])
    changed = [i for i in range(115) if patch[4*i:4*i+4] != baseline_words[4*i:4*i+4]]
    need(changed == ([] if chosen["coordinate"] is None else [chosen["coordinate"]]),
         "zero or one actual policy word changed")
    final = raw[:POLICY_OFFSET]+patch+raw[POLICY_OFFSET+POLICY_BYTES:]
    need(len(final) == len(raw) and final[:POLICY_OFFSET] == raw[:POLICY_OFFSET]
         and final[POLICY_OFFSET+POLICY_BYTES:] == raw[POLICY_OFFSET+POLICY_BYTES:],
         "all generator and remaining policy bytes preserved")
    return final,changed

PENDING, PART = [], 0

def flush_candidates():
    global PART
    if PENDING:
        save(f"candidates_{PART:02d}.jsonl",b"".join(PENDING),40*8192)
        PENDING.clear(); PART += 1

def run(raw_input, source_sha):
    global CORE
    plan = parse(raw_input)
    need(set(plan) == {"schema","source_root","output_root","python","runtime_lock",
                      "definition_sources","source_manifest","originals","upstream_job"}
         and plan["schema"] == "hepta.policy-coordinate-inner.input.v1"
         and plan["source_root"] == str(ROOT) and plan["output_root"] == str(OUT)
         and plan["python"]["path"] == PYTHON, "fixed reviewed input schema/roots")
    need(ROOT not in OUT.parents and OUT not in ROOT.parents and SELF.parent != OUT,
         "disjoint immutable source and new outputs")
    R.update({"schema":"hepta.policy-coordinate-inner.result.v1","complete":False,
              "candidate_limit":920,"bias_update_candidate_limit":40,"candidates_completed":0,
              "candidates_in_box":0,"bias_update_candidates_completed":0,"actor_node_calls":0,
              "original_reference_calls":0,"selection_frozen":False,"evaluation_read":False,
              "encoder_calls":0,"head_calls":0,"flow_calls":0,"decoder_calls":0,"rng_calls":0,
              "source_job_authenticated_here":False,"actual_payload_scores_recomputed_here":False,
              "full_public_history_oracle_reconstructed":False,"strict_positive_B_passed":False,
              "deployment_accepted":False,"population_improvement_claimed":False,
              "upstream_job":plan["upstream_job"],"resources":bounds()})
    source = read_file(SELF,{"bytes":SELF.stat().st_size,"sha256":source_sha},65536)
    save("source.original.py",source,65536); save("input.original.json",raw_input,262144)
    runtime(plan)
    names = ("empirical_entropic_interval.py","neural_media_codecs.py","neural_media_model.py",
             "neural_media_tree.py","neural_media_worker.py")
    need(set(plan["definition_sources"]) == set(names),"fixed original definition closure")
    originals = {n:read_file(TASK/"sources"/n,plan["definition_sources"][n],65536) for n in names}
    sm = read_file(TASK/"sources"/"SOURCE_MANIFEST.json",plan["source_manifest"],65536)
    declared = parse(sm)["files"]
    need(all(all(declared[n][k] == plan["definition_sources"][n][k]
                 for k in ("bytes","sha256","git_blob")) for n in names),"actual original source closure")
    R["definition_sources"] = plan["definition_sources"]
    CORE = types.ModuleType("pinned_interval_only")
    CORE.__file__ = str(TASK/"sources"/"empirical_entropic_interval.py")
    exec(compile(originals["empirical_entropic_interval.py"],CORE.__file__,"exec"),CORE.__dict__)
    save("interval_core.original.py",originals["empirical_entropic_interval.py"],65536)
    cp = "calculation/checkpoints/joint_gated_proposal_01"
    train_prefix,eval_prefix = "calculation/joint_gated/round_01/actual","calculation/joint_gated/eval_final"
    required = {"ARTIFACT_MANIFEST.json",cp+".f32le",cp+".layout.json","calculation/verification.json",
                "calculation/joint_gated/round_01/decision.json"}
    required |= {prefix+"/"+name for prefix in (train_prefix,eval_prefix)
                 for name in [*(f"tree_{i:02d}.json" for i in range(8)),
                              "interval_input.json","interval.json"]}
    need(set(plan["originals"]) == required,"only the fixed train and post-selection eval originals")
    def take(name, output=None, cap=262144):
        value = read_file(ROOT/name,plan["originals"][name],cap)
        if output: save(output,value,cap)
        return value
    manifest = parse(take("ARTIFACT_MANIFEST.json","upstream_manifest.original.json"))
    need(len(manifest["files"]) == 489 and manifest["manifest_excludes_itself"] is True,
         "upstream successful 489 plus manifest profile")
    for name in required-{"ARTIFACT_MANIFEST.json"}:
        need(manifest["files"][name] == {k:plan["originals"][name][k] for k in ("bytes","sha256")},
             "every requested original pinned by full upstream manifest")
    checkpoint = take(cp+".f32le",cap=4 << 20)
    baseline_words = checkpoint_admission(checkpoint,parse(take(
        cp+".layout.json","baseline_layout.original.json",16384)))
    decision = parse(take("calculation/joint_gated/round_01/decision.json",
                          "training_decision.original.json"))
    need(decision["arm"] == "joint_gated" and decision["round"] == 1
         and decision["committed"] is True and decision["retained_checkpoint_sha256"] == BASE_SHA
         and decision["proposed_checkpoint_sha256"] == BASE_SHA
         and decision["selection_used_evaluation_targets"] is False,"actual accepted training generator")
    trees = [parse(take(f"{train_prefix}/tree_{i:02d}.json",f"train_{i:02d}.original.json"))
             for i in range(8)]
    states = [validate_tree(t,video) for t,video in zip(trees,TRAIN)]
    phex,nodes,counts = replay(baseline_words,trees,states,True)
    intervals = CachedIntervals(CORE,trees,counts)
    base_interval,_ = intervals.enclose(counts)
    law,base_reference = intervals.reference(counts,base_interval)
    need(take(train_prefix+"/interval_input.json","train_interval_input.original.json") == law
         and parse(take(train_prefix+"/interval.json","train_interval.original.json")) == base_reference
         and decision["strict_reference_input_sha256"] == digest(law),"baseline original exact law")
    baseline = retained_candidate(None,None,F(0),0,baseline_words,phex,nodes,counts,base_interval)
    best_all,best_bias = baseline,baseline
    baseline_policy = tensor_words(baseline_words)
    index = 0
    for coordinate in range(115):
        for step in STEPS:
            for sign in (-1,1):
                check()
                candidate_cpu, candidate_wall = time.process_time(), time.monotonic()
                candidate = baseline_words.clone()
                candidate[coordinate].add_(float(sign*step))
                candidate_raw = tensor_words(candidate)
                need(candidate_raw[:4*coordinate] == baseline_policy[:4*coordinate]
                     and candidate_raw[4*coordinate+4:] == baseline_policy[4*coordinate+4:],
                     "every candidate preserves all other policy words")
                old_word = baseline_policy[4*coordinate:4*coordinate+4].hex()
                new_word = candidate_raw[4*coordinate:4*coordinate+4].hex()
                record = {"index":index,"coordinate":coordinate,"parameter":"policy_w" if coordinate <110 else "policy_b",
                          "step":pair(step),"sign":sign,"old_f32le_hex":old_word,"new_f32le_hex":new_word,
                          "bias_update_subset":coordinate >=110,"status":"outside_box"}
                if bool(torch.isfinite(candidate).all()) and bool((candidate.abs() <= 4).all()):
                    need(old_word != new_word,"nonzero coordinate step changes one F32 word")
                    p,ks,ns = replay(candidate,trees,states)
                    interval,cached = intervals.enclose(ns)
                    item = retained_candidate(index,coordinate,step,sign,candidate,p,ks,ns,interval)
                    all_gain = improvement(best_all["interval"],interval)
                    bias_gain = improvement(best_bias["interval"],interval) if coordinate >=110 else None
                    if all_gain["strictly_accepted"]: best_all = item
                    if bias_gain is not None and bias_gain["strictly_accepted"]: best_bias = item
                    record.update({"status":"evaluated","node_policy_f32le_hex":p,
                                   "node_counts_flat":[v for row in ks for v in row],
                                   "all_584_leaf_counts_sha256":digest(canonical(ns)),"interval":interval,
                                   "same_count_law_cache_hit":cached,"all_incumbent_gain":all_gain,
                                   "bias_incumbent_gain":bias_gain,**count_patterns(ks,nodes)})
                    R["candidates_in_box"] += 1
                record["candidate_cpu_f64_bits"] = struct.pack(">d",time.process_time()-candidate_cpu).hex()
                record["candidate_wall_f64_bits"] = struct.pack(">d",time.monotonic()-candidate_wall).hex()
                encoded = canonical(record)+b"\n"
                need(len(encoded) <= 8192,"complete bounded candidate record")
                PENDING.append(encoded)
                R["candidates_completed"] += 1
                R["bias_update_candidates_completed"] += int(coordinate >=110)
                index += 1
                if len(PENDING) == 40: flush_candidates()
    flush_candidates()
    need(index == 920 and R["bias_update_candidates_completed"] == 40,"entire fixed enumeration")
    selected_p,selected_nodes,selected_counts = replay(best_all["words"],trees,states)
    need((selected_p,selected_nodes,selected_counts) == (
        best_all["node_policy_f32le_hex"],best_all["node_counts"],best_all["counts"]),
        "selected all-policy replay equals its original scan observation")
    for item in (best_all,best_bias):
        intervals.reference(item["counts"],item["interval"])
        if item["index"] is not None:
            need(improvement(base_interval,item["interval"])["strictly_accepted"],
                 "final direct strict gain over original baseline")
    selection = {"schema":"hepta.fixed-generator.policy-coordinate-selection.v1",
                 "rule":"strict interval incumbent in predeclared scan order; retain incumbent on overlap",
                 "candidate_order":"115 checkpoint words, 1/64 1/16 1/4 1, minus plus; all relative to baseline",
                 "candidates_complete":920,"bias_update_candidates_complete":40,
                 "global_or_subset_exact_optimality_claimed":False,"evaluation_used":False,
                 "baseline":summarize(baseline,trees,base_interval,nodes),
                 "best_all_policy":summarize(best_all,trees,base_interval,nodes),
                 "best_bias_update":summarize(best_bias,trees,base_interval,nodes),
                 "all_versus_bias":improvement(best_bias["interval"],best_all["interval"]),
                 "bias_update_retains_original_nonzero_input_weights":True,
                 "strict_positive_B_passed":False,"fixed_generator_content_preserved":True,
                 "policy_weighted_quality_and_fees_may_change":True}
    selection_pin = save_json("selection.json",selection,131072)
    R.update({"selection_frozen":True,"selection":selection_pin,
              "best_all_index":best_all["index"],"best_bias_index":best_bias["index"],
              "train_unique_count_laws":len(intervals.cache),"train_interval_work":intervals.work})
    # Evaluation bodies and their summary are first opened after selection.json is durable.
    verification = parse(take("calculation/verification.json","verification.original.json"))
    need(verification["completed"] is True and verification["final_checkpoints"]["joint_gated"]
         == {"bytes":FULL_BYTES,"name":"checkpoints/joint_gated_proposal_01.f32le","sha256":BASE_SHA}
         and verification["source_sha256"] == {n:p["sha256"] for n,p in plan["definition_sources"].items()}
         and verification["source_manifest_sha256"] == digest(sm), "eval trees use this exact final generator")
    eval_trees = [parse(take(f"{eval_prefix}/tree_{i:02d}.json",f"eval_{i:02d}.original.json"))
                  for i in range(8)]
    eval_states = [validate_tree(t,video) for t,video in zip(eval_trees,EVAL)]
    R["evaluation_read"] = True
    ep,en,ec = replay(baseline_words,eval_trees,eval_states,True)
    eval_intervals = CachedIntervals(CORE,eval_trees,ec)
    eval_base,_ = eval_intervals.enclose(ec)
    eval_raw,eval_reference = eval_intervals.reference(ec,eval_base)
    need(take(eval_prefix+"/interval_input.json","eval_interval_input.original.json") == eval_raw
         and parse(take(eval_prefix+"/interval.json","eval_interval.original.json")) == eval_reference,
         "existing evaluation baseline exact replay")
    evaluation = {}
    for label,item in (("baseline",baseline),("best_bias_update",best_bias),("best_all_policy",best_all)):
        if label == "baseline": p,ks,ns,interval = ep,en,ec,eval_base
        else:
            p,ks,ns = replay(item["words"],eval_trees,eval_states)
            interval,_ = eval_intervals.enclose(ns)
            eval_intervals.reference(ns,interval)
        evaluation[label] = {
            "selected_training_candidate_index":item["index"],"node_policy_f32le_hex":p,
            "node_counts":ks,"all_canonical_leaf_counts":ns,"interval":interval,
            "versus_eval_baseline":improvement(eval_base,interval),
            "qualities_and_cost":quantities(eval_trees,ns),**count_patterns(ks,en),
            "per_context":[{"video_id":video,**quantities([t],ns[73*i:73*(i+1)])}
                           for i,(video,t) in enumerate(zip(EVAL,eval_trees))]}
    need(all(evaluation[k]["qualities_and_cost"]["fixed_mu_quality"]
             == evaluation["baseline"]["qualities_and_cost"]["fixed_mu_quality"]
             for k in evaluation),"generator-invariant complete fixed-mu content")
    save_json("evaluation.json",{"schema":"hepta.policy-coordinate.post-selection-eval.v1",
                                "selection_sha256":selection_pin["sha256"],"used_for_selection":False,
                                "population_improvement_claimed":False,"methods":evaluation},262144)
    final,changed = patch_checkpoint(checkpoint,baseline_policy,best_all)
    _bias_full,bias_changed = patch_checkpoint(checkpoint,baseline_policy,best_bias)
    save("selected_checkpoint.f32le",final)
    save("baseline_policy.f32le",baseline_policy,460)
    save("selected_policy.f32le",bytes.fromhex(best_all["policy_f32le_hex"]),460)
    save("bias_update_policy.f32le",bytes.fromhex(best_bias["policy_f32le_hex"]),460)
    rows = [{"coordinate":i,"checkpoint_byte_offset":POLICY_OFFSET+4*i,
             "baseline_word":baseline_policy[4*i:4*i+4].hex(),
             "selected_word":best_all["policy_f32le_hex"][8*i:8*i+8],
             "bias_update_word":best_bias["policy_f32le_hex"][8*i:8*i+8]} for i in range(115)]
    save_json("policy_word_diff.json",{"rows":rows,"selected_changed_coordinates":changed,
                                      "bias_changed_coordinates":bias_changed,
                                      "generator_bytes_unchanged":True,"baseline_checkpoint_sha256":BASE_SHA,
                                      "selected_checkpoint_sha256":digest(final)},65536)
    need(R["actor_node_calls"] <= 66600 and R["original_reference_calls"] == 6,
         "fixed scan plus selected train replay and three evaluation policies")
    R["eval_interval_work"] = eval_intervals.work
    R["generator_bytes_unchanged"] = True
    R["actual_input_unique_bytes"] = sum(x["bytes"] for x in READS.values())
    need(R["actual_input_unique_bytes"] <= 16 << 20,"bounded complete input readset")
    for path,item in list(READS.items()):
        read_file(path,{k:item[k] for k in ("bytes","sha256")},item["bytes"],True)
    save_json("input_observations.json",{"files":READS,"per_file_stable_not_atomic_snapshot":True},65536)
    R["input_postcheck_passed"] = True
    R["complete"] = True

def main():
    created, code = False, 1
    try:
        need(len(sys.argv) == 3 and Path(sys.argv[0]) == SELF,"fixed source and two digest arguments")
        hex_word(sys.argv[1],32); hex_word(sys.argv[2],32)
        raw = sys.stdin.buffer.read(262145)
        need(0 < len(raw) <= 262144 and digest(raw) == sys.argv[2],"exact bounded reviewed stdin")
        OUT.mkdir(mode=0o700,parents=False,exist_ok=False)
        created = True
        run(raw,sys.argv[1])
        code = 0
    except BaseException as exc:
        R.update({"complete":False,"error":{"type":type(exc).__name__,"message":str(exc)[:1024]},
                  "partial_best_is_not_an_admitted_update":True})
    finally:
        if created:
            try:
                flush_candidates()
                usage = resource.getrusage(resource.RUSAGE_SELF)
                R.update({"exit_code":code,"wall_seconds":time.monotonic()-T0,
                          "cpu_seconds":time.process_time()-C0,"peak_rss_bytes":usage.ru_maxrss*1024,
                          "completed_files":list(FILES.values()),
                          "file_count_including_result_and_manifest":len(FILES)+2,
                          "resource_snapshot_before_final_publication":True,
                          "upstream_dataset_or_checkpoint_mutated":False})
                save_json("result.json",R,65536)
                save_json("ARTIFACT_MANIFEST.json",
                          {"schema":"hepta.policy-coordinate.artifacts.v1","files":dict(FILES),
                           "manifest_excludes_itself":True,"complete":R.get("complete") is True},65536)
            except BaseException as publication:
                code = 2
                R["publication_error"] = {"type":type(publication).__name__,"message":str(publication)[:512]}
        print(json.dumps({"schema":"hepta.policy-coordinate.status.v1","output":str(OUT),
                          "complete":code == 0 and R.get("complete") is True,"exit_code":code,
                          "candidates_completed":R.get("candidates_completed",0),
                          "error":R.get("error"),"publication_error":R.get("publication_error")},
                         sort_keys=True,separators=(",",":")),flush=True)
    return code

if __name__ == "__main__":
    raise SystemExit(main())

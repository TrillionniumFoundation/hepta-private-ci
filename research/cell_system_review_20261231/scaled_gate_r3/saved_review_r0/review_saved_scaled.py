#!/usr/bin/env python3
"""Independent integer-only inspection of immutable scaled-gate R3 saved bytes.

This reader never imports the candidate, its reference, compiler, or native image.
It validates the observed arithmetic DAG instead of executing candidate control flow.
"""
import sys
sys.dont_write_bytecode = True
import argparse
from collections import Counter
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import struct
import time
import traceback
import zipfile

D5, Q, BASE, NMAX, BIAS = 7372800, 1 << 24, 1 << 23, 16384, 400000
HALF, ONE, MASK52 = 0x3fe0000000000000, 0x3ff0000000000000, (1 << 52) - 1
IN_MAGIC, OUT_MAGIC = (int.from_bytes(x, "little") for x in (b"HD5EVR00", b"HD5EVOUT"))
SOURCE_N, OUTPUT_N, WORK_N, RED = 832, 128, 46144, bytes([199]) * 32
MIB = 1 << 20
PINS = {
    "scaled": (2608064, "f29ed82df88a343ff6d6bcd08725818f3c1eec4aa1faec8f76944ae7a116280d"),
    "outer": (1976, "404876c798873f27448a34a1c9cbb4830306207d0c9538f47012a985290d4b2a"),
    "primary": (860864, "1d70b9d9776f5ed4f2d25c35cb77b72e436fc954b61e80fa4f2c8ad8226f67f7"),
    "learning": (13845682, "8cacf5468c6c2302e65a4a642ed8c987ae6fb3e6c609381e4cc84e6ffff62c4d"),
    "frozen": (104470, "38444e4c3091987117b7acd183ad3cdda165d92ecbffcc291f2d834d58105a55"),
    "support": (5754, "7bb9ae394d795a41d85b44a138749e1d6fb8bc7e6f1feaec2e376698d8349316"),
    "training": (619381, "d63b404a88aa85c6058cfa86d75545356c755743cbddc83aeedb8703509b1688"),
    "validation": (123660, "ea2f07df22e6b363499ef98273a3dde283ef0d75ad848ed26b02f73c0fb554af"),
    "provider_read": (9144, "12d5c0a72faa9cab72f5f0df50108cdab4391cfbc78f5f70621c91d891d90183"),
    "controller": (731, "5575c8d6ae353de0d72c2a121467f86e9e8e36f0cabfacd2650b02f412957969"),
}
EXPORTS = ["f0", "gp_div_normal", "mish_log32_shrjam_r46_v1", "mul64",
           "multiply_high", "pack64", "sg_exact_u64", "shrjam"]
METHODS = {k + "_" + side: n for k, n in (
    ("assemble_program", 1), ("emit_program_machine", 2),
    ("compile_program_machine", 1), ("verify_program", 5))
    for side in ("entered", "returned")}
SCOPE = {
    "new_samples": 0, "new_fits": 0, "candidate_or_reference_imports": 0,
    "compiler_calls": 0, "native_calls": 0, "owner_adoptions": 0,
    "purpose": "independent saved-byte and integer arithmetic inspection",
}
A = None


def digest(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def pairs(items):
        out = {}
        for key, val in items:
            if key in out:
                raise ValueError("duplicate JSON key")
            out[key] = val
        return out
    def invalid(value):
        raise ValueError("nonfinite JSON constant: " + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)


class Audit:
    def __init__(self):
        self.counts = Counter()
        self.current = "startup"
    def need(self, ok, category, label):
        self.counts[category] += 1
        if not ok:
            raise AssertionError(category + ": " + label)
    def equal(self, actual, expected, category, label):
        self.need(type(actual) is type(expected) and actual == expected, category, label)
    def pin(self, data, identity, label):
        n, h = identity
        self.need(len(data) == n and digest(data) == h, "byte_identity", label)


def stat_identity(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read_pinned(path, identity):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        A.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "input_file", "regular single link")
        A.need(before.st_size == identity[0], "input_file", "exact length")
        blocks = []
        left = identity[0] + 1
        while left:
            b = os.read(fd, min(left, 1 << 20))
            if not b:
                break
            blocks.append(b)
            left -= len(b)
        data = b"".join(blocks)
        A.need(stat_identity(before) == stat_identity(os.fstat(fd)), "input_file", "unchanged read")
        A.pin(data, identity, "pinned original")
        return data, stat_identity(before)
    finally:
        os.close(fd)


def archive(data, manifest, count, limit=128*MIB):
    z = zipfile.ZipFile(io.BytesIO(data))
    infos = z.infolist()
    names = [x.filename for x in infos]
    A.need(len(infos) == count and len(set(names)) == count, "archive", "exact unique member count")
    A.need(sum(x.file_size for x in infos) <= limit, "archive", "expanded capacity")
    for x in infos:
        p = PurePosixPath(x.filename)
        A.need(not x.is_dir() and not p.is_absolute() and ".." not in p.parts
               and "\\" not in x.filename and not x.flag_bits & 1,
               "archive", "plain member " + x.filename)
    A.need(z.testzip() is None, "archive", "complete CRC")
    index = strict_json(z.read(manifest))
    rows = index["files"]
    A.need(len(rows) == count-1 and len({r["path"] for r in rows}) == count-1,
           "archive", "unique closed index")
    A.need({r["path"] for r in rows} == set(names)-{manifest}, "archive", "index closed set")
    for row in rows:
        A.pin(z.read(row["path"]), (row["bytes"], row["sha256"]), row["path"])
    return z, index


def index_rows(rows, key, label):
    values = {key(r): r for r in rows}
    A.need(len(values) == len(rows), "record_identity", label)
    return values


def normalized_rne(numerator, denominator, shift=0):
    """Round the exact ratio directly to a 53-bit normalized significand.

    Unlike the candidate reference, this never first creates a binary64 value
    and then normalizes it; the saved exponent is independent of F64 range.
    """
    A.need(numerator > 0 and denominator > 0, "rne", "positive operands")
    k = numerator.bit_length() - denominator.bit_length()
    if (numerator << max(-k, 0)) >= (denominator << max(k, 0)):
        k += 1
    s = 53-k
    den = denominator << max(-s, 0)
    q, r = divmod(numerator << max(s, 0), den)
    q += int(2*r > den or (2*r == den and (q & 1) != 0))
    if q == 1 << 53:
        q >>= 1
        k += 1
    A.need(1 << 52 <= q < 1 << 53, "rne", "normal significand")
    exponent = BIAS + k + shift
    A.need(0 <= exponent <= 2*BIAS, "rne", "scaled exponent capacity")
    return HALF + q - (1 << 52), exponent


def toward_base(a):
    return (a+BASE+1)//2 if a < BASE else (a+BASE)//2


def input_words(packet):
    A.need(len(packet) == SOURCE_N, "input_domain", "complete positive source")
    w = struct.unpack("<104Q", packet)
    A.need(w[:4] == (IN_MAGIC, 1, D5, Q) and w[6] == 32, "input_domain", "header")
    a, c, total = w[4], w[5], w[7]
    rows = [tuple(w[i:i+3]) for i in range(8, 104, 3)]
    A.need(Q//4 <= a <= 3*Q//4 and c == toward_base(a), "input_domain", "candidate and center")
    A.need(all(1 <= u <= D5 and 1 <= v <= D5 and 0 <= n <= NMAX for u,v,n in rows),
           "input_domain", "all rows")
    A.need(sum(r[0] for r in rows) == sum(r[1] for r in rows) == D5,
           "input_domain", "component normalization")
    A.need(any(u != v for u,v,_ in rows), "input_domain", "identifiable")
    A.need(total == sum(r[2] for r in rows) and 1 <= total <= NMAX, "input_domain", "count total")
    return rows, a, c, total


def verify_dag(packet, output, work, label):
    rows, a, c, total = input_words(packet)
    A.need(len(output) == OUTPUT_N and len(work) == WORK_N, "buffer", "full positive output/work")
    words = struct.unpack("<5768Q", work)
    count, divisions, multiplies, final, wt, noop, reserved0, reserved1 = words[:8]
    A.need(count <= 960 and divisions <= 32 and multiplies <= 927
           and count == divisions+multiplies, "dag", "bounded totals")
    A.need(wt == total and noop == int(c == BASE) and reserved0 == reserved1 == 0,
           "dag", "work header")
    A.need(all(x == 0 for x in words[8+6*count:]), "dag", "complete unused slots zero")
    nodes, powers, leaves, seen_div, seen_mul = [], [], set(), 0, 0
    for i in range(count):
        kind, row, left, right, mbits, exponent = words[8+6*i:14+6*i]
        A.need(HALF <= mbits < ONE and 0 <= exponent <= 2*BIAS, "dag", "node numeric domain")
        if kind == 1:
            A.need(0 <= row < 32 and left == right == 0 and row not in leaves
                   and rows[row][2] > 0, "dag", "ratio leaf identity")
            leaves.add(row)
            u,v,_ = rows[row]
            expected = normalized_rne((Q-a)*u+a*v, (Q-c)*u+c*v)
            power = tuple(int(j == row) for j in range(32))
            seen_div += 1
        else:
            A.need(kind == 2 and 0 <= row <= 32 and 1 <= left <= i and 1 <= right <= i,
                   "dag", "multiplication references")
            lm, le = nodes[left-1][4:]
            rm, re = nodes[right-1][4:]
            expected = normalized_rne(((lm & MASK52)+(1 << 52))*((rm & MASK52)+(1 << 52)),
                                      1 << 106, le+re-2*BIAS)
            power = tuple(x+y for x,y in zip(powers[left-1], powers[right-1]))
            A.need(sum(power) <= NMAX, "dag", "symbolic degree capacity")
            A.need(row == 32 or all(p == 0 for j,p in enumerate(power) if j != row),
                   "dag", "row product scope")
            seen_mul += 1
        A.need((mbits, exponent) == expected, "exact_rne_node", label + ":" + str(i+1))
        nodes.append((kind,row,left,right,mbits,exponent))
        powers.append(power)
    A.need((seen_div,seen_mul) == (divisions,multiplies), "dag", "all node kinds counted")
    if c == BASE:
        A.need(count == divisions == multiplies == final == 0, "dag", "NoUpdate performs no ratio")
        mbits, exponent, accepted = HALF, BIAS+1, False
    else:
        A.need(count > 0 and final == count, "dag", "last node is result")
        A.need(leaves == {i for i,r in enumerate(rows) if r[2] > 0}, "dag", "exact active support")
        A.need(powers[final-1] == tuple(r[2] for r in rows), "dag", "final complete product exponents")
        reachable, pending = set(), [final]
        while pending:
            cur = pending.pop()
            if cur in reachable:
                continue
            reachable.add(cur)
            if nodes[cur-1][0] == 2:
                pending.extend(nodes[cur-1][2:4])
        A.need(reachable == set(range(1,count+1)), "dag", "all recorded nodes contribute")
        mbits, exponent = nodes[-1][4:]
        threshold_check = ((mbits & MASK52)+(1 << 52)) * ((1 << 38)*2048) >= \
                          1920*((1 << 38)+1)*(1 << 53)
        accepted = exponent > BIAS+11 or (exponent == BIAS+11 and threshold_check)
    wanted = [OUT_MAGIC,1,Q,total,a,c,int(accepted),int(c == BASE),mbits,exponent,
              divisions,multiplies,final,1920,1 << 38,0]
    A.need(output == struct.pack("<16Q",*wanted), "complete_output", label)
    return {"accepted":accepted, "no_update":c == BASE, "divisions":divisions,
            "multiplications":multiplies, "nodes":count, "final_node":final,
            "mantissa_bits":mbits, "biased_exponent":exponent,
            "output_sha256":digest(output), "work_sha256":digest(work),
            "rows":rows, "alternate":a, "center":c, "total":total}


def call_capture(z, label, metadata, positive):
    base = "calls/" + (label if positive else "reject_" + label) + "/"
    packet = z.read(base+"input.bin")
    intent = strict_json(z.read(base+"CALL_INTENT.json"))
    ret = strict_json(z.read(base+"CALL_RETURN.json"))
    src, out, work = [z.read(base+n) for n in ("source_after.bin","output_after.bin","work_after.bin")]
    alias = intent["alias_source_output"]
    A.equal(alias, label == "actual_alias", "buffer", "actual alias case")
    A.need(type(intent["source_bytes"]) is int and intent["source_bytes"] == len(packet),
           "buffer", "source declared extent")
    A.need(all(type(intent[k]) is int and 0 < intent[k] <= WORK_N+1
               for k in ("output_bytes","work_bytes")), "buffer", "declared writable extents")
    src_before = RED+packet+RED
    out_before = src_before if alias else RED+bytes([165])*intent["output_bytes"]+RED
    work_before = RED+bytes([165])*intent["work_bytes"]+RED
    A.need(intent["before_complete_sha256"] == [digest(x) for x in (src_before,out_before,work_before)],
           "buffer", "all initial allocation identities")
    A.need(src == src_before, "buffer", "entire source unchanged")
    A.need(len(out) == len(out_before) and len(work) == len(work_before)
           and all(x[:32] == RED and x[-32:] == RED for x in (src,out,work)),
           "buffer", "complete extents and red zones")
    observed = {
        "abi_status":ret["raw_return"] >> 32, "core_result":ret["raw_return"] & 0xffffffff,
        "output_capture_is_source_allocation":alias,
        "output_unchanged":out == out_before, "work_unchanged":work == work_before,
        "source_unchanged":True, "redzones_unchanged":True, "raw_return":ret["raw_return"],
    }
    A.need(ret == observed, "call_receipt", "all return observations derived")
    A.need(all(metadata[k] == v and type(metadata[k]) is type(v) for k,v in observed.items()),
           "call_receipt", "native record exact receipt")
    if positive:
        A.need(not alias and intent["output_bytes"] == OUTPUT_N and intent["work_bytes"] == WORK_N
               and ret["abi_status"] == 0 and ret["core_result"] == OUTPUT_N,
               "call_receipt", "positive status and extents")
    else:
        expected = (4,0) if alias else ((1,0) if label == "work_above_foreign_extent" else (0,0xffffffff))
        A.need((ret["abi_status"],ret["core_result"]) == expected and out == out_before
               and work == work_before, "refusal", "exact rejection without mutations")
    return packet, out[32:-32], work[32:-32], intent


def refusal_inputs():
    u = [D5-31]+[1]*31
    v = [1,D5-31]+[1]*30
    words = [IN_MAGIC,1,D5,Q,Q//4,toward_base(Q//4),32,1]
    for i,(x,y) in enumerate(zip(u,v)):
        words.extend((x,y,int(i == 0)))
    specs = (
        ("magic",0,0),("schema",1,2),("D5",2,D5+1),("Q",3,Q+1),
        ("alternate_low",4,Q//4-1),("alternate_high",4,3*Q//4+1),
        ("alternate_u64max",4,(1 << 64)-1),("midpoint",5,BASE),("support",6,31),
        ("total_zero",7,0),("total_high",7,NMAX+1),("total_mismatch",7,2),
        ("u_zero",8,0),("u_high",8,D5+1),("v_zero",9,0),("v_high",9,D5+1),
        ("count_high",10,NMAX+1),("count_u64max",10,(1 << 64)-1),
        ("u_normalization",8,D5-32),("v_normalization",9,2))
    out = {}
    for name,i,value in specs:
        w = words.copy(); w[i] = value
        out[name] = (struct.pack("<104Q",*w),OUTPUT_N,WORK_N)
    for name,changes in (
        ("identical_laws",[(9+3*i,u[i]) for i in range(32)]),
        ("zero_aggregate",[(10,0)]),
        ("excess_aggregate",[(10,NMAX),(13,1),(7,NMAX)])):
        w = words.copy()
        for i,value in changes: w[i] = value
        out[name] = (struct.pack("<104Q",*w),OUTPUT_N,WORK_N)
    base = struct.pack("<104Q",*words)
    out.update({
        "input_short":(base[:-1],OUTPUT_N,WORK_N),
        "input_long":(base+b"\0",OUTPUT_N,WORK_N),
        "output_short":(base,OUTPUT_N-1,WORK_N),
        "output_long":(base,OUTPUT_N+1,WORK_N),
        "work_short":(base,OUTPUT_N,WORK_N-1),
        "work_above_foreign_extent":(base,OUTPUT_N,WORK_N+1)})
    return out


def product_tree(values):
    # Balanced multiplication is intentionally different from the writer's order.
    while len(values) > 1:
        values = [values[i]*values[i+1] if i+1 < len(values) else values[i]
                  for i in range(0,len(values),2)]
    return values[0] if values else 1


def original_product(z, rows, a, c, record):
    top, bot = [], []
    for u,v,n in rows:
        na,nc = (Q-a)*u+a*v, (Q-c)*u+c*v
        common = math.gcd(na,nc)
        top.append(pow(na//common,n))
        bot.append(pow(nc//common,n))
    values = (product_tree(top),product_tree(bot))
    identities = {}
    for word,expected in zip(("numerator","denominator"),values):
        path = record["products"][word]["path"]
        data = z.read(path)
        pin = record["products"][word]
        A.pin(data,(pin["bytes"],pin["sha256"]),path)
        A.need(len(data)>0 and data[-1]!=0 and int.from_bytes(data,"little") == expected,
               "exact_original_product", word)
        A.need(expected.to_bytes((expected.bit_length()+7)//8,"little") == data,
               "exact_original_product", "canonical byte equality")
        identities[word] = {"bytes":len(data),"sha256":digest(data),"bits":expected.bit_length()}
    return values[0] >= 1920*values[1], identities


def control_receipts(read_bytes, controller_bytes):
    read = strict_json(read_bytes)
    controller = strict_json(controller_bytes)
    A.need(controller["state"] == "succeeded" and controller["exit_code"] == 0
           and controller["output_complete"] is True and controller["output_durable"] is True
           and controller["terminal_publication_confirmed"] is True
           and controller["automatic_retry"] is False and controller["cancelled"] is False
           and controller["timed_out"] is False, "original_controls", "controller terminal")
    A.need(read["job_id"] == controller["job_id"], "original_controls", "same original controller")
    for stream in ("stdout", "stderr"):
        row = read[stream]
        data = bytes.fromhex(row["bytes_hex"])
        A.need(row["eof"] is True and row["offset"] == 0
               and row["next_offset"] == row["size"] == len(data)
               and data.decode("utf-8") == row["text"]
               and controller["log_bytes"][stream] == {"seen":len(data),"stored":len(data)}
               and controller["log_synced"][stream] is True
               and controller["log_truncated"][stream] is False
               and controller["log_errors"][stream] is None,
               "original_controls", "complete original " + stream)
    A.need(read["stderr"]["text"] == "", "original_controls", "controller stderr")
    provider = strict_json(read["stdout"]["text"])
    receipt = provider["cloud_receipt"]
    A.need(provider["state"] == receipt["state"] == "succeeded" and receipt["exit_code"] == 0
           and provider["cloud_execution_stopped"] is True
           and receipt["cloud_execution_stopped"] is True
           and receipt["cloud_process_group_alive"] is False
           and receipt["execution_started"] is True and receipt["reason"] is None
           and provider["submit_attempts"] == 1 and provider["error_code"] is None
           and provider["refresh_error"] is None and provider["job_id"] == receipt["job_id"],
           "original_controls", "provider terminal and same job")
    A.need(provider["code_sha256"] == "e128372e7d7d06809f4b831aa6f85f4ddd432e324dcbcf7fe2fe22de8ea18cbd",
           "original_controls", "exact executed entry")
    for name, key in (("SCALED_GATE_RAW.zip","scaled"),("SCALED_GATE_OUTER_RESULT.json","outer")):
        row = provider["artifacts"][name]
        A.need((row["size"],row["sha256"]) == PINS[key], "original_controls", "returned artifact")
    return {"controller_exit_code":0,"provider_exit_code":0,"provider_stopped":True,
            "provider_process_group_alive":False,"original_submit_attempts":1,
            "original_streams_complete":True,"actual_execution_entry_sha256":provider["code_sha256"]}


def audit_all(scaled_bytes, outer_bytes, learning_bytes, provider_bytes, controller_bytes):
    controls = control_receipts(provider_bytes, controller_bytes)
    scaled, outer_index = archive(scaled_bytes,"OUTER_MEMBERS.json",33)
    primary_bytes = scaled.read("original/CLOSED_RAW.zip")
    A.pin(primary_bytes,PINS["primary"],"original primary")
    primary, _ = archive(primary_bytes,"CLOSED_MEMBER_INDEX.json",972)
    learning, _ = archive(learning_bytes,"CLOSED_MEMBER_INDEX.json",499)
    outer = strict_json(outer_bytes)
    terminal = strict_json(scaled.read("original/TERMINAL.json"))
    result = strict_json(primary.read("RESULT.json"))
    native = strict_json(primary.read("NATIVE_RESULT.json"))
    refs = strict_json(primary.read("REFERENCE_RESULT.json"))
    A.equal(outer_index["primary_success_validated"],True,"terminal","outer archive validated")
    A.need(outer["failure"] is None and outer["cancel_signal"] is None
           and outer["exit_code_candidate"] == 0 and outer["child"]["returncode"] == 0
           and outer["child"]["leader_reaped"] is True
           and outer["child"]["original_group_observed_empty"] is True,
           "terminal","saved outer success")
    A.need(outer["archive"]["bytes"] == len(scaled_bytes)
           and outer["archive"]["sha256"] == digest(scaled_bytes)
           and outer["archive"]["members"] == 33, "terminal","outer original archive")
    A.need(terminal["status"] == result["status"] == "passed_pending_outer",
           "terminal","inner status not substituted for outer")
    for observed in (terminal["native_counts"],result["native_counts"],native["native_calls"],
                     outer["qualification"]["native_counts"]):
        A.need(observed == {"native_entered":160,"native_returned":160},"terminal","160 original calls")
    for observed in (result["compiler_method_observations"],native["compiler_method_observations"],
                     outer["qualification"]["compiler_method_observations"]):
        A.need(observed == METHODS,"terminal","original compiler counters")
    A.need(result["native_positive"] == 130 and result["native_refusals"] == 30,
           "terminal","original case totals")
    A.need(result["inputs_before"] == result["inputs_after"] and len(result["inputs_before"]) == 11,
           "source_identity","eleven source identities unchanged")
    for name,pin in result["inputs_before"].items():
        A.pin(scaled.read("inputs/source/"+name),(pin["bytes"],pin["sha256"]),name)
    binding = strict_json(scaled.read("inputs/EXECUTION_BINDING_R0.private.json"))
    protocol_bytes = scaled.read("inputs/PROTOCOL_R0.json")
    A.pin(protocol_bytes,(5288,"13bcb91083c95741fb458907a13c925322dff5760678c0293229ca4c505e8636"),
          "R2/R3 exact protocol")
    A.need(binding["source_protocol"]["sha256"] == digest(protocol_bytes),
           "source_identity","outer binding protocol")
    build = strict_json(primary.read("BUILD_RECEIPT.private.json"))
    machine = strict_json(primary.read("MACHINE_ABI_BEFORE_CHECK.json"))
    so = primary.read("selector.so"); obj = primary.read("MACHINE_OBJECT.o")
    A.need(build["artifact_sha256"] == native["artifact_sha256"] == digest(so)
           and build["artifact_bytes"] == len(so), "compiled_identity","actual native image")
    A.need(build["object_sha256"] == machine["object_sha256"] == digest(obj)
           and machine["object_bytes"] == len(obj), "compiled_identity","actual machine object")
    for b in (build,machine):
        A.need(b["exports"] == EXPORTS and b["foreign_buffer_exports"] == [["f0",WORK_N]]
               and b["profile"] == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
               "compiled_identity","exact eight exports and borrowed ABI")
    A.need(machine["type"] == "HIAProgramMachine" and build["ok"] is True,
           "compiled_identity","saved official metadata")
    A.need(len(native["positive"]) == len(refs["cases"]) == 130 and len(native["negative"]) == 30,
           "record_identity","complete panel")
    positives = index_rows(native["positive"],lambda x:x["id"],"native positives")
    negatives = index_rows(native["negative"],lambda x:x["id"],"native refusals")
    references = index_rows(refs["cases"],lambda x:x["id"],"reference positives")
    A.need(set(positives) == set(references),"record_identity","same positive identities")
    labels = set(positives) | {"reject_"+k for k in negatives}
    expected_call_names = {"calls/"+label+"/"+name for label in labels for name in
                           ("input.bin","CALL_INTENT.json","source_after.bin","output_after.bin",
                            "work_after.bin","CALL_RETURN.json")}
    A.need({n for n in primary.namelist() if n.startswith("calls/")} == expected_call_names,
           "archive","160 complete six-file calls")
    frozen_bytes = scaled.read("inputs/source/FROZEN_LEARNING_INPUTS_R0.json")
    A.pin(frozen_bytes,PINS["frozen"],"frozen learning input")
    frozen = strict_json(frozen_bytes)
    members = {}
    for key,name in (("support","SUPPORT"),("training","TRAINING_FROZEN"),("validation","VALIDATION_FROZEN")):
        data = learning.read("evidence/"+name+".json")
        A.pin(data,PINS[key],"original "+name)
        A.need(frozen["original_members"][name+".json"] == {"bytes":len(data),"sha256":digest(data)},
               "learning_binding","frozen original member")
        members[key] = strict_json(data)
    A.need(frozen["complete_original_archive"] == {"bytes":len(learning_bytes),"sha256":digest(learning_bytes)}
           and frozen["new_fits"] == frozen["new_samples"] == 0,"learning_binding","whole original source")
    support = members["support"]
    A.need(support["D5"] == D5 and len(support["histories"]) == 32
           and all(r["paths"] == 32 for r in support["histories"]),
           "learning_binding","T5 support")
    catalog = [r["units"] for r in support["histories"]]
    A.need(frozen["catalog"] == catalog,"learning_binding","full component catalog")
    key = lambda r:(r["family"],r["replica"])
    old_train = index_rows(members["training"]["records"],key,"original training")
    old_val = index_rows(members["validation"]["records"],key,"original validation")
    fr = index_rows(frozen["records"],key,"frozen inputs")
    expected_keys = {(family,i) for family in ("quarter","half","three_quarters") for i in range(32)}
    A.need(set(fr) == set(old_train) == set(old_val) == expected_keys,
           "learning_binding","all 96 family/replica identities")
    saved_labels = {"saved_"+family+"_"+str(i):(family,i) for family,i in expected_keys}
    A.need(set(saved_labels) <= set(positives),"learning_binding","all saved cases executed")
    records = []; saved = []; family_counts = Counter(); sums = Counter()
    for label,nat in positives.items():
        A.current = label
        packet,out,work,_ = call_capture(primary,label,nat,True)
        got = verify_dag(packet,out,work,label)
        ref = references[label]
        A.need(digest(packet) == ref["input_sha256"] and got["output_sha256"] == ref["output_sha256"]
               == nat["output_sha256"] and got["work_sha256"] == ref["work_sha256"] == nat["work_sha256"],
               "reference_binding","full input/output/work identities")
        for field in ("accepted","no_update","divisions","multiplications"):
            A.equal(got[field],nat[field],"reference_binding",field)
        for field in ("divisions","multiplications","final_node","mantissa_bits","biased_exponent"):
            A.equal(got[field],ref[field],"reference_binding",field)
        A.equal(got["accepted"],ref["reference_accepted"],"reference_binding","acceptance")
        A.equal(got["no_update"],ref["reference_no_update"],"reference_binding","NoUpdate")
        A.need([list(r) for r in got["rows"]] == ref["rows"] and got["alternate"] == ref["alternate"]
               and got["center"] == ref["center"],"reference_binding","all actual input rows")
        if label in saved_labels:
            family,replica = saved_labels[label]
            f,t,v = fr[(family,replica)],old_train[(family,replica)],old_val[(family,replica)]
            A.need(got["rows"] == [tuple(pair)+(n,) for pair,n in zip(catalog,v["counts"])]
                   and f["counts"] == v["counts"],"learning_binding","actual validation counts")
            A.need(got["alternate"] == f["alternate_word"] == v["alternate_word"] == t["fit"]["word"]
                   and got["center"] == f["shrink_word"] == v["shrink_word"] == t["shrink_word"],
                   "learning_binding","original frozen fit and shrink")
            A.need(f["accepted"] is v["accepted"] and v["M"] == 1920
                   and ref["original_products"] == f["products"]
                   and ref["original_exact_acceptance"] is v["accepted"],
                   "learning_binding","saved original decision")
            exact,ids = original_product(learning,got["rows"],got["alternate"],got["center"],f)
            for word in ("numerator","denominator"):
                A.need(ids[word]["bits"] == v[word+"_bits"]
                       and {k:ids[word][k] for k in ("bytes","sha256")} == v[word+"_file"],
                       "learning_binding","original integer metadata")
            A.equal(exact,v["accepted"],"exact_gate","original decision")
            A.need(not got["accepted"] or exact,"native_implies_exact","1920 threshold")
            A.need(v["no_update"] is got["no_update"] and
                   v["selected_word"] == (got["center"] if exact else BASE),
                   "learning_binding","original policy selection")
            family_counts[(family,"cases")] += 1
            family_counts[(family,"native_accept")] += int(got["accepted"])
            family_counts[(family,"exact_accept")] += int(exact)
            family_counts[(family,"false_reject")] += int(exact and not got["accepted"])
            saved.append({"family":family,"replica":replica,"id":label,
                          "native_accept":got["accepted"],"original_exact_accept":exact,
                          "implication_holds":not got["accepted"] or exact,"products":ids})
        rec = {k:v for k,v in got.items() if k != "rows"}
        rec.update({"id":label,"input_sha256":digest(packet),"full_output_and_work_verified":True})
        records.append(rec)
        sums["nodes"] += got["nodes"]; sums["divisions"] += got["divisions"]
        sums["multiplications"] += got["multiplications"]; sums["NoUpdate"] += int(got["no_update"])
    refusals = refusal_inputs()
    A.need(set(negatives) == set(refusals)|{"actual_alias"},"refusal","all fixed rejection labels")
    refused = []
    for label,nat in negatives.items():
        A.current = "reject_"+label
        packet,out,work,intent = call_capture(primary,label,nat,False)
        if label == "actual_alias":
            expected = (primary.read("calls/saved_quarter_0/input.bin"),OUTPUT_N,WORK_N)
        else:
            expected = refusals[label]
        A.need((packet,intent["output_bytes"],intent["work_bytes"]) == expected,
               "refusal","exact malformed packet and extents")
        refused.append({"id":label,"abi_status":nat["abi_status"],"core_result":nat["core_result"],
                        "full_source_output_work_unchanged":True,"input_sha256":digest(packet)})
    A.need(len(saved) == 96 and len(records) == 130 and len(refused) == 30,
           "completion","complete original scope")
    return {
        "schema":"scaled-gate.saved-independent-review.r0","status":"passed_saved_byte_review",
        "scope":SCOPE,"identities":{k:{"bytes":v[0],"sha256":v[1]} for k,v in PINS.items()},
        "original_call_counts":{"positive":130,"refusal":30,"total":160},
        "original_compiler_counters":METHODS,
        "archive_members":{"outer":33,"primary":972,"learning":499},
        "all_complete_call_buffers_verified":160,
        "positive_complete_payload_bytes_verified":130*(OUTPUT_N+WORK_N),
        "dag_totals":dict(sums),"saved_learning_cases":96,"exact_original_integer_files_verified":192,
        "native_accept_implies_original_exact_gate_all":True,
        "families":{f:{k:family_counts[(f,k)] for k in ("cases","native_accept","exact_accept","false_reject")}
                    for f in ("quarter","half","three_quarters")},
        "positive":records,"refusals":refused,"saved_learning":saved,
        "original_controls_verified":controls,
        "original_saved_outer":{"child_returncode":0,"leader_reaped":True,"group_observed_empty":True,
            "wall_through_archive_readback_seconds":outer["wall_through_archive_readback_seconds"],
            "child_elapsed_seconds":outer["child"]["elapsed_seconds"],
            "parent_CPU_seconds_cumulative":outer["parent_CPU_seconds_cumulative"],
            "children_CPU_seconds_cumulative":outer["children_CPU_seconds_cumulative"],
            "provider_terminal_check":"separate original control receipt verified"},
        "limitations":[
            "Saved executions and their exact arithmetic are checked; no whole-language or backend proof.",
            "The scoped integer DAG review is not a new candidate execution or new statistical trial.",
            "Original learning negative results and unchanged classification policy are not changed.",
            "Provider success is corroborated by its separate original control receipt; no marker is treated as a process exit.",
            "The actual 96 statistical decisions are checked; universal e-value validity depends on the stated sampling/model assumptions.",
        ],
    }


def json_bytes(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def write_new(path,data):
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            f.write(data);f.flush();os.fsync(fd)
    finally:
        os.close(fd)


def main():
    global A
    parser = argparse.ArgumentParser()
    parser.add_argument("--scaled-archive",required=True)
    parser.add_argument("--scaled-outer",required=True)
    parser.add_argument("--learning-archive",required=True)
    parser.add_argument("--provider-read",required=True)
    parser.add_argument("--controller-terminal",required=True)
    parser.add_argument("--out",required=True)
    args = parser.parse_args()
    A = Audit()
    start, cpu = time.monotonic(), time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(60,65))
    resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    def alarm(signum,frame):
        raise TimeoutError("readonly review wall budget")
    signal.signal(signal.SIGALRM,alarm); signal.alarm(90)
    out = Path(args.out)
    out.mkdir(mode=0o700,parents=False,exist_ok=False)
    source = Path(__file__).read_bytes()
    source_id = {"bytes":len(source),"sha256":digest(source)}
    inputs = [("scaled",args.scaled_archive),("outer",args.scaled_outer),("learning",args.learning_archive),
              ("provider_read",args.provider_read),("controller",args.controller_terminal)]
    before, loaded = {}, {}
    write_new(out/"INTENT.json",json_bytes({"schema":"scaled-saved-review.intent.r0",
        "scope":SCOPE,"source":source_id,"input_pins":{k:PINS[k] for k,_ in inputs},
        "budgets":{"cpu_soft":60,"cpu_hard":65,"wall":90,"address_space_bytes":512*MIB},
        "python":sys.version,"byteorder":sys.byteorder}))
    try:
        for key,path in inputs:
            loaded[key],before[key] = read_pinned(path,PINS[key])
        report = audit_all(loaded["scaled"],loaded["outer"],loaded["learning"],
                           loaded["provider_read"],loaded["controller"])
        for key,path in inputs:
            check,after = read_pinned(path,PINS[key])
            A.need(after == before[key] and check == loaded[key],"input_file","final unchanged original")
        A.need(Path(__file__).read_bytes() == source,"source_identity","reader unchanged")
        report["checks"] = {"total":sum(A.counts.values()),"categories":dict(A.counts),"failed":0}
        report["reader_source"] = source_id
        report["reader_resources_before_result"] = {
            "wall_seconds":time.monotonic()-start,"process_CPU_seconds":time.process_time()-cpu,
            "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        data = json_bytes(report)
        write_new(out/"RESULT.json",data)
        manifest = [{"path":p.name,"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())}
                    for p in sorted(out.iterdir()) if p.is_file()]
        write_new(out/"CLOSED.json",json_bytes({"files":manifest,"status":"saved_review_complete_pending_outer",
                   "source":source_id,"all_input_bytes_unchanged":True}))
        fd = os.open(out,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        if time.monotonic()-start > 90:
            raise TimeoutError("final custody outside wall budget")
        signal.alarm(0)
        print(json.dumps({"status":"passed","result_bytes":len(data),"result_sha256":digest(data),
                          "checks":report["checks"],"families":report["families"],
                          "dag_totals":report["dag_totals"]},sort_keys=True))
        return 0
    except BaseException as exc:
        detail = {"status":"failed","error_type":type(exc).__name__,"error":str(exc),
                  "current":A.current,"checks":dict(A.counts),"scope":SCOPE,
                  "wall_seconds":time.monotonic()-start,"CPU_seconds":time.process_time()-cpu}
        try: write_new(out/"FAILURE.json",json_bytes(detail))
        except BaseException: pass
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

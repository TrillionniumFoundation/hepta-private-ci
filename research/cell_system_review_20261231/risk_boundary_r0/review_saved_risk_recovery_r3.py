#!/usr/bin/env python3
"""Independent review of saved risk-gate bytes; no candidate import or native call."""
import argparse
from collections import Counter
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import random
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile
sys.dont_write_bytecode=True
D5,Q,BASE,NMAX,BIAS=7372800,1<<24,1<<23,16384,400000
HALF,ONE,MASK52=0x3fe0000000000000,0x3ff0000000000000,(1<<52)-1
IN_MAGIC,OUT_MAGIC=(int.from_bytes(x,'little') for x in (b'HD5RBR00',b'HD5RBOUT'))
SOURCE_N,OUTPUT_N,WORK_N,RED=848,144,46144,bytes([199])*32
MIB=1<<20
A=None
PROTOCOL_PIN=(7313,'6276c39ee1853fc01b26a8976ac742b11660340fa9fb2f8eb62e8ea14a4315d9')
CANDIDATE_PIN=(13533,'5b51a26c0e94ca3858b3c89f920f4163f89692e7ada1107735c12c3388f2ada9')
VALUE_PIN=(1877576,'6175f45f0d98df15ee15c54356fb6412835907b9a91af8eda4e7ba4eebc22404')
OLD_FROZEN_PIN=(104470,'38444e4c3091987117b7acd183ad3cdda165d92ecbffcc291f2d834d58105a55')
METHODS={k+'_'+side:n for k,n in (('assemble_program',1),('emit_program_machine',2),('compile_program_machine',1),('verify_program',5)) for side in ('entered','returned')}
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
    w = struct.unpack("<106Q", packet)
    A.need(w[:4] == (IN_MAGIC, 2, D5, Q) and w[7] == 32 and w[9] == 0, "input_domain", "header")
    a, c, d, total = w[4], w[5], w[6], w[8]
    rows = [tuple(w[i:i+3]) for i in range(10, 106, 3)]
    A.need(Q//4 <= a <= 3*Q//4 and c == toward_base(a), "input_domain", "candidate and center")
    wanted_d=c+(1 if c<=BASE else -1)*(abs(BASE-c)//4)
    A.need(d==wanted_d,"input_domain","exact risk boundary separate from center")
    A.need(all(1 <= u <= D5 and 1 <= v <= D5 and 0 <= n <= NMAX for u,v,n in rows),
           "input_domain", "all rows")
    A.need(sum(r[0] for r in rows) == sum(r[1] for r in rows) == D5,
           "input_domain", "component normalization")
    A.need(any(u != v for u,v,_ in rows), "input_domain", "identifiable")
    A.need(total == sum(r[2] for r in rows) and 1 <= total <= NMAX, "input_domain", "count total")
    return rows, a, c, d, total


def verify_dag(packet, output, work, label):
    rows, a, c, d, total = input_words(packet)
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
            expected = normalized_rne((Q-a)*u+a*v, (Q-d)*u+d*v)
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
        threshold_check = ((mbits & MASK52)+(1 << 52)) * ((1 << 38)*4096) >= \
                          3840*((1 << 38)+1)*(1 << 53)
        accepted = exponent > BIAS+12 or (exponent == BIAS+12 and threshold_check)
    wanted = [OUT_MAGIC,2,Q,total,a,c,d,int(accepted),int(c == BASE),mbits,exponent,
              divisions,multiplies,final,3840,1 << 38,0,0]
    A.need(output == struct.pack("<18Q",*wanted), "complete_output", label)
    return {"accepted":accepted, "no_update":c == BASE, "divisions":divisions,
            "multiplications":multiplies, "nodes":count, "final_node":final,
            "mantissa_bits":mbits, "biased_exponent":exponent,
            "output_sha256":digest(output), "work_sha256":digest(work),
            "rows":rows, "alternate":a, "center":c, "risk_boundary":d, "total":total}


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
    for key in ("native_call_wall_seconds","native_call_cpu_seconds"):
        A.need(type(ret[key]) is float and math.isfinite(ret[key]) and 0<=ret[key]<=300,"call_receipt","bounded actual time field")
        observed[key]=ret[key]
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


def product_tree(values):
    # Balanced multiplication is intentionally different from the writer's order.
    while len(values) > 1:
        values = [values[i]*values[i+1] if i+1 < len(values) else values[i]
                  for i in range(0,len(values),2)]
    return values[0] if values else 1


EXPORTS = ["f0", "gp_div_normal", "mish_log32_shrjam_r46_v1", "mul64",
           "multiply_high", "pack64", "sg_exact_u64", "shrjam"]
ENTRY_SHA = "97d5275bf4d8e934fa329d8ff8676cce2d97e3d56f69335638425d1a3a229524"
BINDING_SHA = "f30ffa00144d99449402273e37ce5a73a4f3bfd9c15dd98b18c027bbe8746407"
CHECKPOINTS = [256, 512, 1024, 2048, 4096, 8192, 16384]
FAMILIES = ("quarter", "half", "three_quarters")
FEES = [["0", "1"], ["1", "10000"], ["1", "2000"], ["1", "1000"], ["1", "200"]]
SCOPE = "Independent review of the original saved risk-boundary execution, with no candidate import, fit, new experimental draw, compiler call, native call, or owner adoption."


def boundary(c):
    return c + (1 if c <= BASE else -1)*(abs(BASE-c)//4)


def encode_packet(rows, a):
    c = toward_base(a)
    w = [IN_MAGIC, 2, D5, Q, a, c, boundary(c), 32, sum(r[2] for r in rows), 0]
    for row in rows:
        w.extend(row)
    return struct.pack("<106Q", *w)


def deterministic_inputs():
    u, v = [D5-31]+[1]*31, [1,D5-31]+[1]*30
    out = {}
    def add(label, a, counts):
        rows = [(x,y,n) for x,y,n in zip(u,v,counts)]
        out[label] = encode_packet(rows,a)
    for a in (Q//4, BASE-8, BASE-6, BASE-2, BASE+2, BASE+6, BASE+8, 3*Q//4):
        for n in (1,2,3,NMAX-1,NMAX):
            add("first_"+str(a)+"_"+str(n),a,[n]+[0]*31)
        add("second_"+str(a),a,[0,NMAX]+[0]*30)
        add("all_support_"+str(a),a,[512]*32)
    for a in (BASE-1,BASE,BASE+1):
        add("no_update_"+str(a),a,[512]*32)
    a, d = Q//4, boundary(toward_base(Q//4))
    num, den = (Q-a)*u[0]+a*v[0], (Q-d)*u[0]+d*v[0]
    pn = pd = 1
    crossing = None
    # Linear exact recurrence is independent of the writer's power search.
    for n in range(1,NMAX+1):
        pn *= num; pd *= den
        if pn >= 3840*pd:
            crossing = n
            break
    A.need(crossing is not None and 1 < crossing < NMAX,"deterministic","interior crossing")
    for n in (crossing-1,crossing,crossing+1):
        add("threshold_"+str(n),a,[n]+[0]*31)
    A.need(len(out)==62,"deterministic","complete fixed positive set")
    return out


def refusal_inputs():
    u, v = [D5-31]+[1]*31, [1,D5-31]+[1]*30
    base = encode_packet([(x,y,int(i==0)) for i,(x,y) in enumerate(zip(u,v))],Q//4)
    words = list(struct.unpack("<106Q",base))
    c,d = toward_base(Q//4),boundary(toward_base(Q//4))
    specs = (
        ("magic",0,0),("old_schema",1,1),("D5",2,D5+1),("Q",3,Q+1),
        ("alternate_low",4,Q//4-1),("alternate_high",4,3*Q//4+1),
        ("alternate_u64max",4,(1<<64)-1),("midpoint",5,BASE),
        ("midpoint_u64max",5,(1<<64)-1),("old_denominator",6,c),
        ("risk_boundary_plus_one",6,d+1),("risk_boundary_u64max",6,(1<<64)-1),
        ("support",7,31),("total_zero",8,0),("total_high",8,NMAX+1),
        ("total_mismatch",8,2),("reserved",9,1),("u_zero",10,0),
        ("u_high",10,D5+1),("v_zero",11,0),("v_high",11,D5+1),
        ("count_high",12,NMAX+1),("count_u64max",12,(1<<64)-1),
        ("u_normalization",10,D5-32),("v_normalization",11,2))
    result = {}
    for label,i,value in specs:
        w=words.copy();w[i]=value
        result[label]=(struct.pack("<106Q",*w),OUTPUT_N,WORK_N)
    for label,changes in (
        ("identical_laws",[(11+3*i,u[i]) for i in range(32)]),
        ("zero_aggregate",[(12,0)]),
        ("excess_aggregate",[(12,NMAX),(15,1),(8,NMAX)])):
        w=words.copy()
        for i,value in changes:w[i]=value
        result[label]=(struct.pack("<106Q",*w),OUTPUT_N,WORK_N)
    result.update({"input_short":(base[:-1],OUTPUT_N,WORK_N),
                   "input_long":(base+b"\0",OUTPUT_N,WORK_N),
                   "output_short":(base,OUTPUT_N-1,WORK_N),
                   "output_long":(base,OUTPUT_N+1,WORK_N),
                   "work_short":(base,OUTPUT_N,WORK_N-1),
                   "work_above_foreign_extent":(base,OUTPUT_N,WORK_N+1)})
    A.need(len(result)==34,"refusal","fixed malformed set")
    return result


def check_positive(primary,label,nat,reference=None,expected_packet=None):
    packet,out,work,_=call_capture(primary,label,nat,True)
    got=verify_dag(packet,out,work,label)
    if expected_packet is not None:
        A.need(packet==expected_packet,"exact_input",label)
    for field in ("accepted","no_update","divisions","multiplications","output_sha256","work_sha256"):
        A.equal(nat[field],got[field],"native_record",label+":"+field)
    if reference is not None:
        for field in ("divisions","multiplications","final_node","mantissa_bits","biased_exponent",
                      "alternate","center","risk_boundary","output_sha256","work_sha256"):
            A.equal(reference[field],got[field],"reference_record",label+":"+field)
        A.need(reference["rows"]==[list(r) for r in got["rows"]]
               and reference["input_sha256"]==digest(packet),"reference_record","full exact input")
        A.equal(reference["reference_accepted"],got["accepted"],"reference_record","acceptance")
        A.equal(reference["reference_no_update"],got["no_update"],"reference_record","NoUpdate")
    else:
        A.need(type(nat["reference_seconds"]) is float and math.isfinite(nat["reference_seconds"])
               and 0<=nat["reference_seconds"]<=300,"native_record","reference time")
    got["input_sha256"]=digest(packet)
    return got


def exact_gate_implication(got):
    tops,bots=[],[]
    for u,v,n in got["rows"]:
        a,d=got["alternate"],got["risk_boundary"]
        top,bot=(Q-a)*u+a*v,(Q-d)*u+d*v
        common=math.gcd(top,bot)
        tops.append(pow(top//common,n));bots.append(pow(bot//common,n))
    top,bot=product_tree(tops),product_tree(bots)
    sig=(got["mantissa_bits"]&MASK52)+(1<<52)
    shift=got["biased_exponent"]-BIAS-53
    scaled_top,scaled_bot=sig<<max(shift,0),1<<max(-shift,0)
    A.need(scaled_top*bot*(1<<38)<=scaled_bot*top*((1<<38)+1),
           "exact_gate","saved normalized product at most C times exact product")
    exact=top>=3840*bot
    A.need(not got["accepted"] or exact,"native_implies_exact","3840 exact threshold")
    ids=[]
    for value in (top,bot):
        raw=value.to_bytes((value.bit_length()+7)//8,"little")
        ids.append({"bits":value.bit_length(),"bytes":len(raw),"sha256":digest(raw)})
    return {"exact_threshold_passes":exact,"native_implies_exact":True,
            "normalized_at_most_C_times_exact":True,
            "numerator":ids[0],"denominator":ids[1]}


def control_pair(pair,label,success):
    A.need(set(pair)=={"status","read"},"original_controls",label+" complete pair")
    status,read=pair["status"],pair["read"]
    A.need(status["output_complete"] is True and status["output_durable"] is True
           and status["terminal_publication_confirmed"] is True
           and status["automatic_retry"] is False and status["cancelled"] is False,
           "original_controls",label+" durable terminal")
    if success:
        A.need(status["state"]=="succeeded" and status["exit_code"]==0
               and status["timed_out"] is False,"original_controls",label+" success")
    else:
        A.need((status["state"]=="succeeded" and status["exit_code"]==0 and status["timed_out"] is False)
               or (status["exit_code"]==124 and status["timed_out"] is True),
               "original_controls",label+" original run success or retained transport timeout")
    A.need(status["job_id"]==read["job_id"],"original_controls",label+" same original controller")
    for stream in ("stdout","stderr"):
        row=read[stream];data=bytes.fromhex(row["bytes_hex"])
        A.need(row["eof"] is True and row["offset"]==0
               and row["next_offset"]==row["size"]==len(data)
               and data.decode("utf8")==row["text"]
               and status["log_bytes"][stream]=={"seen":len(data),"stored":len(data)}
               and status["log_synced"][stream] is True and status["log_truncated"][stream] is False
               and status["log_errors"][stream] is None,"original_controls",label+" full "+stream)
    A.need(read["stderr"]["text"]=="","original_controls",label+" stderr empty")
    return status,read["stdout"]["text"]


def controls_review(raw,risk_bytes,outer_bytes):
    bundle=strict_json(raw)
    A.need(bundle["schema"]=="hepta.risk-boundary.original-controls.r0"
           and set(bundle)=={"schema","submit","run","terminal"},"original_controls","closed controls set")
    _,submitted_text=control_pair(bundle["submit"],"submit",True)
    run_status,run_text=control_pair(bundle["run"],"run",False)
    _,terminal_text=control_pair(bundle["terminal"],"terminal",True)
    submitted,provider=strict_json(submitted_text),strict_json(terminal_text)
    A.need(submitted["job_id"]==provider["job_id"]
           and submitted["code_sha256"]==provider["code_sha256"]==ENTRY_SHA,
           "original_controls","same submitted scientific job and frozen entry")
    if run_text:
        run_provider=strict_json(run_text)
        A.need(run_provider["job_id"]==provider["job_id"]
               and run_provider["code_sha256"]==ENTRY_SHA,"original_controls","original run identity")
    receipt=provider["cloud_receipt"]
    A.need(provider["state"]==receipt["state"]=="succeeded" and receipt["exit_code"]==0
           and provider["cloud_execution_stopped"] is True and receipt["cloud_execution_stopped"] is True
           and receipt["cloud_process_group_alive"] is False and receipt["execution_started"] is True
           and receipt["reason"] is None and provider["submit_attempts"]==1
           and provider["error_code"] is None and provider["refresh_error"] is None
           and provider["job_id"]==receipt["job_id"],"original_controls","actual original provider stopped exit zero")
    for name,data in (("RISK_BOUNDARY_RAW.zip",risk_bytes),("RISK_BOUNDARY_OUTER_RESULT.json",outer_bytes)):
        artifact=provider["artifacts"][name]
        A.need((artifact["size"],artifact["sha256"])==(len(data),digest(data)),
               "original_controls","actual original artifact "+name)
    return {"original_run_controller_exit_code":run_status["exit_code"],
            "original_run_controller_timed_out":run_status["timed_out"],
            "terminal_status_controller_exit_code":0,"provider_exit_code":0,
            "provider_stopped":True,"provider_process_group_alive":False,
            "original_submit_attempts":1,"executed_entry_sha256":ENTRY_SHA}


def candidate_projection(candidate_raw,old_raw):
    A.pin(candidate_raw,CANDIDATE_PIN,"frozen candidate-only projection")
    A.pin(old_raw,OLD_FROZEN_PIN,"original independently reviewed learning input")
    candidate,old=strict_json(candidate_raw),strict_json(old_raw)
    expected={"schema":"hepta.d5-risk-boundary.frozen-candidates.r0",
              "catalog":old["catalog"],
              "records":[{k:r[k] for k in ("family","replica","alternate_word","shrink_word")}
                         for r in old["records"]],
              "origin":{"bytes":len(old_raw),"sha256":digest(old_raw)},
              "training_fits":0,"old_validation_consumed_by_new_gate":False}
    A.need(candidate==expected,"candidate_projection","exact original projection with no old validation fields")
    records=candidate["records"]
    keys={(f,i) for f in FAMILIES for i in range(32)}
    A.need(len(records)==96 and {(r["family"],r["replica"]) for r in records}==keys,
           "candidate_projection","all original family and replica identities")
    catalog=candidate["catalog"]
    A.need(type(catalog) is list and len(catalog)==32 and
           all(type(r) is list and len(r)==2 and all(type(x) is int and 1<=x<=D5 for x in r)
               for r in catalog),"candidate_projection","full strictly typed support")
    A.need(sum(r[0] for r in catalog)==sum(r[1] for r in catalog)==D5,
           "candidate_projection","both component normalizations")
    for r in records:
        A.need(set(r)=={"family","replica","alternate_word","shrink_word"}
               and type(r["replica"]) is int and type(r["alternate_word"]) is int
               and type(r["shrink_word"]) is int and Q//4<=r["alternate_word"]<=3*Q//4
               and r["shrink_word"]==toward_base(r["alternate_word"]),
               "candidate_projection","strict original candidate")
    return candidate


def bounded_time(value,label):
    A.need(type(value) is float and math.isfinite(value) and 0<=value<=300,
           "observed_resources",label)


def state_as_json(rng):
    version,words,normal=rng.getstate()
    return [version,list(words),normal]


def review_panel(primary,panel,positives,candidates,value_raw,protocol):
    A.pin(value_raw,VALUE_PIN,"previous exhaustive conditional Q16 value result")
    value=strict_json(value_raw)
    A.need(value["schema"]=="hepta.value-bridge.q16-diagnostic.r1"
           and value["new_fits"]==value["new_samples"]==value["new_statistical_gates"]==value["owner_adoptions"]==0,
           "saved_value","saved value scope")
    values=index_rows(value["records"],lambda r:(r["family"],r["replica"],tuple(r["fee"])),"480 saved fee records")
    A.need(len(values)==480 and set(values)=={(f,i,tuple(fee)) for f in FAMILIES for i in range(32) for fee in FEES},
           "saved_value","complete fee and candidate set")
    plan=protocol["fresh_panel"]
    A.need(plan["checkpoints"]==CHECKPOINTS and plan["threshold"]==3840
           and plan["series_id"]=="hepta.d5-risk-boundary.a77714.20261231"
           and plan["series_round"]==0 and plan["series_error_budget"]==[1,20]
           and plan["round_error_budget"]==[1,40] and plan["candidate_error_budget"]==[1,3840]
           and plan["fee_fractions"]==FEES
           and plan["seed_namespace"]=="hepta.d5.risk-boundary.a77714.r0.fresh96.20261231",
           "statistical_plan","frozen sequential familywise plan")
    A.need(panel["schema"]=="hepta.d5-risk-boundary.fresh-panel.r0" and len(panel["records"])==96
           and panel["candidate_projection_sha256"]==CANDIDATE_PIN[1]
           and panel["saved_conditional_value_sha256"]==VALUE_PIN[1]
           and panel["new_training_fits"]==panel["owner_adoptions"]==panel["full_cost_eligible"]==0,
           "fresh_panel","panel scope and frozen inputs")
    record_map=index_rows(panel["records"],lambda r:(r["candidate"]["family"],r["candidate"]["replica"]),"fresh result identities")
    expected_keys={(r["family"],r["replica"]) for r in candidates["records"]}
    A.need(set(record_map)==expected_keys,"fresh_panel","all frozen candidates evaluated")
    all_labels,all_samples=set(),set()
    total_samples=total_calls=0
    reviewed=[];dag_counts=Counter()
    catalog=candidates["catalog"]
    for candidate in candidates["records"]:
        family,replica=candidate["family"],candidate["replica"]
        label=family+"_"+str(replica)
        A.current="fresh:"+label
        r=record_map[(family,replica)]
        a,c=candidate["alternate_word"],candidate["shrink_word"]
        d=boundary(c)
        base="samples/"+label+"/"
        intent=strict_json(primary.read(base+"VALIDATION_INTENT.json"))
        stored=strict_json(primary.read(base+"VALIDATION_RESULT.json"))
        A.need(stored==r and r["candidate"]==candidate,"fresh_panel","per-stream and panel records agree")
        all_samples.update((base+"VALIDATION_INTENT.json",base+"VALIDATION_RESULT.json"))
        seed_text="\0".join((plan["seed_namespace"],CANDIDATE_PIN[1],family,str(replica)))
        seed_bytes=hashlib.sha256(seed_text.encode("ascii")).digest()
        seed=int.from_bytes(seed_bytes,"big")
        k={"quarter":1,"half":2,"three_quarters":3}[family]
        masses=[(4-k)*u+k*v for u,v in catalog]
        denominator=4*D5
        A.need(sum(masses)==denominator and all(x>0 for x in masses),"saved_rng_replay","exact sampling law")
        rng=random.Random(seed)
        A.need(intent["candidate"]==candidate and intent["boundary_word"]==d
               and intent["candidate_source_sha256"]==CANDIDATE_PIN[1]
               and intent["seed_text"]==seed_text and intent["seed_sha256"]==seed_bytes.hex()
               and intent["seed_integer_decimal"]==str(seed)
               and intent["rng"]=="random.Random / MT19937"
               and intent["rng_state_before"]==state_as_json(rng)
               and intent["law_masses_over_4D"]==masses and intent["denominator"]==denominator
               and intent["checkpoints"]==CHECKPOINTS
               and intent["first_crossing_stops_actual_sampling"] is True
               and intent["no_old_validation_counts"] is True
               and intent["native_gate_called_yet"] is False
               and intent["python_implementation"]=="CPython" and type(intent["python_version"]) is str,
               "saved_rng_replay","complete original pre-sampling intent")
        A.need(r["risk_boundary_word"]==d and r["old_validation_used"] is False
               and r["new_fit"] is False and r["owner_adoptions"]==0
               and r["known_law_used_for_gate_or_candidate"] is False
               and type(r["accepted"]) is bool and r["no_update"] is (c==BASE),
               "fresh_panel","scoped risk record")
        domain=[Q//4,d] if c<BASE else ([d,3*Q//4] if c>BASE else [Q//4,3*Q//4])
        A.need(r["risk_domain_words"]==domain and r["known_law_risk_domain_covered"] is (domain[0]<=k*Q//4<=domain[1]),
               "fresh_panel","known finite law diagnostic only")
        prefixes=r["prefixes"]
        A.need(type(prefixes) is list and len(prefixes)<=7 and
               [p["n"] for p in prefixes]==CHECKPOINTS[:len(prefixes)],"fresh_panel","fixed inspected prefixes")
        if c==BASE:
            A.need(prefixes==[] and r["accepted"] is False,"fresh_panel","NoUpdate draws and calls zero")
        else:
            A.need(len(prefixes)>0,"fresh_panel","nontrivial candidate has a stream")
        counts=[0]*32;begin=0;accepted=False;last_got=None;prefix_reviews=[]
        bitcount=denominator.bit_length()
        for ordinal,prefix in enumerate(prefixes):
            end=prefix["n"]
            A.need(type(end) is int and end>begin,"saved_rng_replay","integer increasing prefix")
            path=base+"prefix_"+str(end)+".bin"
            data=primary.read(path)
            A.need(len(data)==16+5*(end-begin) and data[:16]==struct.pack("<8sII",b"D5RKSMP0",begin,end),
                   "saved_rng_replay","complete chunk header and length")
            A.need(prefix["sample_chunk"]=={"bytes":len(data),"sha256":digest(data)},
                   "saved_rng_replay","original chunk identity")
            all_samples.add(path)
            for saved_rank,saved_word in struct.iter_unpack("<IB",data[16:]):
                # Replay only the already recorded stream. Use getrandbits rejection
                # and a linear inverse CDF, not the producer's randrange/bisect.
                rank=rng.getrandbits(bitcount)
                while rank>=denominator:
                    rank=rng.getrandbits(bitcount)
                residual=rank
                word=0
                while residual>=masses[word]:
                    residual-=masses[word];word+=1
                A.need(saved_rank==rank and saved_word==word,"saved_rng_replay","every recorded rank and word")
                counts[word]+=1
            A.need(prefix["counts"]==counts and sum(counts)==end,"saved_rng_replay","all exact prefix counts")
            gate_label="fresh_"+label+"_"+str(end)
            A.need(prefix["gate"]==positives[gate_label],"fresh_panel","actual native record reused verbatim")
            rows=[(u,v,n) for (u,v),n in zip(catalog,counts)]
            got=check_positive(primary,gate_label,positives[gate_label],expected_packet=encode_packet(rows,a))
            A.need(got["no_update"] is False,"fresh_panel","each fresh gate is nontrivial")
            accepted=got["accepted"]
            A.need(not accepted or ordinal==len(prefixes)-1,"sequential_stopping","stop actual stream at first crossing")
            all_labels.add(gate_label)
            for name in ("nodes","divisions","multiplications"):
                dag_counts[name]+=got[name]
            prefix_reviews.append({"n":end,"id":gate_label,"accepted":accepted,
                                   "input_sha256":got["input_sha256"],
                                   "output_sha256":got["output_sha256"],"work_sha256":got["work_sha256"],
                                   "nodes":got["nodes"]})
            last_got=got;begin=end
        A.need((not prefixes or accepted or begin==NMAX) and r["accepted"] is accepted
               and r["sample_count"]==begin and type(r["sample_count"]) is int
               and r["first_crossing_n"]==(begin if accepted else None)
               and r["rng_state_after"]==state_as_json(rng),"sequential_stopping","exact final state and no hidden continuation")
        exact=exact_gate_implication(last_got) if last_got is not None else {"no_gate":True}
        expected_fees=[]
        for fee in FEES:
            old=values[(family,replica,tuple(fee))]
            lower,upper=int(old["minimum_lower_q128"]),int(old["minimum_upper_q128"])
            A.need(old["candidate_word"]==c and old["boundary_word"]==d
                   and old["hypothetical_domain_words"]==domain and lower<=upper
                   and old["nonfee_costs_measured"] is False,
                   "saved_value","same policy and conditional domain")
            expected_fees.append({"fee":fee,"risk_domain_words":domain,
                "conditional_lower_q128":str(lower),"conditional_upper_q128":str(upper),
                "strictly_positive_fee_only_lower":lower>0,
                "new_risk_gate_and_positive_fee_only_lower":accepted and lower>0,
                "additional_cost_must_be_strictly_below_q128":str(lower),
                "nonfee_costs_measured":False,"owner_adoption_eligible":False,
                "refusal":"missing_complete_cost_mapping_and_original_owner_evidence"})
        A.need(r["fees"]==expected_fees,"saved_value","all fee signs and missing costs retained")
        for key in ("sampling_wall_seconds","sampling_cpu_seconds","record_wall_seconds"):
            bounded_time(r[key],key)
        total_samples+=begin;total_calls+=len(prefixes)
        reviewed.append({"family":family,"replica":replica,"alternate_word":a,"shrink_word":c,
                         "risk_boundary_word":d,"accepted":accepted,"samples":begin,
                         "risk_domain_contains_known_law":r["known_law_risk_domain_covered"],
                         "first_crossing_n":r["first_crossing_n"],"prefixes":prefix_reviews,
                         "exact_final_product":exact,"fees":expected_fees})
    A.need({n for n in primary.namelist() if n.startswith("samples/") }==all_samples,
           "archive","exact original sample namespace")
    summaries=[]
    for family in FAMILIES:
        rs=[r for r in reviewed if r["family"]==family]
        summaries.append({"family":family,"candidates":len(rs),"accepted":sum(r["accepted"] for r in rs),
            "wrong_domain_acceptances":sum(r["accepted"] and not r["risk_domain_contains_known_law"] for r in rs),
            "new_validation_episodes":sum(r["samples"] for r in rs),
            "first_crossings":[r["first_crossing_n"] for r in rs],
            "joint_fee_only_acceptances":[{"fee":fee,"count":sum(f["new_risk_gate_and_positive_fee_only_lower"]
                  for r in rs for f in r["fees"] if f["fee"]==fee)} for fee in FEES]})
    A.need(panel["summary"]==summaries and panel["new_validation_episodes"]==total_samples<=96*NMAX
           and panel["new_native_validation_calls"]==total_calls<=672,
           "fresh_panel","whole actual panel totals without outcome selection")
    bounded_time(panel["elapsed_seconds"],"panel elapsed")
    return {"records":reviewed,"summary":summaries,"samples":total_samples,"calls":total_calls,
            "labels":all_labels,"sample_names":all_samples,"dag_totals":dict(dag_counts)}


def original_guards(risk_zip, binding, build, artifact):
    """Audit original saved guard records; never inspect the current runtime.

    Dependencies supplied by the enclosing reader: A.need, A.pin, digest,
    strict_json, json, math, and PurePosixPath.  risk_zip is the already pinned,
    CRC/index-checked outer ZipFile.  binding and build are strict-decoded
    original JSON objects; artifact is the original selector.so bytes.
    The caller must separately authenticate the outer binding and build record,
    driver results, native buffers, and authoritative process/provider terminal.
    This fragment is new recovery code, not a recovered old-reader byte identity.
    """
    category = "original_saved_guards"

    def need(ok, label):
        A.need(ok, category, label)

    def same(left, right):
        if type(left) is not type(right):
            return False
        if type(left) is dict:
            return (set(left) == set(right)
                    and all(same(left[key], right[key]) for key in left))
        if type(left) is list:
            return (len(left) == len(right)
                    and all(same(a, b) for a, b in zip(left, right)))
        return left == right

    def equal(left, right, label):
        need(same(left, right), label)

    def integer(value, low, high, label):
        need(type(value) is int and low <= value <= high, label)
        return value

    def absolute(value, label):
        need(type(value) is str and "\x00" not in value
             and not value.endswith(" (deleted)"), label + " string")
        p = PurePosixPath(value)
        need(p.is_absolute() and p.as_posix() == value and p.anchor == "/"
             and not any(part in ("", ".", "..") for part in p.parts[1:]),
             label + " normalized absolute path")
        return value

    def relative(value, label):
        need(type(value) is str and "\x00" not in value, label + " string")
        p = PurePosixPath(value)
        need(not p.is_absolute() and p.as_posix() == value and bool(p.parts)
             and not any(part in ("", ".", "..") for part in p.parts),
             label + " normalized relative path")
        return value

    def identity(row, label, maximum=64 * 1024**2):
        need(type(row) is dict, label + " identity object")
        n = integer(row.get("bytes"), 0, maximum, label + " exact byte count")
        h = row.get("sha256")
        need(type(h) is str and len(h) == 64
             and all(c in "0123456789abcdef" for c in h), label + " SHA256")
        return n, h

    names = risk_zip.namelist()
    need(len(names) == len(set(names)), "outer archive unique names")
    name_set = set(names)

    def saved(name, maximum=2 * 1024**2):
        relative(name, "saved member")
        need(name in name_set, "required saved record " + name)
        info = risk_zip.getinfo(name)
        need(not info.is_dir() and 0 <= info.file_size <= maximum,
             "bounded saved record " + name)
        raw = risk_zip.read(name)
        need(len(raw) == info.file_size, "complete saved record " + name)
        return raw

    def saved_json(name, maximum=2 * 1024**2):
        value = strict_json(saved(name, maximum))
        need(type(value) is dict, "saved JSON object " + name)
        return value

    binding_name = "EXECUTION_BINDING_R0.private.json"
    binding_raw = saved("inputs/" + binding_name)
    equal(strict_json(binding_raw), binding, "passed binding equals original bytes")
    need(binding.get("schema") == "risk-boundary.execution-binding.r0",
         "original binding schema")
    payloads = binding.get("files")
    need(type(payloads) is dict and len(payloads) == 20,
         "twenty original execution payloads")
    expected_input_names = {"inputs/" + name for name in payloads}
    expected_input_names.add("inputs/" + binding_name)
    need({name for name in names if name.startswith("inputs/")}
         == expected_input_names, "closed twenty-one-member saved input namespace")
    actual_payloads = {}
    for name, pin in payloads.items():
        relative(name, "execution payload")
        need(type(pin) is dict and set(pin) == {"bytes", "sha256"},
             "execution payload identity fields")
        raw = saved("inputs/" + name)
        A.pin(raw, identity(pin, name, 2 * 1024**2), "original payload " + name)
        actual_payloads[name] = {"bytes": len(raw), "sha256": digest(raw)}
    equal(actual_payloads, payloads, "whole original execution payload identities")

    entry = saved_json("ENTRY_INTENT.private.json")
    need(entry.get("schema") == "hepta.risk-boundary.bootstrap.r0",
         "original entry schema")
    need(entry.get("binding_sha256") == digest(binding_raw), "entry binding SHA")
    materialized = dict(actual_payloads)
    materialized[binding_name] = {"bytes": len(binding_raw), "sha256": digest(binding_raw)}
    equal(entry.get("materialized_files"), materialized, "entry full materialized inputs")
    equal(entry.get("automatic_retries"), 0, "entry no retry")
    equal(entry.get("candidate_executions_before_outer"), 0, "entry zero candidate calls")

    intent = saved_json("custody/CHILD_INTENT.private.json")
    root = absolute(intent.get("cwd"), "original child cwd")
    input_root = root + "/inputs"
    argv = intent.get("argv")
    need(type(argv) is list and len(argv) == 13, "complete original child argv")
    equal(argv[:12], ["/usr/bin/python3", "-I", "-S", "-B", "-X",
                     "pycache_prefix=" + root + "/empty_bytecode",
                     input_root + "/GUARDED_QUALIFICATION_R0.py", "--root", root,
                     "--binding-sha256", digest(binding_raw), "--parent-pid"],
          "isolated child argv and exact binding")
    need(type(argv[12]) is str and argv[12].isascii() and argv[12].isdecimal()
         and str(int(argv[12])) == argv[12] and int(argv[12]) > 0,
         "original parent PID argument")
    equal(intent.get("env"), binding.get("child_environment"), "complete child environment")
    for key, expected in (("start_new_session", True),
                          ("original_leader_held_until_group_observation", True),
                          ("child_seconds", 325), ("automatic_retries", 0),
                          ("descendant_escape_isolation_qualified", False)):
        equal(intent.get(key), expected, "original child intent " + key)
    outer_intent = saved_json("custody/OUTER_INTENT.private.json")
    need(outer_intent.get("binding_sha256") == digest(binding_raw), "outer binding SHA")
    equal(outer_intent.get("input_files"), payloads, "outer full input identities")
    equal(outer_intent.get("source_protocol"), binding.get("source_protocol"),
          "outer source protocol identity")

    compiler_raw = saved("inputs/COMPILER_SOURCE_INVENTORY.json")
    compiler_manifest = strict_json(compiler_raw)
    need(type(compiler_manifest) is dict
         and set(compiler_manifest) == {"commit", "files", "total_bytes"},
         "compiler manifest exact fields")
    compiler_binding = binding.get("compiler")
    need(type(compiler_binding) is dict, "compiler binding object")
    compiler_root = absolute(compiler_binding.get("path"), "prepared compiler root")
    need(compiler_root != root and not compiler_root.startswith(root + "/"),
         "compiler distinct from the new attempt")
    need(compiler_manifest["commit"] == compiler_binding.get("commit")
         == "dc7c2d68440cc030426054e19665b6f20a85290a", "original compiler commit")
    need(digest(compiler_raw) == compiler_binding.get("inventory_sha256")
         == "dc4acae04d2af74499192c661918873467ba9d72b0b39e83f58d196e81031954",
         "whole original compiler inventory SHA")
    compiler_rows = compiler_manifest["files"]
    need(type(compiler_rows) is list and len(compiler_rows) == 3546,
         "compiler 3546 original inventory rows")
    compiler_names = []
    compiler_bytes = 0
    for row in compiler_rows:
        need(type(row) is dict and set(row) == {"path", "bytes", "sha256"},
             "compiler row exact fields")
        name = relative(row["path"], "compiler row")
        need(PurePosixPath(name).parts[0] != ".git", "compiler inventory excludes Git metadata")
        n, _ = identity(row, "compiler row", 8 * 1024**2)
        compiler_names.append(name)
        compiler_bytes += n
    need(compiler_names == sorted(set(compiler_names), key=PurePosixPath), "compiler rows ordered and unique")
    equal(compiler_manifest["total_bytes"], 97229285, "compiler manifest total bytes")
    need(compiler_bytes == 97229285, "compiler inventory recomputed byte sum")
    rebuilt = (json.dumps(compiler_manifest, sort_keys=True, indent=2, allow_nan=False)
               + "\n").encode()
    need(rebuilt == compiler_raw, "whole compiler inventory canonical bytes")
    compiler_summary = {"commit": compiler_manifest["commit"], "files": 3546,
                        "bytes": compiler_bytes, "inventory_sha256": digest(compiler_raw)}
    equal(compiler_binding.get("files"), 3546, "bound compiler count")
    equal(compiler_binding.get("bytes"), compiler_bytes, "bound compiler bytes")

    env = saved_json("inputs/ENVIRONMENT_OBSERVATION.json")
    helper = saved_json("inputs/HELPER_STARTUP_OBSERVATION.json")
    cache = saved_json("inputs/BYTECODE_OBSERVATION.json")
    env_binding = binding.get("environment")
    need(type(env_binding) is dict, "frozen environment binding")
    equal(cache.get("preparation_pins"), {
        name: payloads[name] for name in ("ENVIRONMENT_OBSERVATION.json",
                                         "HELPER_STARTUP_OBSERVATION.json")},
          "original bytecode observation parents")
    for obj, keys in ((env, ("candidate_imports", "native_calls", "official_HIA_imports",
                            "official_compile_calls", "selector_executions")),
                      (helper, ("candidate_imports", "compiler_calls", "native_calls",
                                "official_HIA_imports"))):
        for key in keys:
            equal(obj.get(key), 0, "preparation zero execution " + key)
    need(type(env.get("python")) is dict and type(env.get("platform")) is dict,
         "original Python and platform observations")
    equal(helper.get("python_version"), env["python"].get("version"), "helper Python version")
    equal(cache.get("python_version"), env["python"].get("version"), "cache Python version")
    equal(cache.get("cache_tag"), env["python"].get("cache_tag"), "cache Python tag")
    equal(helper.get("flags"), {"dont_write_bytecode": True, "ignore_environment": 1,
                                "no_site": 0, "no_user_site": 1}, "original helper flags")
    equal(env["python"].get("flags"),
          {"dont_write_bytecode": True, "isolated": 1, "no_site": 1},
          "original isolated preparation flags")

    # Only frozen observations supply approvals.  No local resolve(), stat(),
    # import, dlopen, procfs read or compiler call occurs in this saved reader.
    approved = {}
    aliases = {}

    def approve(row, label, *, resolve_from=None):
        n, h = identity(row, label)
        logical = absolute(row.get("path"), label + " path")
        resolved = row.get("resolved", resolve_from if resolve_from is not None else logical)
        resolved = absolute(resolved, label + " resolved")
        if logical in aliases:
            need(aliases[logical] == resolved, label + " consistent frozen alias")
        aliases[logical] = resolved
        if resolved in approved:
            need(approved[resolved] == (n, h), label + " no conflicting identity")
        approved[resolved] = (n, h)
        return resolved

    stdlib = env.get("complete_stdlib_py_and_extension_inventory")
    need(type(stdlib) is list and len(stdlib) == 650, "650 original stdlib inventory rows")
    stdlib_paths = set()
    stdlib_resolved = set()
    roots = env.get("stdlib_roots")
    need(type(roots) is list and len(roots) > 0, "frozen stdlib roots")
    for path in roots:
        absolute(path, "stdlib root")
    for row in stdlib:
        need(type(row) is dict and set(row) == {"path", "resolved", "bytes", "sha256"},
             "stdlib row exact fields")
        path = row["path"]
        resolved = approve(row, "stdlib")
        need(path not in stdlib_paths and resolved not in stdlib_resolved,
             "stdlib unique logical/resolved names")
        stdlib_paths.add(path)
        stdlib_resolved.add(resolved)
        need(any(path.startswith(directory + "/") for directory in roots),
             "stdlib row within observed logical roots")
        parts = PurePosixPath(path).parts
        need(not any(part in ("site-packages", "dist-packages", "__pycache__") for part in parts)
             and (path.endswith(".py") or ".so" in parts[-1]), "stdlib inventory scan domain")
    equal(env_binding.get("stdlib_files"), 650, "bound complete stdlib count")
    for label, rows, count in (("mapped preparation", env.get("mapped_binary_files"), 20),
                               ("linker dependency", env.get("linker_dependencies"), 9),
                               ("helper loaded", helper.get("loaded_runtime_files"), 57),
                               ("helper mapped", helper.get("mapped_binary_files"), 14),
                               ("system pth", helper.get("site_pth_files"), 1)):
        need(type(rows) is list and len(rows) == count, label + " original count")
        seen = set()
        for row in rows:
            need(type(row) is dict, label + " row object")
            key = row.get("module") if label == "helper loaded" else row.get("path")
            need(type(key) is str and key and key not in seen,
                 label + " unique module names or mapped paths")
            seen.add(key)
            approve(row, label, resolve_from=aliases.get(row.get("path")))
    for field, count in (("mapped_files", 20), ("linker_dependency_files", 9),
                         ("helper_loaded_files", 57), ("helper_site_pth_files", 1)):
        equal(env_binding.get(field), count, "bound environment count " + field)
    python_pin = identity(env["python"].get("executable"), "original Python executable")
    python_path = absolute(env["python"]["executable"].get("resolved"), "resolved Python executable")
    need(approved.get(python_path) == python_pin, "original executable is an approved mapped identity")
    need(identity(helper.get("python_executable"), "helper executable") == python_pin,
         "helper uses the same original executable bytes")

    caches = cache.get("cache_candidates")
    path_archives = cache.get("python_path_archives")
    need(type(caches) is list and len(caches) == 603
         and type(path_archives) is list and len(path_archives) == 1,
         "original cache and path-archive candidate counts")
    present_count = present_bytes = 0
    cache_paths = set()
    for row in caches + path_archives:
        need(type(row) is dict and type(row.get("exists")) is bool, "typed cache presence")
        path = absolute(row.get("path"), "cache candidate")
        need(path not in cache_paths, "unique cache candidate path")
        cache_paths.add(path)
        if row["exists"]:
            need(set(row) == {"path", "resolved", "exists", "bytes", "sha256"},
                 "present cache exact fields")
            approve(row, "present frozen cache")
            present_count += 1
            present_bytes += row["bytes"]
        else:
            need(set(row) == {"path", "exists"}, "absent cache has no fabricated identity")
    equal(present_count, 588, "original present cache count")
    equal(present_bytes, 11537729, "original present cache bytes")
    for obj in (cache,):
        equal(obj.get("present_cache_count"), present_count, "cache recorded present count")
        equal(obj.get("present_cache_bytes"), present_bytes, "cache recorded present bytes")
    equal(env_binding.get("cache_candidates"), 603, "bound cache candidate count")
    equal(env_binding.get("existing_cache_files"), present_count, "bound present cache count")
    equal(env_binding.get("existing_cache_bytes"), present_bytes, "bound present cache bytes")
    for row in compiler_rows:
        path = compiler_root + "/" + row["path"]
        approve({"path": path, "resolved": path, "bytes": row["bytes"],
                 "sha256": row["sha256"]}, "original compiler source")
    for name, row in payloads.items():
        path = input_root + "/" + name
        approve({"path": path, "resolved": path, **row}, "original execution source")

    need(type(build) is dict and type(artifact) is bytes and len(artifact) <= 16 * 1024**2,
         "original build object and bounded artifact bytes")
    equal(build.get("artifact_bytes"), len(artifact), "build artifact size")
    need(build.get("artifact_sha256") == digest(artifact), "build artifact exact SHA")
    artifact_path = root + "/attempt/evidence/selector.so"
    need(artifact_path not in approved, "new selector is absent from original approvals")
    artifact_pin = (len(artifact), digest(artifact))

    phases = []
    for label, after in (("INPUT_ENVIRONMENT_BEFORE", False),
                         ("INPUT_ENVIRONMENT_AFTER", True)):
        observation = saved_json("custody/" + label + ".private.json")
        need(set(observation) == {"phase", "payloads", "compiler", "environment", "elapsed_seconds"},
             label + " exact saved guard fields")
        equal(observation.get("phase"), label, label + " original phase")
        equal(observation.get("payloads"), actual_payloads, label + " all twenty payloads")
        equal(observation.get("compiler"), compiler_summary, label + " whole compiler guard summary")
        elapsed = observation.get("elapsed_seconds")
        need(type(elapsed) in (int, float) and math.isfinite(elapsed) and 0 <= elapsed < 325,
             label + " bounded recorded elapsed")
        runtime = observation.get("environment")
        need(type(runtime) is dict and set(runtime) == {
            "python", "platform", "affinity", "stdlib_files", "cache_candidates",
            "existing_cache_files", "original_helper_flags", "loaded_files", "mapped_files",
            "native_artifact", "empty_driver_bytecode_prefix"}, label + " environment fields")
        for key in ("python", "platform", "affinity"):
            equal(runtime.get(key), env.get(key), label + " original " + key)
        for key, expected in (("stdlib_files", 650), ("cache_candidates", 603),
                              ("existing_cache_files", 588), ("empty_driver_bytecode_prefix", True)):
            equal(runtime.get(key), expected, label + " " + key)
        equal(runtime.get("original_helper_flags"), helper["flags"], label + " original helper flags")
        allowed = dict(approved)
        if after:
            art = runtime.get("native_artifact")
            need(type(art) is dict and set(art) == {"path", "resolved", "bytes", "sha256"},
                 "after original native artifact identity fields")
            equal(art.get("path"), artifact_path, "after exact original artifact path")
            equal(art.get("resolved"), artifact_path, "after exact original resolved artifact")
            need(identity(art, "after native artifact", 16 * 1024**2) == artifact_pin,
                 "after original artifact bytes equal saved selector")
            allowed[artifact_path] = artifact_pin
        else:
            need(runtime.get("native_artifact") is None, "before has no native artifact")
        loaded = runtime.get("loaded_files")
        mapped = runtime.get("mapped_files")
        need(type(loaded) is list and 0 < len(loaded) <= 512
             and type(mapped) is list and 0 < len(mapped) <= 128, label + " runtime observation bounds")
        modules = set()
        mappings = set()
        for kind, rows in (("loaded", loaded), ("mapped", mapped)):
            for row in rows:
                fields = {"path", "resolved", "bytes", "sha256"}
                if kind == "loaded":
                    fields.add("module")
                need(type(row) is dict and set(row) == fields, label + " " + kind + " fields")
                absolute(row["path"], label + " " + kind + " path")
                resolved = absolute(row["resolved"], label + " " + kind + " resolved")
                pin = identity(row, label + " " + kind)
                need(resolved in allowed and allowed[resolved] == pin,
                     label + " " + kind + " approved exact bytes")
                if row["path"] in aliases:
                    need(aliases[row["path"]] == resolved, label + " frozen runtime alias")
                if kind == "loaded":
                    module = row["module"]
                    need(type(module) is str and module and module != "__main__"
                         and module not in modules, label + " unique original module names")
                    modules.add(module)
                else:
                    need(resolved not in mappings, label + " deduplicated original mappings")
                    mappings.add(resolved)
        need(python_path in mappings, label + " original Python executable observed mapped")
        phases.append({"phase": label, "loaded_files": len(loaded), "mapped_files": len(mapped),
                       "selector_observed_mapped": artifact_path in mappings,
                       "original_observation_sha256": digest(saved("custody/" + label + ".private.json"))})

    launcher = saved_json("custody/GUARDED_LAUNCHER_RESULT.json")
    need(launcher.get("schema") == "risk-boundary.guarded-launcher.r0", "original launcher schema")
    equal(launcher.get("driver_error"), None, "original driver error absent")
    equal(launcher.get("after_guard_error"), None, "original final guard error absent")
    equal(launcher.get("candidate_driver_executions"), 1, "original one driver execution")
    equal(launcher.get("success_pending_outer"), True, "original guarded child success only")
    for key in ("wall_through_after_guard_seconds", "process_cpu_seconds_cumulative",
                "children_cpu_seconds_cumulative"):
        value = launcher.get(key)
        need(type(value) in (int, float) and math.isfinite(value) and value >= 0,
             "finite original launcher " + key)
    need(launcher["wall_through_after_guard_seconds"] < 325, "original guarded child wall bound")
    need("custody/GUARDED_LAUNCHER_FAILURE.json" not in name_set,
         "no original guarded launcher failure record")

    return {"schema": "risk-boundary.saved-original-guards-recovery.r0",
            "input_payloads": 20, "input_files_including_binding": 21,
            "compiler_files": 3546, "compiler_source_bytes_listed": compiler_bytes,
            "compiler_inventory_sha256": digest(compiler_raw), "stdlib_files": 650,
            "cache_candidates": 603, "present_cache_files": present_count,
            "present_cache_bytes": present_bytes, "phases": phases,
            "artifact_bytes": len(artifact), "artifact_sha256": digest(artifact),
            "same_original_payload_and_compiler_guard_summaries": True,
            "only_original_selector_added_to_after_approvals": True,
            "verification_scope": "Saved manifests, archived source bytes and recorded guard observations only; no live filesystem or environment revalidation.",
            "separate_authoritative_terminal_and_native_buffer_checks_required": True,
            "new_candidate_imports": 0, "new_candidate_executions": 0,
            "new_environment_probes": 0, "new_native_calls": 0}


def audit_all(risk_bytes,outer_bytes,old_frozen_bytes,control_bytes):
    """Check the original artifact, never import or execute its candidate code."""
    A.current="original controls and archives"
    controls=controls_review(control_bytes,risk_bytes,outer_bytes)
    A.need(len(risk_bytes)<=31*MIB,"archive","provider risk ZIP bound")
    risk,_=archive(risk_bytes,"OUTER_MEMBERS.json",35,96*MIB)
    outer=strict_json(outer_bytes)
    A.need(outer["schema"]=="risk-boundary.authoritative-outer.r0"
           and outer["exit_code_candidate"]==0 and outer["failure"] is None
           and outer["cancel_signal"] is None and outer["cleanup"] is None
           and outer["original_leader_reaped"] is True and outer["automatic_retries"]==0,
           "terminal","original outer completed without failure")
    child=outer["child"]
    A.need(child["returncode"]==0 and child["leader_reaped"] is True
           and child["original_group_observed_empty"] is True,
           "terminal","original owned leader reaped and group observed empty")
    A.need(outer["archive"]=={"bytes":len(risk_bytes),"sha256":digest(risk_bytes),
           "members":35,"format":"ZIP_DEFLATED","primary_original_bytes_unchanged":True},
           "terminal","full outer artifact identity")
    phase=strict_json(risk.read("custody/OUTER_PHASE_TERMINAL.private.json"))
    A.need(phase["pre_custody_exit_code"]==0 and phase["failure"] is None
           and phase["cancel_signal"] is None and phase["cleanup"] is None
           and phase["original_leader_reaped"] is True and phase["child"]==child
           and phase["qualification"]==outer["qualification"],
           "terminal","original pre-custody record agrees")
    terminal=strict_json(risk.read("original/TERMINAL.json"))
    A.need(risk.read("custody/CHILD.stderr")==b""
           and strict_json(risk.read("custody/CHILD.stdout"))==terminal,
           "terminal","complete original child logs")
    inner_bytes=risk.read("original/CLOSED_RAW.zip")
    primary_id=terminal["archive"]
    A.pin(inner_bytes,(primary_id["bytes"],primary_id["sha256"]),"original complete primary")
    A.need(len(inner_bytes)<=32*MIB and type(primary_id["members"]) is int
           and 1<=primary_id["members"]<=6501,"archive","primary fixed capacity")
    primary,_=archive(inner_bytes,"CLOSED_MEMBER_INDEX.json",primary_id["members"],66*MIB)
    for info in primary.infolist():
        A.need(info.file_size<=16*MIB,"archive","single original primary member bound")
    A.need(not any("FAILURE" in name for name in risk.namelist()+primary.namelist()),
           "terminal","complete artifacts have no failure files")
    protocol_raw=risk.read("inputs/PROTOCOL_R0.json")
    A.pin(protocol_raw,PROTOCOL_PIN,"frozen scientific protocol")
    protocol=strict_json(protocol_raw)
    binding_raw=risk.read("inputs/EXECUTION_BINDING_R0.private.json")
    A.need(digest(binding_raw)==BINDING_SHA,"source_identity","unchanged original execution binding")
    binding=strict_json(binding_raw)
    A.need(binding["schema"]=="risk-boundary.execution-binding.r0"
           and len(binding["files"])==20
           and binding["source_protocol"]=={"bytes":len(protocol_raw),"sha256":digest(protocol_raw)},
           "source_identity","closed binding and original source protocol")
    expected_input_names={"inputs/"+n for n in binding["files"]}|{"inputs/EXECUTION_BINDING_R0.private.json"}
    A.need({n for n in risk.namelist() if n.startswith("inputs/") }==expected_input_names,
           "source_identity","complete twenty-one input namespace")
    for name,pin in binding["files"].items():
        A.pin(risk.read("inputs/"+name),(pin["bytes"],pin["sha256"]),name)
    A.need(len(protocol["inputs"])==13,"source_identity","thirteen scientific input files")
    for name,pin in protocol["inputs"].items():
        A.need(binding["files"]["source/"+name]==pin,"source_identity","scientific input "+name)
    bootstrap=strict_json(risk.read("ENTRY_INTENT.private.json"))
    A.need(bootstrap["binding_sha256"]==BINDING_SHA
           and bootstrap["candidate_executions_before_outer"]==0 and bootstrap["automatic_retries"]==0
           and bootstrap["materialized_files"]=={**binding["files"],
               "EXECUTION_BINDING_R0.private.json":{"bytes":len(binding_raw),"sha256":digest(binding_raw)}},
           "source_identity","original materialization includes exact unchanged binding")
    result=strict_json(primary.read("RESULT.json"))
    native=strict_json(primary.read("NATIVE_RESULT.json"))
    refs=strict_json(primary.read("REFERENCE_RESULT.json"))
    panel=strict_json(primary.read("FRESH_PANEL_RESULT.json"))
    A.need(result["status"]==terminal["status"]=="passed_pending_outer"
           and result["schema"]=="hepta.risk-boundary.qualification-result.r0",
           "terminal","saved inner states are not substituted for process exits")
    A.need(result["inputs_before"]==result["inputs_after"]==protocol["inputs"],
           "source_identity","all thirteen before/after scientific sources")
    for counter in (result["compiler_method_observations"],native["compiler_method_observations"],
                    outer["qualification"]["compiler_method_observations"]):
        A.need(counter==METHODS,"compiler_counters","exact observed official entry/return counters")
    A.need(result["reference_counts"]==refs["counts"]==protocol["expected_reference_counts"]
           ==outer["qualification"]["reference_counts"],"record_identity","whole fixed reference counts")
    attempt=strict_json(primary.read("ATTEMPT.json"))
    A.need(attempt=={"protocol_sha256":digest(protocol_raw),"automatic_retry":False,
           "new_observations_before_attempt":0,"training_fits":0,"owner_adoptions":0},
           "attempt","original pre-execution intent")
    build=strict_json(primary.read("BUILD_RECEIPT.private.json"))
    machine=strict_json(primary.read("MACHINE_ABI_BEFORE_CHECK.json"))
    image=primary.read("selector.so");obj=primary.read("MACHINE_OBJECT.o")
    for data in (image,obj):
        A.need(len(data)>64 and data[:6]==b"\x7fELF\x02\x01"
               and struct.unpack_from("<H",data,18)[0]==62,
               "compiled_identity","saved ELF64 little-endian x86-64")
    A.need(build["artifact_sha256"]==native["artifact_sha256"]==digest(image)
           and build["artifact_bytes"]==len(image)
           and build["object_sha256"]==machine["object_sha256"]==digest(obj)
           and machine["object_bytes"]==len(obj),"compiled_identity","whole original ELF identities")
    for metadata in (build,machine):
        A.need(metadata["exports"]==EXPORTS and metadata["foreign_buffer_exports"]==[["f0",WORK_N]]
               and metadata["profile"]=="hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1",
               "compiled_identity","eight exports and common extent 46144")
    A.need(machine["type"]=="HIAProgramMachine" and build["ok"] is True
           and build["status"]=="native_emitted_not_executed"
           and build["claims"]["native_execution_qualified"] is False,
           "compiled_identity","original compile-only receipt scope")
    commands=strict_json(primary.read("LINK_COMMANDS.private.json"))
    A.need(len(commands)==2 and all(x["status"]=="completed" and x["returncode"]==0
           and x.get("process_guard",{}).get("profile")=="linux-pdeathsig-sigkill-exec-v1" for x in commands)
           and commands[0]["argv"][1:]==["--version"],"compiler_counters","two saved original linker commands")
    core=strict_json(primary.read("CANONICAL_CORE.json"))
    A.need(core["schema"]=="hepta.hia.program.v9" and core["module"]=="hazard_risk_boundary_r0"
           and [f["name"] for f in core["functions"]]==protocol["hia_functions"]
           and sum(len(f["blocks"]) for f in core["functions"])==122
           and sum(len(b["ops"])+1 for f in core["functions"] for b in f["blocks"])==1048,
           "canonical_core","original fifteen-function fixed graph")
    guards=original_guards(risk,binding,build,image)
    positives=index_rows(native["positive"],lambda r:r["id"],"all original positives")
    negatives=index_rows(native["negative"],lambda r:r["id"],"all original refusals")
    references=index_rows(refs["cases"],lambda r:r["id"],"all original fixed references")
    fixed=deterministic_inputs()
    A.need(set(references)==set(fixed) and set(fixed)<=set(positives),"deterministic","all sixty-two fixed cases")
    fixed_records=[];dag=Counter();exact_fixtures=0
    for label,packet in fixed.items():
        A.current="deterministic "+label
        got=check_positive(primary,label,positives[label],references[label],packet)
        row={k:v for k,v in got.items() if k!="rows"};row["id"]=label
        if label.startswith("threshold_"):
            row["exact_gate"]=exact_gate_implication(got);exact_fixtures+=1
        fixed_records.append(row)
        for key in ("nodes","divisions","multiplications"):dag[key]+=got[key]
        dag["NoUpdate"]+=int(got["no_update"])
    A.need(exact_fixtures==3,"deterministic","all three exact crossing fixtures")
    refused_inputs=refusal_inputs()
    A.need(set(negatives)==set(refused_inputs)|{"actual_alias"},"refusal","all thirty-five refusals")
    refused=[]
    for label,nat in negatives.items():
        A.current="refusal "+label
        packet,_,_,intent=call_capture(primary,label,nat,False)
        expected=(next(iter(fixed.values())),OUTPUT_N,WORK_N) if label=="actual_alias" else refused_inputs[label]
        A.need((packet,intent["output_bytes"],intent["work_bytes"])==expected,
               "refusal","exact malformed input and lengths")
        refused.append({"id":label,"abi_status":nat["abi_status"],"core_result":nat["core_result"],
                        "input_sha256":digest(packet),"full_source_output_work_unchanged":True})
    candidates=candidate_projection(risk.read("inputs/source/FROZEN_CANDIDATES_R0.json"),old_frozen_bytes)
    fresh=review_panel(primary,panel,positives,candidates,
                       risk.read("inputs/source/Q16_VALUE_DIAGNOSTIC_R1_RESULT.json"),protocol)
    A.need(set(positives)==set(fixed)|fresh["labels"] and not set(fixed)&fresh["labels"],
           "record_identity","fixed and every actual fresh call exactly once")
    ncalls=fresh["calls"];total=97+ncalls
    counts={"native_entered":total,"native_returned":total}
    for counter in (result["native_counts"],terminal["native_counts"],native["native_calls"],
                    outer["qualification"]["native_counts"]):
        A.need(counter==counts,"native_counts","all layers agree with actual saved calls")
    A.need(result["native_positive"]==len(positives)==62+ncalls
           and result["native_refusals"]==len(negatives)==35
           and native["compared_bytes_per_positive"]==OUTPUT_N+WORK_N,
           "native_counts","actual complete buffer comparisons")
    for summary in (result,native,outer["qualification"]):
        A.need(summary["fresh_native_calls"]==ncalls and summary["fresh_episodes"]==fresh["samples"],
               "fresh_panel","all original aggregate counts")
    A.need(result["fresh_panel_summary"]==native["fresh_panel_summary"]==fresh["summary"],
           "fresh_panel","whole family outcomes without selecting favorable records")
    labels=set(positives)|{"reject_"+k for k in negatives}
    callnames={"calls/"+label+"/"+name for label in labels for name in
               ("input.bin","CALL_INTENT.json","source_after.bin","output_after.bin","work_after.bin","CALL_RETURN.json")}
    fixed_names={"ATTEMPT.json","REFERENCE_RESULT.json","CANONICAL_CORE.json","CORE_RECEIPT.json",
                 "MACHINE_ABI_BEFORE_CHECK.json","MACHINE_OBJECT.o","BUILD_RECEIPT.private.json",
                 "LINK_COMMANDS.private.json","selector.so","FRESH_PANEL_RESULT.json",
                 "NATIVE_RESULT.json","RESULT.json","CLOSED_MEMBER_INDEX.json"}
    A.need(set(primary.namelist())==callnames|fresh["sample_names"]|fixed_names,
           "archive","every original primary byte belongs to the closed declared namespaces")
    dag.update(fresh["dag_totals"])
    A.current="completed whole saved original"
    return {"schema":"hepta.risk-boundary.saved-independent-review.recovery-r2",
        "status":"passed_saved_byte_review","scope":SCOPE,
        "scientific_protocol":{"bytes":len(protocol_raw),"sha256":digest(protocol_raw)},
        "original_controls_verified":controls,"original_saved_guards_verified":guards,
        "original_call_counts":{"deterministic_positive":62,"fresh_positive":ncalls,"refusals":35,"total":total},
        "original_compiler_counters":METHODS,"archive_members":{"outer":35,"primary":primary_id["members"]},
        "all_complete_call_buffers_verified":total,"positive_complete_payload_bytes_verified":len(positives)*(OUTPUT_N+WORK_N),
        "original_fresh_validation_episodes":fresh["samples"],"original_fresh_validation_streams":96,
        "independently_recomputed_final_exact_products":192,"independently_recomputed_fixture_exact_products":6,
        "dag_totals":dict(dag),"families":fresh["summary"],"fixed":fixed_records,"refusals":refused,
        "fresh_records":fresh["records"],"owner_adoptions":0,"complete_cost_eligible":0,
        "new_reader_experimental_samples":0,"reader_candidate_imports":0,"reader_native_calls":0,
        "original_saved_outer":{"child_returncode":0,"leader_reaped":True,"group_observed_empty":True,
            "wall_through_archive_readback_seconds":outer["wall_through_archive_readback_seconds"],
            "child_elapsed_seconds":child["elapsed_seconds"],
            "parent_CPU_seconds_cumulative":outer["parent_CPU_seconds_cumulative"],
            "children_CPU_seconds_cumulative":outer["children_CPU_seconds_cumulative"]},
        "limitations":["Original saved bytes and exact arithmetic are checked; no universal Core-to-machine proof.",
            "PRNG replay checks the actual predeclared finite simulation, and does not prove an IID source.",
            "The e-process risk bound requires the frozen candidate and correctly specified conditional IID law.",
            "Fee-only conditional gain does not include complete compute, communication, storage or execution costs.",
            "This distinct recovery reader is not claimed byte-identical to the missing earlier complete reader."]}


def json_bytes(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def write_new(path,data):
    A.need(len(data)<=8*MIB,"reader_output","bounded complete output")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    A.need(path.read_bytes()==data,"reader_output","complete output readback")


def main():
    global A
    parser=argparse.ArgumentParser()
    parser.add_argument("--input-manifest",required=True)
    parser.add_argument("--out",required=True)
    args=parser.parse_args()
    A=Audit();start=time.monotonic();cpu=time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(180,190))
    resource.setrlimit(resource.RLIMIT_AS,(1024*MIB,1024*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16*MIB,16*MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def expired(signum,frame):
        raise TimeoutError("independent saved review wall limit")
    signal.signal(signal.SIGALRM,expired);signal.alarm(240)
    out=Path(args.out)
    A.need(out.is_absolute() and not out.exists(),"reader_output","new absolute output directory")
    out.mkdir(mode=0o700)
    source_path=Path(__file__).absolute();source=source_path.read_bytes()
    source_pin=(len(source),digest(source))
    _,source_stat=read_pinned(source_path,source_pin)
    source_id={"bytes":len(source),"sha256":digest(source)}
    try:
        manifest_path=Path(args.input_manifest)
        A.need(manifest_path.is_absolute(),"input_file","absolute manifest")
        st=manifest_path.lstat()
        A.need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=16384,
               "input_file","bounded ordinary manifest")
        initial=manifest_path.read_bytes();manifest_pin=(len(initial),digest(initial))
        manifest_raw,manifest_stat=read_pinned(manifest_path,manifest_pin)
        manifest=strict_json(manifest_raw)
        A.need(set(manifest)=={"schema","files"}
               and manifest["schema"]=="hepta.risk-boundary.saved-review-inputs.r0",
               "input_manifest","fixed input manifest schema")
        pins=manifest["files"]
        caps={"risk_archive":31*MIB,"risk_outer":MIB,"old_frozen":OLD_FROZEN_PIN[0],"controls":MIB}
        A.need(set(pins)==set(caps),"input_manifest","exact four independent input files")
        paths={}
        for key,row in pins.items():
            A.need(set(row)=={"path","bytes","sha256"} and type(row["bytes"]) is int
                   and 0<row["bytes"]<=caps[key] and type(row["sha256"]) is str
                   and len(row["sha256"])==64 and all(c in "0123456789abcdef" for c in row["sha256"]),
                   "input_manifest","bounded explicit identity "+key)
            path=Path(row["path"])
            A.need(path.is_absolute() and path!=source_path and path!=manifest_path
                   and out not in path.parents,"input_manifest","independent absolute input "+key)
            paths[key]=path
        A.need(len(set(paths.values()))==4,"input_manifest","distinct inputs")
        A.need((pins["old_frozen"]["bytes"],pins["old_frozen"]["sha256"])==OLD_FROZEN_PIN,
               "input_manifest","frozen earlier learning projection exact original")
        write_new(out/"INTENT.private.json",json_bytes({
            "schema":"hepta.risk-boundary.saved-review-intent.recovery-r2",
            "reader_source":source_id,"inputs":pins,"manifest_sha256":digest(manifest_raw),
            "budgets":{"CPU_soft_hard":[180,190],"wall_seconds":240,"address_space_bytes":1024*MIB},
            "python":sys.version,"scope":SCOPE,"outcome_acceptance_count_requirement":None,
            "candidate_imports":0,"new_experimental_samples":0,"compiler_calls":0,"native_calls":0,
            "recovery":{"earlier_complete_reader_recorded_bytes":60871,
                "earlier_complete_reader_recorded_sha256":"f097e2c6aba26c40a1d44e0e78194485c212c2c3900f7571edf975bc499f0929",
                "earlier_complete_reader_full_bytes_recovered":False,
                "retained_prefix_bytes":37328,
                "retained_prefix_sha256":"f36b14ee74a81461b9d91702388d40acb5346b611777d83af976faad4d22556e",
                "distinct_recovery_reader":True}}))
        loaded={};before={}
        for key,path in paths.items():
            loaded[key],before[key]=read_pinned(path,(pins[key]["bytes"],pins[key]["sha256"]))
        report=audit_all(loaded["risk_archive"],loaded["risk_outer"],loaded["old_frozen"],loaded["controls"])
        for key,path in paths.items():
            data,after=read_pinned(path,(pins[key]["bytes"],pins[key]["sha256"]))
            A.need(data==loaded[key] and after==before[key],"input_file","unchanged complete original "+key)
        checked,after=read_pinned(manifest_path,manifest_pin)
        A.need(checked==manifest_raw and after==manifest_stat,"input_file","manifest unchanged")
        checked,after=read_pinned(source_path,source_pin)
        A.need(checked==source and after==source_stat,"source_identity","full independent reader unchanged")
        report["reader_source"]=source_id
        report["original_input_identities"]={k:{"bytes":r["bytes"],"sha256":r["sha256"]} for k,r in pins.items()}
        report["checks"]={"total":sum(A.counts.values()),"categories":dict(A.counts),"failed":0}
        report["reader_resources_before_result"]={"wall_seconds":time.monotonic()-start,
            "process_CPU_seconds":time.process_time()-cpu,"max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        data=json_bytes(report);write_new(out/"RESULT.json",data)
        rows=[{"path":p.name,"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())}
              for p in sorted(out.iterdir()) if p.is_file()]
        write_new(out/"CLOSED.json",json_bytes({"schema":"hepta.risk-boundary.saved-review-closure.recovery-r2",
            "status":"saved_review_complete_pending_outer","files":rows,"reader_source":source_id,
            "all_input_and_source_bytes_unchanged":True}))
        fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        A.need(time.monotonic()-start<240,"reader_time","complete output within frozen wall")
        signal.alarm(0)
        print(json.dumps({"status":"passed","result_bytes":len(data),"result_sha256":digest(data),
              "checks":report["checks"],"families":report["families"],"dag_totals":report["dag_totals"],
              "calls":report["original_call_counts"],"samples":report["original_fresh_validation_episodes"]},sort_keys=True))
        return 0
    except BaseException as exc:
        failure={"status":"failed","error_type":type(exc).__name__,"error":str(exc),
                 "current":A.current,"checks":dict(A.counts),"scope":SCOPE,
                 "wall_seconds":time.monotonic()-start,"CPU_seconds":time.process_time()-cpu}
        try:write_new(out/"FAILURE.json",json_bytes(failure))
        except BaseException:pass
        traceback.print_exc()
        return 1


if __name__=="__main__":
    raise SystemExit(main())


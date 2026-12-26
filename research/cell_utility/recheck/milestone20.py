"""Independent checks on publication 20. No live model inputs or upstream imports."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from struct import pack,unpack
import subprocess
import sys

from .milestone19 import HEAD as PREV,ROOT,need

HEAD = "e0f15093e1411aae4421ff3db32a60bd2f550029"
MANIFEST = "MILESTONE_20_PUBLICATION.json"


def pin(b):
    return dict(bytes=len(b),sha256=sha256(b).hexdigest())


def limbs(x):
    value = x*(1<<2148)
    need(value.denominator==1 and 0<=value<1<<4224)
    raw = int(value).to_bytes(528,"little")
    return b"".join(raw[i:i+4]+bytes(4) for i in range(0,len(raw),4))


def distance(body,sizes):
    if sizes!=[56,3168,8]:
        return 3,None,None
    values = unpack("<7d",body)
    if not all(map(isfinite,values)):
        return 1,None,None
    if body[-1]&128:
        return 4,None,None
    a,b,c,d,e,f,r = map(F,values)
    delta = (a-b)**2+(c-d)**2+(e-f)**2
    neg = 2*(max(a*b,0)+max(c*d,0)+max(e*f,0))
    return 0,int(delta<=r*r),limbs(delta)+limbs(F(neg))+limbs(r*r)


def numerical(cases,report):
    totals = Counter()
    checks = Counter()
    accepted = 0
    for row in cases:
        sizes = row["initial_buffer_lengths"]
        body,out = (bytes.fromhex(row[k+"_hex"]) for k in ("input","output"))
        status,inside,memory = distance(body,sizes)
        need(len(body)==sizes[0] and len(out)==sizes[2])
        need(row["expected_status"]==status and row["expected_inside"]==inside)
        obs = row["expected_observation"]
        need(obs["status"]=="returned" and obs["values"]==[status])
        for i,buf in enumerate((body,memory,out)):
            rec = obs["buffers"][i]
            need(rec["argument"]==i and rec["byte_length"]==sizes[i])
            if buf is not None:
                need(sha256(buf).hexdigest()==rec["sha256"])
        if status==0:
            need(out==pack("<Q",inside))
            accepted += inside
        totals[str(status)] += 1
        for method,d in row["saved_observation_comparison"].items():
            need(d["same_status_values_and_all_buffers"])
            checks[method] += 1
    need(report["status_counts"]==totals and report["passed"] and report["decision"] is None)
    need(len(cases)==32 and checks==dict.fromkeys(
        ("baseline_native","baseline_vm","candidate_native","candidate_vm"),32))
    need(report["legal_ball_relation_counts"]==dict(inside_or_equal=accepted,outside=totals["0"]-accepted))
    return dict(status=totals,inside=accepted,workspace_recomputed=totals["0"],report_comparisons=checks)


def capture(data):
    c = data["counts"]
    z = data["capture"]
    seq = [c["positive_rows_tick_"+str(i)] for i in range(7)]
    n = sum(seq)
    need(z["positive_rows_by_tick"]==seq and z["rows"]==n==c["capture_rows_verified"])
    need(n==c["capture_row_requests"]==c["positive_physical_support_rows"])
    need(c["worlds_completed"]==seq[0]==128 and data["TEST_reads"]==0)
    need(z["all_four_parent_words_verified"] and not z["candidate_or_full_Actor_qualification"])
    need(z["parent4"]["bytes"]==z["U4"]["bytes"]==32*n)
    return dict(registered_rows=n,by_tick=seq,bytes_per_vector_block=n*32,raw_rows_replayed=0)


def run(root):
    def git(*cmd):
        return subprocess.check_output(["git","--no-lazy-fetch","-C",str(root),*cmd])
    paths = set(git("diff","--no-renames","--name-only",PREV,HEAD).decode().splitlines())
    oid = {}
    for line in git("ls-tree","-r",HEAD,"--",ROOT).decode().splitlines():
        row,path = line.split("\t",1)
        if path in paths:
            oid[path[len(ROOT):]] = row.split()[-1]
    manifest = json.loads(git("cat-file","blob",oid[MANIFEST]))
    files = manifest["files"]
    need(len(paths)==len(oid)==len(files)+1 and {r["path"] for r in files}==set(oid)-{MANIFEST})
    need(not manifest["checkpoint_or_individual_TRAIN_arrays_included"])
    raw = {}
    for item in files:
        k = item["path"]
        need(oid[k]==item["git_blob"])
        blob = git("cat-file","blob",oid[k])
        need(pin(blob)=={q:item[q] for q in ("bytes","sha256")})
        raw[k] = blob
    def get(k):
        return json.loads(raw[k])
    tiny = {}
    for name in ("e6_rank_lock_qualification_v1","e6_bias_threshold_inverse_v1"):
        prefix = name+"/tiny_q1/"
        r = get(prefix+"RESULT.json")
        need(r["details"]==pin(raw[prefix+"DETAILS.json"]) and r["status"]=="PASS")
        need(r["source_before_after_equal"] and r["summary"]["passed"])
        need(not any(r[k] for k in ("TEST_queries","TRAIN_queries","actual_rows_read","parameter_writes")))
        tiny[name] = r["summary"]["api_requests"]
    u = get("e6_head_u4_capture_v1/PUBLIC_RESULT.json")
    need(u["decision"] is None and not u["production_eligible"])
    p = "native_bias3_distance_v1/"
    h = numerical(get(p+"SAVED_CASE_RESULTS.json")["cases"],get(p+"PUBLIC_RESULT.json"))
    return dict(previous=PREV,main=HEAD,manifest=oid[MANIFEST],delta_paths=len(paths),verified=len(files),
                bytes=sum(map(len,raw.values())),display_paths=sum(bool(f["path_projection"]) for f in files),
                capture=capture(u["actual_data_result"]),distance=h,tiny=tiny,adoptions=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))

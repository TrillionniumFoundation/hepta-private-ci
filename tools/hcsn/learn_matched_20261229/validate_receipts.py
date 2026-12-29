"""Re-read eight receipts and, optionally, independently score the private sealed stream."""
from collections import defaultdict
from datetime import datetime
from fractions import Fraction
from hashlib import sha1, sha256
from pathlib import Path
import argparse
import csv
import json
import math
import struct

N, T, END = 628, 4032, 19731
LEADS = (1, 6, 24)
ANCHORS = tuple(range(31, N, 32))
ARMS = ("cheap", "last", "chunk", "continuous")
METHODS = ("last_value mean144 day week fourweek level own shared ar var leader fast "
           "equal frozen misroute opposite hedge analytic diag native old frames combined "
           "hidden_cheap hidden_last hidden_chunk hidden_continuous cheap last chunk continuous "
           "same_reset mix_cheap mix_last mix_chunk mix_continuous").split()
GROUPS = {
    "credit": ("analytic", "equal frozen misroute opposite hedge diag fast".split()),
    "physical": ("continuous", "cheap last chunk same_reset analytic old frames combined".split()),
    "same_hidden": ("hidden_continuous", "hidden_cheap hidden_last hidden_chunk".split()),
    "mixtures": ("mix_continuous", "mix_cheap mix_last mix_chunk analytic old frames combined".split()),
    "experts": ("mix_continuous", METHODS[:12]),
}
FILES = "ISSUED RESULT VM CROSS ACCOUNT CAPACITY GUARD SECOND".split()
EPS = 1e-10
PLAN = "16c25bda5a7e960b87e9e90fad9c044d76e75f8d51c2ec936dff8b9f2fac5642"
SOURCES = "bd5efce739de13f2774aa54afb79eb325cf63221755c8b2f16b7bb9f41237fe6"
GUARD = "961cebb992e7411c18269ed51a879ba1db292c055138528caaa7b0b8ee8d9959"


def require(test, label):
    if not test:
        raise ValueError(label)


def unpack(obj):
    require(len(dict(obj)) == len(obj), "duplicate key")
    return dict(obj)


def sha(data):
    return sha256(data).hexdigest()


def read(path):
    require(path.is_file() and not path.is_symlink(), "file")
    return path.read_bytes()


def near(actual, expected, limit=2e-12):
    require(math.isfinite(actual) and abs(actual - expected) < limit, "reduction")
    return abs(actual - expected)


def vec(a, b, limit=2e-12):
    return max(near(x, y, limit) for x, y in zip(a, b, strict=True))


def avg(v):
    return math.fsum(v) / len(v)


def clip(x):
    return min(15/16, max(1/16, x))


def grid_case():
    # The twelfth pair from the original deterministic binary32 control.
    a, x = 0.28707846999168396, 0.08682643622159958
    s = 1 << 27
    i, j = round(s*a), round(s*x)
    require(i/s == a and j/s == x, "grid input")
    truth = max(j*j-i*i, (s-j)**2-(s-i)**2)
    p, q = map(Fraction.from_float, (a, x))
    exact = max((q-p)*(q+p), (p-q)*(2-p-q)) * s*s
    old = round(max(x*x-a*a, (1-x)**2-(1-a)**2) * s*s)
    require(exact == truth == old+1 and truth == 5866007863497297, "grid witness")
    return dict(index_zero_based=11, integer=truth, binary64_reference=old,
                difference=1/(s*s), allowed_numerator=1 << 34, old_test_passed=False)


def ownership(repo, bundle):
    tool = repo/"tools/hcsn/learn_matched_20261229"
    gtool = repo/"tools/hcsn/learn_anchor_guard_20261229"
    docs = repo/"research/hcsn_learn_matched_20261229"
    gdocs = repo/"research/hcsn_learn_anchor_guard_20261229"
    data = {name:read(bundle/(name+".json")) for name in FILES}
    v = {k:json.loads(raw, object_pairs_hook=unpack) for k, raw in data.items()}
    ids = {k:sha(raw) for k, raw in data.items()}
    issued, result, vm, cross, account, cap, guard, again = (v[k] for k in FILES)
    require(sha(read(docs/"PLAN.md")) == PLAN == issued["plan"] == result["plan"], "plan")
    require(sha(read(docs/"SOURCES.json")) == SOURCES == issued["sources"], "mirrors")
    require(sha(read(gdocs/"PLAN.md")) == GUARD == guard["plan"], "post hoc plan")
    for d in (vm, account, cap, guard, again):
        require(d["receipt"] == ids["ISSUED"], "receipt chain")
    require(result["issued"] == cross["issued"] == ids["ISSUED"] and
            cross["scores"] == account["results"] == ids["RESULT"], "score chain")
    expect = {"vm_matched.py":vm["source"], "second_matched.py":again["program"],
              "candidate.cpp":cross["candidates"]["source"], "scalar.cpp":cross["coefficients"]["source"]}
    require(set(issued["implementation"]) == {"controller.py","matched.py","energy.py","words.cpp"},
            "issuer files")
    expect.update(issued["implementation"])
    for k, digest in expect.items():
        require(sha(read(tool/k)) == digest, "implementation")
    require(sha(read(gtool/"anchor_guard.py")) == guard["program"] and
            again["program"] == guard["common_input_source"], "guard code")
    require(issued["steps"] == N and issued["frames"] == 96084 and issued["dispatches"] == 3*N
            and issued["full_passes"] == again["full_passes"] == 2*N, "backbone counts")
    require(issued["supervised"] == [609]*3 and not issued["production"] and not issued["online"],
            "update scope")
    require(issued["model"] == again["model"] and issued["model"]["parameters"] == 100824092
            and issued["model"]["tensors"] == 208, "model")
    require(issued["materialized_bytes"] == 4*N*12*1025
            and issued["native"]["pack_calls"] == N*12*1025, "word counts")
    require(issued["methods"] == result["methods"] == METHODS and tuple(issued["arms"]) == ARMS
            and tuple(issued["leads"]) == tuple(result["leads"]) == LEADS, "axes")
    require(len(issued["receipt"]["seals"]) == N and issued["receipt"]["count"] == END
            and issued["receipt"]["remain"] == 4, "receipt length")
    require(again["checked_full_hashes"] == len(issued["digest"]) == 12
            and again["verified"] == guard["source_replay"]
            == {k:z for k,z in issued["digest"].items() if k != "native"}, "common replay")
    require(again["restorable"] == len(ANCHORS)
            and again["anchor_reads"] == issued["retention"]["probes"], "replay anchors")
    counts = vm["evidence"]["counts"]
    require(vm["packed_rows"] == 12*N and vm["vm_pack_calls"] == 12*(N+1)
            and counts["reads"] == 3*N and vm["grid"] == issued["digest"]["word_grid"]
            and counts["writes"] == sum(issued["native"][key]["calls"] for key in ("updates","restore"))
            and vm["all_credit_transitions_in_vm"] and not vm["all_packed_words_in_vm"], "VM coverage")
    require(cross["candidates"]["passed"] and cross["coefficients"]["passed"]
            and cross["coefficients"]["coordinates"] == N*36 and cross["coefficients"]["scores"] == 108
            and cross["candidates"]["values"] == N*30 and cross["coefficients"]["score_gap"] < EPS,
            "C++ receipts")
    bound = cap["limits"]
    require(cap["reported_gram"] == issued["gram"] < float(bound["gram_entry_bound"])
            and cap["conditional_on_gram_bound"] and bound["nominal_tunable_directions"] == 35
            and bound["supervised_max"] == 609 and float(bound["weight_l2"]) < 0.47, "capacity")
    return v, ids


def summary(res):
    table = res["scores"]
    wins, gates = {}, {}
    need_names = {k for k in METHODS}
    require(set(table) == need_names, "methods")
    for s in table.values():
        near(avg(s["leads"]), s["mean"])
        vec([(64*x+564*y)/N for x,y in zip(s["early"],s["late"])],s["leads"])
    for group, (main, controls) in GROUPS.items():
        wins[group] = []
        require(set(res["comparisons"][group]) == set(controls), "comparison set")
        for other in controls:
            d = [x-y for x,y in zip(table[other]["leads"],table[main]["leads"], strict=True)]
            row = res["comparisons"][group][other]
            vec(d,row["leads"])
            near(avg(d),row["mean"])
            ok = min(*d,avg(d)) > EPS
            require(row["passed"] is ok, "comparison sign")
            if ok:
                wins[group].append(other)
        gates[group] = len(wins[group]) == len(controls)
    ret = res["retention"]
    require(tuple(ret["positions"]) == ANCHORS and ret["pairs"] == sum(N-1-k for k in ANCHORS)
            == 5852 and ret["comparisons"] == 70224, "anchor scope")
    for arm in ARMS:
        q = ret["branches"][arm]
        require(q["average_retained"] is (max(q["all_after"]+q["final"]) <= EPS)
                and q["pointwise_retained"] is (max(q["worst"]) <= EPS)
                and all((a>EPS)==(b>0) for a,b in zip(q["worst"],q["regressions"])), "retention gate")
    gates["rollback"] = ret["restored"]
    gates["matched_correction"] = gates["physical"] and gates["same_hidden"]
    gates["average_retention"] = ret["branches"]["continuous"]["average_retained"]
    gates["full"] = all(gates.values())
    gates["pointwise_retention"] = ret["branches"]["continuous"]["pointwise_retained"]
    require(gates == res["passed"], "joint decision")
    return dict(passed=gates, wins=wins, comparisons=sum(len(v[1]) for v in GROUPS.values()))


def controls(guard, res):
    require(guard["post_hoc"] and not guard["changes_eligibility"]
            and guard["no_new_supervised_update"], "scope")
    policies = {}
    for name, v in guard["policies"].items():
        bound = 2**-20 if name == "project_bounded" else 0.0
        require(v["allowed"] == bound and v["observed_max_worst_case_extra"] <= bound
                and v["proposals"] == N*12 and v["comparisons"] == 70224 and v["pairs"] == 5852
                and v["actual_writes_bytes"] == v["extra_pack_calls"]*4, "guard budget")
        counts = defaultdict(int)
        for key in ARMS:
            a = v["arms"][key]
            c = a["counts"]
            for j in range(3):
                n = {k:vals[j] for k,vals in c.items()}
                require(all(type(z) is int and z >= 0 for z in n.values()), "count domain")
                require(n["direct"]+n["repair_admitted"]+n["returned"] == N and
                        n["repair_requested"] == n["over_budget"]+n["repair_rejected"]+n["repair_admitted"]
                        and n["repair_requested"] == (0 if name == "incumbent" else N-n["direct"]),
                        "guard decision counts")
                for k,z in n.items():
                    counts[k] += z
                near(a["score"]["leads"][j]-res["scores"][key]["leads"][j],
                     a["loss_minus_original"]["leads"][j])
            for field in ("loss_minus_original","score","revisit_minus_original","revisit_minus_own"):
                near(avg(a[field]["leads"]),a[field]["mean"])
            require(a["worst_own"] <= bound+1e-14, "guard observed")
            if not bound:
                require(a["worst_own"] == 0 and a["revisit_minus_own"]["leads"] == [0,0,0],
                        "exact own anchor")
        c = v["arms"]["continuous"]["counts"]
        policies[name] = dict(counts=dict(counts), fallback_share=counts["returned"]/(12*N),
            continuous_fallback_share=sum(c["returned"])/(3*N),
            continuous_changes=sum(c["changed"]), adjusted_rows_bytes=v["actual_writes_bytes"])
    require(set(policies)=={"project_bounded","project_exact","incumbent"}, "all policies")
    return policies


def sealed(repo, inputs, stream, info):
    meta = json.loads(read(repo/"research/hcsn_learn_matched_20261229/SOURCES.json"))
    pair = []
    for k, ref in enumerate(meta["mirrors"]):
        raw = read(inputs/f"{k}.csv")
        require(len(raw)==ref["bytes"] and sha(raw)==ref["sha256"] and
                sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==ref["sha"], "source bytes")
        pair.append(raw.replace(b"\r", b""))
    require(len(pair)==2 and pair[0]==pair[1], "source identity")
    head, *rows = pair[0].splitlines()
    fields = next(csv.reader([head.decode("utf-8-sig")]))
    require(len(rows)==19735 and fields[0]=="date" and len(fields)==len(set(fields)), "source schema")
    ids = [fields.index(k) for k in info["fields"]]
    labels = []
    clock = None
    for raw in rows[:END]:
        values = next(csv.reader([raw.decode("ascii")], strict=True))
        stamp = datetime.fromisoformat(values[0])
        require(len(values)==len(fields) and all(math.isfinite(float(values[k])) for k in ids),
                "observed fields")
        require(clock is None or (stamp-clock).total_seconds()==600, "clock")
        clock = stamp
        labels.append(float(values[ids[0]]))
    r = info["receipt"]
    raw = read(stream/"sealed.bin")
    require(sha(raw)==r["stream"] and len(raw)==r["bytes"]==N*2912, "sealed stream")
    prefix, chain, target_bytes = sha256(), sha256(), sha256()
    seen = 0
    events = []
    max_scale = max_feature = 0
    for j in range(N):
        n = T + 25*j
        for line in rows[seen:n]:
            prefix.update(line+b"\n")
        seen = n
        frame = raw[j*2912:(j+1)*2912]
        require(struct.unpack_from("<II32s32s",frame)==(j,n,prefix.digest(),chain.digest()), "frame header")
        sig = sha256(frame[:-32]).digest()
        require(sig==frame[-32:] and sig.hex()==r["seals"][j], "frame hash")
        chain.update(sig)
        x = labels[n-T:n]
        center = avg(x)
        scale = math.sqrt(math.fsum((u-center)**2 for u in x)/T+1e-8)
        step = []
        for k,h in enumerate(LEADS):
            row = struct.unpack_from("<117d",frame,72+936*k)
            require(all(math.isfinite(f) for f in row) and all(f==clip(f) for f in row[81:]), "finite")
            max_scale = max(max_scale, vec(row[:2], [center,scale], 1e-9))
            week = avg([x[h-1-1008*i] for i in range(1,5)])
            simple = [x[-1],avg(x[-144:]),x[h-145],x[h-1009],week,week+avg(x[-144:])-center]
            max_feature = max(max_feature,vec(row[2:8],simple,1e-9))
            a = labels[n+h-1]
            target_bytes.update(struct.pack("<d", a))
            u = (a-row[0])/row[1]
            y = 0.5+0.5*u/(1+abs(u))
            p = dict(zip(METHODS,row[81:],strict=True))
            step.append((row,a,y,p))
        events.append(step)
    for line in rows[seen:END]:
        prefix.update(line+b"\n")
    require(prefix.hexdigest()==r["prefix"] and chain.hexdigest()==r["chain"]
            and target_bytes.hexdigest()==info["digest"]["targets"], "closing hashes")
    return events, dict(frames=N, source_mirrors=2, observations=END, labels=N*3,
                         simple_candidate_checks=N*3*6, scale_peak=max_scale, simple_peak=max_feature)


def losses(events, r, account):
    peak = rmse_peak = blend_peak = account_peak = 0
    for idx,name in enumerate(METHODS):
        report = r["scores"][name]
        for k in range(3):
            normalized, inverse, original = [], [], []
            for step in events:
                row, target, y, p = step[k]
                value = p[name]
                normalized.append((value-y)**2)
                offset = 2*value-1
                inverse.append((row[0]+row[1]*offset/(1-abs(offset))-target)**2)
                if idx<10:
                    original.append((row[2+idx]-target)**2)
            for key, part in (("leads",normalized),("early",normalized[:64]),("late",normalized[64:])):
                peak = max(peak,near(avg(part),report[key][k]))
            rmse_peak = max(rmse_peak,near(math.sqrt(avg(inverse)),report["rmse"][k],1e-9))
            if original:
                rmse_peak = max(rmse_peak,near(math.sqrt(avg(original)),report["raw_rmse"][k],1e-9))

    # Rebuild posterior weights without accessing any future labels or anchor feedback.
    parts = {name:defaultdict(list) for name in ARMS[:3]}
    shared = ("analytic","old","frames","combined")
    direction = defaultdict(lambda: [0, 0, 0])
    for k in range(3):
        previous = {s:0. for s in shared+ARMS}
        for j,step in enumerate(events):
            _, _, y, p = step[k]
            m = {s:math.exp(-0.5*a) for s,a in previous.items()}
            total = math.fsum(m[s] for s in shared)
            common = math.fsum(m[s]*p[s] for s in shared)/total
            weights = {s:m[s]/(total+m[s]) for s in ARMS}
            for name in ARMS:
                blend_peak = max(blend_peak,near(common+weights[name]*(p[name]-common),p["mix_"+name]))
            for control in ARMS[:3]:
                a,b = p["continuous"],p[control]
                pi,rho = weights["continuous"],weights[control]
                u,v = p["mix_continuous"],p["mix_"+control]
                l,rh = p["hidden_continuous"],p["hidden_"+control]
                factor = u+v-2*y
                values = dict(mixed_change=(u-y)**2-(v-y)**2,
                              prediction_component=(pi+rho)*(a-b)*factor/2,
                              allocation_component=(pi-rho)*(a+b-2*common)*factor/2,
                              direct_change=(a-y)**2-(b-y)**2,
                              analytical_change=(l-y)**2-(rh-y)**2,
                              primary_numerical_change=(a-y)**2-(l-y)**2,
                              control_numerical_change=(b-y)**2-(rh-y)**2)
                subsets = ("all", "early" if j<64 else "late", "anchor" if j in ANCHORS else "nonanchor")
                for subset in subsets:
                    for key, value in values.items():
                        parts[control][(key,subset,k)].append(value)
            for control in ("analytic","cheap","last","chunk","combined","same_reset"):
                if (p["continuous"]-y)**2 < (p[control]-y)**2:
                    direction[control][k] += 1
            if j not in ANCHORS:
                for key in previous:
                    previous[key] += (p[key]-y)**2
    for name, ledger in parts.items():
        for (term, label, k), values in ledger.items():
            report = account["pairs"][name][term][label]
            account_peak = max(account_peak,near(avg(values),report["leads"][k]))
            near(avg(report["leads"]),report["mean"])
    return dict(normalized_scores=36*3*3, raw_rmse=10*3, inverse_rmse=36*3, score_peak=peak,
                rmse_peak=rmse_peak, mixture_replays=N*12, mixture_peak=blend_peak,
                attribution_groups=sum(len(l) for l in parts.values()), attribution_peak=account_peak,
                posthoc_strict_wins_per_lead=dict(direction))


FLOAT = struct.Struct("<f")


def f32(v):
    return FLOAT.unpack(FLOAT.pack(v))[0]


def pair_sum(values):
    # Pairwise float32 reduction with eight accumulators in 128-element leaves.
    if len(values) > 128:
        n = len(values)//2
        return f32(pair_sum(values[:n])+pair_sum(values[n:]))
    lanes = values[:8]
    for k in range(8,len(values)):
        lanes[k%8] = f32(lanes[k%8]+values[k])
    while len(lanes)>1:
        lanes = [f32(lanes[i]+lanes[i+1]) for i in range(0,len(lanes),2)]
    return lanes[0]


def anchors(stream, events, issued, result):
    evidence = issued["retention"]
    original = {}
    restored = sha256()
    for j in ANCHORS:
        b = read(stream/f"anchor_{j}.bin")
        require(sha(b)==evidence["anchors"][str(j)] and len(b)==98412, "anchor hash")
        hs = struct.unpack_from("<12288f",b)
        ws = struct.unpack_from("<12300f",b,len(hs)*4)
        old = struct.unpack("<15f",b[-60:])
        restored.update(b[-60:])
        for k in range(3):
            for arm in range(5):
                h = (3*(arm if arm<4 else 2)+k)*1024
                w = (3*min(arm,3)+k)*1025
                row = [f32(hs[h+i]*ws[w+i]) for i in range(1024)]
                actual = f32(pair_sum(row)+ws[w+1024])
                require(FLOAT.pack(actual)==FLOAT.pack(old[k*5+arm]) and
                        clip(actual)==events[j][k][3][METHODS[27+arm]], "physical rollback")
        original[j] = [clip(old[5*k+i]) for i in range(4) for k in range(3)]
    require(restored.hexdigest()==evidence["restored"] and evidence["restored_bytes"]==934800,
            "restored hash")
    probes = read(stream/"probes.bin")
    require(len(probes)==5852*48 and sha(probes)==evidence["probes"], "probes")
    delta = [[] for _ in range(12)]
    cursor = 0
    for j in range(N):
        for index in ANCHORS:
            if index>=j:
                break
            for k,current in enumerate(struct.unpack_from("<12f",probes,cursor)):
                y = events[index][k%3][2]
                require(math.isfinite(current),"finite probe")
                delta[k].append((clip(current)-y)**2-(original[index][k]-y)**2)
            cursor += 48
    require(cursor==len(probes), "probe count")
    peak = 0
    for i,name in enumerate(ARMS):
        a = result["retention"]["branches"][name]
        for k in range(3):
            v = delta[3*i+k]
            peak = max(peak,near(avg(v),a["all_after"][k]),
                       near(avg(v[-19:]),a["final"][k]),near(max(v),a["worst"][k]))
            require(sum(x>EPS for x in v)==a["regressions"][k], "regression count")
    return dict(original_rows=228, original_plus_same_reset=285,
                paired_revisits=cursor//48, loss_differences=cursor//4, peak=peak)


def run(repo, bundle, inputs=None, stream=None):
    require((inputs is None)==(stream is None),"both private inputs are required together")
    data, ids = ownership(repo,bundle)
    issued, result, _, _, account, _, guard, _ = (data[k] for k in FILES)
    report = dict(receipts=ids, gates=summary(result), guard_counts=controls(guard,result),
                  exact_grid_witness=grid_case(), private_replay=inputs is not None,
                  reran_backbone=False, reran_guard_solver=False, reran_hia=False)
    if inputs is not None:
        events, source = sealed(repo,inputs,stream,issued)
        report.update(source=source, scores=losses(events,result,account),
                      retention=anchors(stream,events,issued,result))
    return report


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo",type=Path)
    parser.add_argument("bundle",type=Path)
    parser.add_argument("--inputs",type=Path)
    parser.add_argument("--stream",type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.repo,args.bundle,args.inputs,args.stream),
                     indent=2, sort_keys=True, allow_nan=False))

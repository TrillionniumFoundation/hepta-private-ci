"""Independent arithmetic over saved H2 rows only; no reference/model/codec import."""
import os, json, hashlib, collections
from fractions import Fraction as F
PATH = "/tmp/hepta_ndu_20261217/Q1_H2_AFFINE_REFERENCE_RECEIVED.jsonl"
OUT = "/tmp/hepta_ndu_20261217/h2_affine_saved_rows_independent_review_v1"
EXPECTED = "ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225"
Q, DT, W = 1 << 32, F(1,64), (F(-1,8),F(1,8))
COHORTS = ("train_initial","round_01/actual","eval_initial","eval_final")
PROFILES = ((0,F(0)),(0,F(1,4)),(1,F(0)),(1,F(1,4)))
checks = collections.Counter()
def check(ok, label):
    checks[label] += 1
    if not ok:
        raise ValueError("saved-data audit failed: "+label)
def frac(x):
    check(type(x) is list and len(x)==2 and all(type(v) is str for v in x), "fraction_shape")
    n,d = map(int,x)
    check(d>0 and max(abs(n).bit_length(),d.bit_length())<=4096,"finite_fraction")
    return F(n,d)
def bounds(x):
    check(type(x) is list and len(x)==2 and all(type(v) is str for v in x),"bounds_shape")
    lo,hi=map(int,x)
    check(-(1<<63)<=lo<=hi<(1<<63),"Q32_domain")
    return lo,hi
def enc(lo,hi):
    a,b=lo*Q,hi*Q
    return a.numerator//a.denominator, -((-b.numerator)//b.denominator)
def pair(x):
    return [str(x.numerator),str(x.denominator)]
def inside(x,b):
    return F(b[0],Q)<=x<=F(b[1],Q)
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d: raise ValueError("duplicate JSON key")
        d[k]=v
    return d
with open(PATH,"rb") as stream:
    before=os.fstat(stream.fileno())
    raw=stream.read(3<<20)
    after=os.fstat(stream.fileno())
check((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
      (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"input_stable_during_read")
check(len(raw)==2120332 and hashlib.sha256(raw).hexdigest()==EXPECTED,"input_full_identity")
lines=raw.splitlines()
rows=[json.loads(x,object_pairs_hook=unique) for x in lines]
counts=collections.Counter(r["kind"] for r in rows)
check(counts=={"header":1,"tree_input":32,"generation_step":4608,"tree_profile":128,
              "cohort_mean":16,"train_difference_only":4,"final":1},"row_counts")
header=rows[0]
check(header["kind"]=="header" and header["dt_seconds"]==["1","64"] and header["duration_micros"]==15625,"fixed_time")
check(header["profiles"]==[{"beta":b,"kappa":pair(k)} for b,k in PROFILES],"prefixed_four_profiles")
check(header["source_sha256"]=="9fae9667c689a32b95f4e214a6d852480cdb736c6f7624de9579c5ba32ca5e55"
      and header["outer_sha256"]=="c94587908cbfb8714233b185589e0bb9df6120c1d9247196cbbc7ef9e5fdf4e3"
      and header["zip_sha256"]=="d6dc671ca67b6043283f03094c516bbfcbba010c9933e5856b242b2f25b95c87","original_source_input_bindings")
check(header["authority"]=="DENY_ALL" and not header["model_executed"]
      and not header["native_rust_executed"] and not header["payload_codec_rescored"],"declared_scope")
check(sum(W,F(0))/2==0 and sum((w*w for w in W),F(0))/2==DT,"conditional_moments")
steps,trees,means,differences,inputs={},{},{},{},{}
fixture=None
for line_number,r in enumerate(rows,1):
    kind=r["kind"]
    if kind=="generation_step":
        c,t,p,n,a=r["cohort"],r["tree_index"],r["profile"],r["node"],r["action"]
        check(c in COHORTS and 0<=t<8 and 0<=p<4 and 0<=n<9 and 0<=a<4,"step_domain")
        key=(c,t,p,n,a);check(key not in steps,"step_unique")
        beta,kappa=PROFILES[p]
        xi=[frac(x) for x in r["xi"]]
        check(len(xi)==2,"two_conditional_atoms")
        fee=frac(r["right_fee"])
        check(fee==F(5 if n==0 else 4,64),"fee_time_location")
        mean=(xi[0]+xi[1])/2
        z=sum((x*w for x,w in zip(xi,W)),F(0))/(2*DT)
        u=(mean+DT*kappa*z)/(1+beta*DT)
        check(z==4*(xi[1]-xi[0]) and z==frac(r["Z"]),"Z_exact")
        check(u==frac(r["U"]),"U_exact")
        check(all(x==mean+z*w for x,w in zip(xi,W)) and r["exact_remainder_zero"] is True,"true_two_atom_remainder")
        cb=[bounds(x) for x in r["continuation_q32"]]
        check(len(cb)==2 and all(inside(x+fee,b) for x,b in zip(xi,cb)),"continuation_bounds_contain_truth")
        xb=[(F(lo,Q)-fee,F(hi,Q)-fee) for lo,hi in cb]
        tilt=[1+kappa*w for w in W]
        check(min(tilt)>=0 and sum(tilt,F(0))/2==1,"positive_normalized_tilt")
        ub=enc(sum((e*x[0] for e,x in zip(tilt,xb)),F(0))/(2*(1+beta*DT)),
               sum((e*x[1] for e,x in zip(tilt,xb)),F(0))/(2*(1+beta*DT)))
        zb=enc(4*(xb[1][0]-xb[0][1]),4*(xb[1][1]-xb[0][0]))
        check(ub==bounds(r["U_q32"]) and inside(u,ub),"U_outward_exact_and_contains")
        check(zb==bounds(r["Z_q32"]) and inside(z,zb),"Z_outward_exact_and_contains")
        steps[key]=(u,z,ub,zb)
        if key==("train_initial",0,3,1,0):
            fixture={"row":r,"line_number":line_number,"line_sha256":hashlib.sha256(lines[line_number-1]+b"\n").hexdigest(),
                     "mean_net_q32":list(enc((xb[0][0]+xb[1][0])/2,(xb[0][1]+xb[1][1])/2))}
    elif kind=="tree_profile":
        key=(r["cohort"],r["tree_index"],r["profile"]);check(key not in trees,"tree_profile_unique")
        v,b=frac(r["value"]),bounds(r["value_q32"])
        check(inside(v,b),"tree_value_contained")
        if r["profile"]==0:
            check(v==frac(r["original_unquantized_expected_reward"]) and r["zero_profile_exact_check"] is True,"saved_original_ER_equality")
        trees[key]=(v,b,r)
    elif kind=="cohort_mean":
        key=(r["cohort"],r["profile"]);check(key not in means,"mean_unique");means[key]=r
    elif kind=="train_difference_only":
        p=r["profile"];check(p not in differences,"difference_unique");differences[p]=r
    elif kind=="tree_input":
        key=(r["cohort"],r["tree_index"]);check(key not in inputs,"input_unique");inputs[key]=r
check(set(steps)=={(c,t,p,n,a) for c in COHORTS for t in range(8) for p in range(4)
                   for n in range(9) for a in range(4)},"full_step_coverage")
check(set(trees)=={(c,t,p) for c in COHORTS for t in range(8) for p in range(4)},"full_tree_profile_coverage")
check(set(inputs)=={(c,t) for c in COHORTS for t in range(8)},"full_tree_input_coverage")
for (cohort,tree_index,profile),(_,_,r) in trees.items():
    check(r["video_id"]==inputs[cohort,tree_index]["video_id"],"tree_context_identity")
for c in COHORTS:
    for p in range(4):
        r=means[c,p]
        vs=[trees[c,t,p] for t in range(8)]
        v=sum((x[0] for x in vs),F(0))/8
        lo=sum((F(x[1][0],Q) for x in vs),F(0))/8
        hi=sum((F(x[1][1],Q) for x in vs),F(0))/8
        check(r["contexts"]==8 and frac(r["value"])==v,"cohort_mean_exact")
        check(bounds(r["value_q32"])==enc(lo,hi) and inside(v,bounds(r["value_q32"])),"cohort_mean_outward")
expected_diffs=[
 F(-27790018956566429,108083092547174400000),
 F(-422469474152709521,1614040848704471040000),
 F(-142284860918177983,570813832514764800000),
 F(-45063399250940458601,177586525671260160000000)]
for p in range(4):
    old,new=means["train_initial",p],means["round_01/actual",p]
    delta=frac(new["value"])-frac(old["value"])
    low,high=bounds(old["value_q32"]),bounds(new["value_q32"])
    db=(high[0]-low[1],high[1]-low[0])
    r=differences[p]
    check(delta==frac(r["value"])==expected_diffs[p] and delta<0,"train_difference_exact_negative")
    check(bounds(r["value_q32"])==db and db[1]<0 and inside(delta,db),"train_difference_outward_negative")
    check(r["changes_old_acceptance"] is False,"old_acceptance_not_changed")
for t in range(8):
    for p in range(4):
        a,b=trees["eval_initial",t,p],trees["eval_final",t,p]
        check(a[:2]==b[:2],"HOLD_eval_value_and_bounds_equal")
final=rows[-1]
check(final["kind"]=="final" and final["passed"] is True,"saved_final_passed")
check(final["same_checkpoint_eval_equal"] is True,"saved_HOLD_flag")
check(final["output_bytes_before_final"]==len(raw)-len(lines[-1])-1,"prefix_byte_count")
check(raw==b"\n".join(lines)+b"\n","canonical_LF_lines")
check(final["counts_before_final_write"]["steps"]==4608 and final["counts_before_final_write"]["trees"]==32
      and final["counts_before_final_write"]["tree_profiles"]==128,"saved_final_dimensions")
check(final["continuous_model_error"] is None and final["critic_error"] is None
      and final["owner_evidence_error"] is None and final["new_acceptance_decision"] is None,"unknown_errors_remain_unknown")
with open(PATH,"rb") as f:
    check(f.read()==raw,"input_complete_second_read_same")
check(fixture is not None,"fixed_actual_fixture_present")
rust_fixture={
 "status":"proposed_numeric_fixture_not_native_executed",
 "selection":"fixed train_initial tree0 profile3 node1 action0; no best-case or eval selection",
 "source_jsonl_sha256":EXPECTED,"source_line":fixture["line_number"],"source_line_sha256":fixture["line_sha256"],
 "original_tree":inputs["train_initial",0],"rust_core_git":"1504ec8113fdb711c79f2dd6a654448e18d07fd4",
 "duration":{"KnownAtLeftMicros":15625},"beta_q16":65536,"kappa_q16":[16384],
 "running_utility_rate_q32":"0","new_left_fee_measured_q32":"0",
 "atoms":[{"probability_q16":32768,"innovation_q16":[w],
           "continuation_q32":b,"right_fee_measured_q32":str(Q//16)}
          for w,b in zip((-8192,8192),fixture["row"]["continuation_q32"])],
 "expected_value_q32":fixture["row"]["U_q32"],"expected_z_q32":[fixture["row"]["Z_q32"]],
 "expected_mean_net_q32":list(map(str,fixture["mean_net_q32"])),
 "expected_orthogonal_remainders":"contain zero; interval dependencies may widen, do not require exact zero endpoints",
 "expected_authority":"DENY_ALL","continuous_model_error":None,"critic_error":None,"owner_evidence_error":None,
 "identity_setup":"Use legitimate existing test-context helpers, two distinct atom IDs and history hash binding. Digests test arithmetic framing only; do not assert real owner authorization."}
report={
 "schema":"q1.h2.saved-affine.independent-row-review.v1","passed":True,
 "input":{"path":PATH,"bytes":len(raw),"sha256":EXPECTED,"rows":len(rows),
          "stat_strings":[str(x) for x in (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)]},
 "counts":dict(counts),"independent_check_counts":dict(checks),"independent_checks_total":sum(checks.values()),
 "recomputed":{"exact_U":4608,"exact_Z":4608,"U_Q32_outer_bounds":4608,"Z_Q32_outer_bounds":4608,
               "two_atom_zero_true_remainders":4608,"tree_value_enclosures":128,
               "cohort_means":16,"strictly_negative_train_differences":4,"equal_HOLD_eval_profiles":32},
 "profiles":[{"beta":b,"kappa":pair(k)} for b,k in PROFILES],
 "cohort_means":[means[c,p] for c in COHORTS for p in range(4)],
 "train_differences":[differences[p] for p in range(4)],
 "saved_original_ER_checks":32,
 "not_independently_reconstructed":["Full root mixtures from original actor counts and STOP continuations; those are absent from this JSONL.",
 "The full original leaf law and decoded-quality derivation of xi/G; no original 2432 media rescoring.",
 "The reference's reported 891997 checks and 339170 Fraction-result count as computations; preserved as reported only.",
 "Native Rust behavior, kernel/model forward, continuous-model or owner evidence bounds."],
 "reported_reference_counts":final["counts_before_final_write"],
 "candidate_model_codec_reference_or_native_execution":False,"analysis":"Only JSON/hash/Fraction over saved original rows.",
 "fixture_file":"RUST_ACTUAL_FIXTURE_PROPOSAL.json"}
review="# H2 保存行独立算术复核\n\n"
review+="输入为 "+PATH+"，2,120,332 B，SHA256 "+EXPECTED+"。\n\n"
review+="4,790 行结构与32树/128 profile/4,608 generation step覆盖完整。独立Fraction逐行重算全部U和Z，重算正tilt及负W端点翻转后的Q32上下界，均全等且包含真值。\n\n"
review+="128个保存根值均在所存Q32区间内；16个八context均值由保存根值重新组合；四个train差与外包重新相减，真值及区间上界均严格小于零。HOLD eval的32个context/profile值和区间逐项相等。\n\n"
review+="零profile的32个保存根值与该行保存原E[R]相等，但行中没有完整actor counts/STOP续值，因此不冒称本次从原叶law重新展开root。这次也未codec重评分媒体、未运行reference/模型/nativeRust。\n\n"
review+="建议新增一个真正来源于保存行的Rust算术fixture：train_initial/tree0/profile3/node1/action0，beta=1、kappa=1/4、Delta=1/64，两个概率1/2和W=±1/8；直接使用所存continuation区间与right_fee=1/16。具体整数、预期U/Z/mean_net外包见RUST_ACTUAL_FIXTURE_PROPOSAL.json。\n\n"
review+="fixture只验证所声明有限条件law下的算术；identity与Measured标签不自动提供owner/费用真实性。保DENY_ALL和未知误差None，orthogonal_remainder只要求包含0，不误要求依赖区间坍缩为0。未改任何Rust源码或执行新测试。\n"
os.mkdir(OUT,0o700)
outputs={}
for name,body in [("REVIEW.json",json.dumps(report,ensure_ascii=False,indent=2)+"\n"),
                  ("RUST_ACTUAL_FIXTURE_PROPOSAL.json",json.dumps(rust_fixture,ensure_ascii=False,indent=2)+"\n"),
                  ("REVIEW.md",review)]:
    b=body.encode()
    with open(os.path.join(OUT,name),"xb") as f: f.write(b)
    with open(os.path.join(OUT,name),"rb") as f: check(f.read()==b,"review_output_readback")
    outputs[name]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
print(json.dumps({"passed":True,"independent_checks_before_publication":report["independent_checks_total"],
                  "output_directory":OUT,"files":outputs},ensure_ascii=False))

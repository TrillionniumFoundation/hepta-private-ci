"""Independent integer/Fraction verification only; no repository code imports or execution."""
from pathlib import Path
from fractions import Fraction as F
from itertools import combinations, permutations, product
from collections import Counter
import hashlib
import json

ROOT = Path("/workspace/scratch/722d298732ac/.audit_tmp/hamilton_local_hull_peer_v1")
PROOF = Path("/workspace/scratch/722d298732ac/.audit_tmp/hamilton_local_hull_v1/HAMILTON_LOCAL_HULL_ZH.md")
ROOT.mkdir(parents=True, exist_ok=True)
checks = []
counts = Counter()
def check(label, condition, detail=None):
    checks.append({"label":label, "passed":bool(condition), "detail":detail})
    if not condition:
        raise AssertionError(label)
def q(x):
    z = F(x)
    return f"{z.numerator}/{z.denominator}"
def write(name, data):
    raw = (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    (ROOT/name).write_bytes(raw)
    return {"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

raw = PROOF.read_bytes()
proof_identity = {"bytes":len(raw),"lines":raw.count(b"\n"),"sha256":hashlib.sha256(raw).hexdigest(),
                  "git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
check("fixed_proof_identity",proof_identity["git_blob_sha1"]=="36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5",proof_identity)

A=(10,2,2,1,1)
B=(9,4,1,1,1)
VA=sorted(set(permutations(A)))
VB=sorted(set(permutations(B)))
V=VA+VB
tables=[]
for cuts in combinations(range(1,16),4):
    s=(0,)+cuts+(16,)
    tables.append(tuple(s[i+1]-s[i] for i in range(5)))
def in_p(n):
    return sum(n)==16 and all(1<=x<=10 for x in n) and all(2*n[i]+n[j]<=22 for i in range(5) for j in range(5) if i!=j)
P=[n for n in tables if in_p(n)]
outside=[n for n in tables if not in_p(n)]
check("positive_D16_compositions",len(tables)==1365 and len(set(tables))==1365)
check("vertex_permutation_counts",(len(VA),len(VB),len(set(V)))==(30,20,50))
check("polytope_integer_count",len(P)==1320)
check("box_cap9_count",sum(max(n)<=9 for n in tables)==1290)
check("box_cap10_count",sum(max(n)<=10 for n in tables)==1340)
check("all_integer_members_classified",all(in_p(n)==(max(n)<=9 or n in VA) for n in tables))
excluded_types=Counter(tuple(sorted(n,reverse=True)) for n in outside)
check("exact_45_exclusions",excluded_types==Counter({(10,3,1,1,1):20,(11,2,1,1,1):20,(12,1,1,1,1):5}),
      {str(k):v for k,v in sorted(excluded_types.items())})

def bareiss_det(matrix):
    a=[list(row) for row in matrix]
    sign=1; prev=1
    for k in range(len(a)-1):
        pivot=next((r for r in range(k,len(a)) if a[r][k]),None)
        if pivot is None:return 0
        if pivot!=k:a[k],a[pivot]=a[pivot],a[k];sign=-sign
        p=a[k][k]
        for i in range(k+1,len(a)):
            for j in range(k+1,len(a)):
                z=a[i][j]*p-a[i][k]*a[k][j]
                assert z%prev==0
                a[i][j]=z//prev
        for i in range(k+1,len(a)):a[i][k]=0
        prev=p
    return sign*a[-1][-1]

def active_certificate(n):
    rows=[]
    for i in range(5):
        if n[i] in (1,10):
            r=[0]*5;r[i]=1
            rows.append((("lower" if n[i]==1 else "upper",i),r))
    for i in range(5):
        for j in range(5):
            if i!=j and 2*n[i]+n[j]==22:
                r=[0]*5;r[i]=2;r[j]=1
                rows.append((("pair",i,j),r))
    for combo in combinations(rows,4):
        matrix=[[1]*5]+[z[1] for z in combo]
        det=bareiss_det(matrix)
        if det:return {"active_labels":[z[0] for z in combo],"matrix":matrix,"det":det}
    raise AssertionError("not an exposed rank-four point")

# Assignment verifier: explicitly supplied extra recipients; no Hamilton allocator is called.
def assignment_witness(weights, n, extras):
    S=sum(weights); quotas=[F(11*v,S) for v in weights]
    floors=[x.numerator//x.denominator for x in quotas]
    remainders=[quotas[i]-floors[i] for i in range(5)]
    good=(len(extras)==11-sum(floors)
          and tuple(1+floors[i]+int(i in extras) for i in range(5))==tuple(n)
          and all(remainders[i]>remainders[j] or (remainders[i]==remainders[j] and i<j)
                  for i in extras for j in range(5) if j not in extras))
    assert good
    return {"weights":weights,"quota":[q(x) for x in quotas],"floors":floors,
            "remainders":[q(x) for x in remainders],"extras":sorted(extras),
            "counts":n,"ratio":q(F(max(weights),min(weights)))}

H=1<<23
EXP_INF=0x7f800000
U32_MAX=(1<<32)-1
def guard_words(words):
    if len(words)!=5 or any(type(w) is not int or not 0<w<EXP_INF for w in words):
        return False, {"reason":"not five positive finite u32 F32 words"}
    lo=min(words); hi=max(words)
    le=(lo>>23)&255; he=(hi>>23)&255
    lm=(lo&(H-1))|(H if le else 0)
    hm=(hi&(H-1))|(H if he else 0)
    d=max(he,1)-max(le,1)
    assert 0<=d<=253
    if d>=6:return False,{"reason":"effective exponent gap >= 6","d":d}
    left=hm<<d; right=21*lm
    assert 0<left<(1<<29) and 0<right<(1<<29)
    return left<right,{"lo":lo,"hi":hi,"d":d,"M_min":lm,"M_max":hm,"left":left,"right":right}
def exact_value(word):
    # Independent decoder, deliberately uses signed exponents and Fraction rather than guard's effective exponents.
    if type(word) is not int or word<0 or word>U32_MAX:return None
    sign=word>>31; exponent=(word>>23)&255; fraction=word&0x7fffff
    if sign or exponent==255 or (exponent==0 and fraction==0):return None
    if exponent==0:mantissa=fraction; exponent2=-149
    else:mantissa=(1<<23)+fraction; exponent2=exponent-150
    return F(mantissa<<exponent2,1) if exponent2>=0 else F(mantissa,1<<(-exponent2))
def oracle(words):
    if len(words)!=5:return False
    vals=[exact_value(w) for w in words]
    if any(x is None for x in vals):return False
    return max(vals)<21*min(vals)
def small_integer_scaled_word(v, shift=-12):
    k=v.bit_length()-1
    e=k+shift+127
    m=v<<(23-k)
    assert 0<e<255 and H<=m<2*H
    word=(e<<23)|(m-H)
    assert exact_value(word)==F(v,1<<(-shift))
    return word

witnesses={}
for family,weights,counts_template in [("A",(440,28,28,27,27),A),("B",(2223,723,118,118,118),B)]:
    family_counts=set()
    for ws in sorted(set(permutations(weights))):
        if family=="A":
            ns=tuple(10 if x==440 else 2 if x==28 else 1 for x in ws)
            extras={i for i,x in enumerate(ws) if x in (440,28)}
        else:
            ns=tuple(9 if x==2223 else 4 if x==723 else 1 for x in ws)
            extras={i for i,x in enumerate(ws) if x in (2223,723)}
        item=assignment_witness(ws,ns,extras)
        assert max(ws)*27<512*min(ws) and max(ws)<21*min(ws)
        words=tuple(small_integer_scaled_word(x) for x in ws)
        assert guard_words(words)[0] and oracle(words)
        item["F32_words_hex"]=[f"{x:08x}" for x in words]
        item["active_vertex_certificate"]=active_certificate(ns)
        witnesses[ns]=item;family_counts.add(ns)
    check("all_"+family+"_witnesses",family_counts==set(VA if family=="A" else VB))
boundary=assignment_witness((42,7,2,2,2),(10,3,1,1,1),{0,1})
check("strict21_boundary_ratio",boundary["ratio"]=="21/1")
check("strict21_boundary_outside_P",not in_p((10,3,1,1,1)) and 2*10+3==23)
boundary_words=tuple(small_integer_scaled_word(x) for x in (42,7,2,2,2))
check("strict21_boundary_F32_guard_rejects",not guard_words(boundary_words)[0] and not oracle(boundary_words))
check("e3_rational_bounds",F(8,3)**3==F(512,27) and (F(8,3)+F(5,96))**3<21,
      {"lower_e":"8/3 (strict from positive omitted series terms)","upper_e":"87/32 (geometric bound on n>=4 tail)","upper_cube":q(F(87,32)**3)})
check("cap10_direct_quota_bound",F(11*21,21+4)==F(231,25) and F(6,25)<F(9,21),
      {"argument":"quota max < 9+6/25; count 11 needs extra with remainder <6/25; an unselected count-1 quota <= that remainder but ratio<21 requires >9/21"})

def dual_certificate(w):
    w=tuple(map(F,w)); order=sorted(range(5),key=lambda i:(w[i],i)); x=[w[i] for i in order]
    total=sum(x,F(0))
    ac=(total+9*x[0]+x[1]+x[2])/16
    bc=(total+8*x[0]+3*x[1])/16
    cap=(total+9*x[0]+2*x[1])/16
    mu=[F(0)]*5;nu=[F(0)]*5;tau={}
    if ac<=bc:
        family="A";y=x[2];tau[(order[0],order[1])]=x[2]-x[1]
        nu[order[0]]=2*x[1]-x[2]-x[0]
        mu[order[3]]=x[3]-x[2];mu[order[4]]=x[4]-x[2]
        template=A
    else:
        family="B";y=2*x[1]-x[0];tau[(order[0],order[1])]=x[1]-x[0]
        for k in (2,3,4):mu[order[k]]=x[k]-y
        template=B
    assert all(z>=0 for z in mu+nu+list(tau.values()))
    cols=[y+mu[i]-nu[i]-sum(((2 if i==a else 1 if i==b else 0)*v for (a,b),v in tau.items()),F(0)) for i in range(5)]
    assert cols==list(w)
    obj=y+sum(mu,F(0))/16-10*sum(nu,F(0))/16-22*sum(tau.values(),F(0))/16
    assert obj==min(ac,bc)
    assert obj-cap==min(x[1]-x[0],x[2]-x[1])/16
    n=[0]*5
    for k,i in enumerate(order):n[i]=template[k]
    assert sum((w[i]*n[i] for i in range(5)),F(0))/16==obj
    return {"family":family,"order":order,"costs":[q(v) for v in w],"y":q(y),
            "mu":[q(v) for v in mu],"nu":[q(v) for v in nu],
            "tau":[{"i":a,"j":b,"value":q(v)} for (a,b),v in tau.items()],
            "columns":[q(v) for v in cols],"objective":q(obj),"A_cost":q(ac),"B_cost":q(bc),
            "cap10_cost":q(cap),"tightening":q(obj-cap),"primal_counts":n},obj

exposed=[]
for n in V:
    family="A" if n in VA else "B"
    order=sorted(range(5),key=lambda i:(-n[i],i))
    sorted_costs=(0,2,3,4,5) if family=="A" else (0,1,3,4,5)
    w=[0]*5
    for k,i in enumerate(order):w[i]=sorted_costs[k]
    cert,obj=dual_certificate(w)
    vals=[F(sum(w[i]*v[i] for i in range(5)),16) for v in V]
    assert [V[i] for i,val in enumerate(vals) if val==min(vals)]==[n]
    assert all(F(sum(w[i]*v[i] for i in range(5)),16)>=obj for v in P)
    cert["unique_exposed_vertex"]=n
    cert["witness"]=witnesses[n]
    exposed.append(cert)
check("all_50_vertices_feasible_ranked_exposed_and_dual_certified",len(exposed)==50)

grid_digest=hashlib.sha256()
for w in product(range(-2,3),repeat=5):
    cert,obj=dual_certificate(w)
    expect=F(min(sum(w[i]*n[i] for i in range(5)) for n in V),16)
    assert obj==expect
    grid_digest.update((json.dumps({"w":w,"branch":cert["family"],"value":q(obj)},sort_keys=True)+"\n").encode())
    counts["integer_cost_vectors"]+=1
fraction_cases=[(F(-7,3),F(-1,9),0,F(2,7),F(99,11)),
                (F(1,3),)*5,(0,F(1,3),F(2,3),F(7,3),3),
                (F(10**40,3),-10**40,F(2,7),F(2,7),F(-5,11))]
for w in fraction_cases:
    cert,obj=dual_certificate(w)
    assert obj==min(sum((F(w[i])*n[i] for i in range(5)),F(0))/16 for n in V)
    counts["fraction_cost_vectors"]+=1
check("closed_form_and_dual_cost_grid",counts["integer_cost_vectors"]==3125 and counts["fraction_cost_vectors"]==4,
      {"ordered_action_cost_vectors":3125,"fraction_vectors":4,"grid_sha256":grid_digest.hexdigest()})

guard_digest=hashlib.sha256()
guard_cases=[]
def test_guard(label,words,expected=None,save=False):
    got,detail=guard_words(tuple(words));truth=oracle(tuple(words))
    assert got==truth,(label,words,detail,truth)
    if expected is not None:assert got==expected,(label,got,expected)
    counts["guard_vectors"]+=1
    counts["guard_accept" if got else "guard_reject"]+=1
    guard_digest.update((label+":"+":".join(hex(x) for x in words)+":"+str(got)+"\n").encode())
    if save:guard_cases.append({"label":label,"words_hex":[f"{x:08x}" for x in words],"accepted":got,"comparison":detail})

named=[
("all_min_subnormal",[1]*5,True),
("all_max_finite",[0x7f7fffff]*5,True),
("two_subnormal_below21",[1,20,1,20,1],True),
("two_subnormal_equal21",[1,21,1,21,1],False),
("two_subnormal_above21",[1,22,1,22,1],False),
("normal_ratio_21_predecessor",[0x3f800000,0x41a7ffff,0x3f800000,0x41a7ffff,0x3f800000],True),
("normal_ratio_21_exact",[0x3f800000,0x41a80000,0x3f800000,0x41a80000,0x3f800000],False),
("normal_ratio_21_successor",[0x3f800000,0x41a80001,0x3f800000,0x41a80001,0x3f800000],False),
("subnormal_to_normal_predecessor",[0x00100000,0x0127ffff,0x00100000,0x0127ffff,0x00100000],True),
("subnormal_to_normal_exact21",[0x00100000,0x01280000,0x00100000,0x01280000,0x00100000],False),
("effective_d5_predecessor",[0x3fffffe0,0x4227ffea,0x3fffffe0,0x4227ffea,0x3fffffe0],True),
("effective_d5_equal21",[0x3fffffe0,0x4227ffeb,0x3fffffe0,0x4227ffeb,0x3fffffe0],False),
("effective_d6_lower_ratio_boundary",[0x3fffffff,0x42800000,0x3fffffff,0x42800000,0x3fffffff],False),
("largest_subnormal_to_min_normal",[0x007fffff,0x00800000,0x007fffff,0x00800000,0x007fffff],True),
("full_finite_dynamic_range",[1,0x7f7fffff,1,0x7f7fffff,1],False),
]
for label,words,expected in named:test_guard(label,words,expected,True)
invalid={"positive_zero":0,"negative_zero":0x80000000,"positive_infinity":0x7f800000,
         "negative_infinity":0xff800000,"positive_qnan":0x7fc00000,"positive_snan":0x7f800001,
         "negative_qnan":0xffc00000,"negative_snan":0xff800001,
         "negative_min_subnormal":0x80000001,"negative_one":0xbf800000}
for label,bad in invalid.items():
    for pos in range(5):
        words=[0x3f800000]*5;words[pos]=bad;test_guard(label+":"+str(pos),words,False,True)
for exponent in [0,1,2,3,4,5,6,7,126,127,128,129,130,131,132,133,252,253,254]:
    for fraction in [0,1,2,H//2,H-2,H-1]:
        word=(exponent<<23)|fraction
        if word:
            for exponent2 in [0,1,2,3,4,5,6,7,126,127,128,129,130,131,132,133,252,253,254]:
                for fraction2 in [0,1,2,H//2,H-2,H-1]:
                    word2=(exponent2<<23)|fraction2
                    if word2:test_guard("exponent_mantissa_grid",[word,word2,word,word2,word])
normal_mins=[H,H+1,H+2,H+31,3*H//2,3*H//2+1,2*H-33,2*H-32,2*H-2,2*H-1]
sub_mins=[1,2,3,7,20,21,22,H//21-1,H//21,H//21+1,H//4,H//2,H-1]
for le in range(255):
    for lm in sub_mins if le==0 else normal_mins:
        lo=lm if le==0 else (le<<23)|(lm-H)
        for d in range(7):
            he_eff=max(le,1)+d
            hi_exponents=([0,1] if he_eff==1 else [he_eff])
            threshold=(21*lm)//(1<<d)
            for he in hi_exponents:
                if he>254:continue
                for hm in range(threshold-2,threshold+3):
                    if (he==0 and not 1<=hm<H) or (he!=0 and not H<=hm<2*H):continue
                    hi=hm if he==0 else (he<<23)|(hm-H)
                    if hi<lo:continue
                    test_guard("all_exponents_ratio_threshold",[lo,hi,lo,hi,lo])
test_guard("wrong_arity_4",[0x3f800000]*4,False,True)
test_guard("wrong_arity_6",[0x3f800000]*6,False,True)
check("u32_guard_matches_independent_Fraction_decoder",counts["guard_vectors"]>20000,
      {"vectors":counts["guard_vectors"],"accepted":counts["guard_accept"],"rejected":counts["guard_reject"],"grid_sha256":guard_digest.hexdigest(),"not_exhaustive_over_all_word_tuples":True})
check("guard_intermediate_global_integer_bounds",((1<<24)-1)<<5<(1<<29) and 21*((1<<24)-1)<(1<<29))
check("d6_minimum_ratio_strictly_exceeds32",F((1<<23)*64,(1<<24)-1)>32)
check("effective_exponent_subnormal_normal_boundary",max(0,1)==max(1,1))

artifacts=[]
artifacts.append(write("INTEGER_TABLES.json",{"tables":tables,"P_integer_members":P,"excluded":outside,
    "count_positive":len(tables),"count_in_P":len(P),"count_outside":len(outside),
    "note":"Integer membership is verified; this does not assert that all 1320 tables individually occur. All 50 required hull vertices have separate quota witnesses."}))
artifacts.append(write("VERTEX_AND_DUAL_CERTIFICATES.json",{"vertices":exposed,"strict21_counterexample":boundary,
    "strict21_F32_words":[f"{x:08x}" for x in boundary_words]}))
artifacts.append(write("F32_GUARD_BOUNDARIES.json",{"cases":guard_cases,"statistics":dict(counts),"all_grid_sha256":guard_digest.hexdigest(),
    "oracle":"independent integer-sign/exponent decoding to exact Fraction; no float/exp/log/softmax/model/Hamilton source"}))
result={"schema":"hepta.hamilton-local-hull.independent-integer-review.v1","proof_identity":proof_identity,
        "checks":checks,"passed":all(c["passed"] for c in checks),"grouped_checks":len(checks),
        "data_statistics":dict(counts),"artifacts":artifacts,
        "scope":{"source_import":False,"AST":False,"model":False,"Hamilton_source":False,"DP":False,"exp_log":False,
                 "new_scientific_trial":False,"H":False,"CI":False,"ref_write":False,
                 "execution":"This independent pure integer/Fraction reader only.",
                 "vertices_only_manual_exhaustion_proof":"No general LP solver/active-set search executed; rank witnesses and linear dual columns independently checked."}}
write("PURE_INTEGER_CHECKS.json",result)
print(json.dumps({"passed":result["passed"],"groups":len(checks),"positive_tables":len(tables),"P_integer_members":len(P),"vertices":len(V),"statistics":dict(counts)},sort_keys=True))

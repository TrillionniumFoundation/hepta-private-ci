"""Exact independent Python recurrence and frozen F64 comparison functions."""
import ast
import struct
from premise import E, np, check, pinned, validate, LIMBS, BITS, MASK


def source_functions():
    # Load only the four pinned pure functions. Avoid their training/evaluation imports.
    scope = dict(np=np, need=check, check=check, FORM=struct.Struct("<4s10B"))
    for filename, digest, names in (
        ("joint_persist/fields.py", "1372dff2e80bdf8c4e4e30c9de5a9f89b8770f6527f40167465339840223c88f",
         {"observe", "start", "evidence"}),
        ("joint_belief_reversal/guarded.py", "8b6cf4ce55eeb225c91be87bacc1cb72be216d6cb5e6d410889406e67dc6824c",
         {"votes"}),
    ):
        tree = ast.parse(pinned(E/filename, digest))
        defs = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        check(len(defs)==len(names))
        exec(compile(ast.Module(body=defs,type_ignores=[]), filename, "exec"), scope)
    return scope["evidence"],scope["votes"]


def floating(payload, x, functions):
    kernel = np.frombuffer(payload,"<f4",32).reshape(2,4,2,2)
    evidence,votes = functions
    mass = evidence({"observe":kernel},x).sum(axis=2)
    return mass[:,0],votes(x,mass,payload[128:])["guard"]


def calculate(row, coeff):
    # Arbitrary-precision integers. One complete 2x2 system at a time.
    out = []
    for mode in range(4):
        a = b = 1
        neg, pos = coeff[0][mode], coeff[1][mode]
        for x in row:
            c,d,e,f = pos if x>0 else neg
            a,b = c*a+d*b,e*a+f*b
        out.extend((a,b))
    return out


def join(words):
    value = 0
    for digit in reversed(words):
        value = (value << BITS) | digit
    return value


def expected(row, static, params):
    kind,first,start,tail,floor,scale,quota,k,r,limit,unit = params
    n = len(row)
    s = sum(row)
    sign = int(s>0)-int(s<0)
    delta = abs(sum(row[:-tail]))
    u = sign*sum(row[-tail:])
    enough = n>=start and abs(s)>=floor
    early = sign*sum(row[:first])>=0 or sign*sum(row[:start])>=0
    z = max(k*delta-r*u,0)
    late = z*z<=limit*limit*(n-tail)
    vote = sign if static and enough and early and late else 0
    return [1 if vote>0 else 2 if vote<0 else 0,int(static),int(enough),int(early),int(late),int(sign>0),
            row.count(1),row[:first].count(1),row[:start].count(1),row[:-tail].count(1),
            u+min(n,tail),z]


def audit(payload, x, raw, functions):
    bank, params = validate(payload)
    scale, quota = params[5:7]
    coeff = bank.reshape(2,4,4).tolist()
    digits = raw[:,:10*LIMBS].reshape(len(x),10,LIMBS)
    check(digits.max()<=MASK, "limb outside radix")
    trace = raw[:,10*LIMBS:]
    check(trace.shape==(len(x),12))
    best = None
    ties = 0
    numerical = np.empty(len(x))
    bits = 0
    for i, row in enumerate(x.tolist()):
        state = calculate(row,coeff)
        t = sum(state)
        s = state[0]+state[1]
        left, right = scale*s, quota*t
        observed = [join(v) for v in digits[i].tolist()]
        check(observed==state+[left,right], f"state row {i}")
        check(trace[i].tolist()==expected(row,left>=right,params), f"gate row {i}")
        bits = max(bits,max(state).bit_length())
        difference, total = abs(left-right),scale*t
        ties += int(difference==0)
        if best is None or difference*best[1] < best[0]*total:
            best = difference,total,i
        numerical[i] = s/t
    posterior, votes = floating(payload,x,functions)
    static64 = posterior*scale >= quota
    vote = np.array([0,1,-1], "i1")[trace[:,0]]
    disagree = (vote != votes)
    bad = np.flatnonzero(disagree)
    wrong = static64 != trace[:,1]
    return dict(ties=ties, max_path_bits=bits, nearest=best[2], minimum_gap=best[0]/best[1],
                nearest_numerator=str(best[0]), nearest_denominator=str(best[1]),
                float_mass_error=float(np.max(np.abs(posterior-numerical))),
                static_disagree=int(wrong.sum()), vote_disagree=int(disagree.sum()),
                first_disagreement=int(bad[0]) if len(bad) else None,
                positive=int((vote>0).sum()), negative=int((vote<0).sum()),
                neutral=int((vote==0).sum()), static_pass=int(trace[:,1].sum()),
                magnitude_pass=int(trace[:,2].sum()), early_pass=int(trace[:,3].sum()),
                late_pass=int(trace[:,4].sum())), vote

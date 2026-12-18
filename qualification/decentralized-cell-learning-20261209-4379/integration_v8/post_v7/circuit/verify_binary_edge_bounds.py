"""Exact finite algebra controls, not measured trajectories or proof of action utility."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import json, lzma


def check(ok):
    if not ok:
        raise ValueError("inconsistent exact control")


def dot(x,y):
    return sum((a*b for a,b in zip(x,y,strict=True)), F())


def add(x,y):
    return [a+b for a,b in zip(x,y,strict=True)]


def block(bits):
    n=len(bits)
    mu=[F(sum(col),n) for col in zip(*bits,strict=True)]
    z=[[a-b for a,b in zip(row,mu,strict=True)] for row in bits]
    mat=[[dot(x,y) for x in zip(*z,strict=True)] for y in zip(*z,strict=True)]
    # y is one only at the all-zero row.
    check(all(-dot(col,[1]+[0]*(n-1))==h for h,col in zip(mu,zip(*z,strict=True),strict=True)))
    return mat,mu


def two_bits():
    controls=[]
    for n in range(4):
        for subset in combinations(((1,0),(0,1),(1,1)),n):
            rows=((0,0),)+subset
            mat,h=block(rows)
            for i in range(2):
                c=mat[i][1-i]
                check(max(c,0)<=h[i]<=mat[i][i]-max(-c,0))
                check((h[i]>0)==any(r[i] for r in rows))
            mc,hc=block([(sum(r),) for r in rows])
            check(sum(map(sum,mat))==mc[0][0] and sum(h)==hc[0] and 0<=sum(h)<=mc[0][0])
            controls.append({"observed_tuples":rows,"M":mat,"h":h,"merged_M":mc,"merged_h":hc})
    check(len(controls)==8)
    return controls


def candidate(mat,h,w):
    # Check each candidate by direct normal-equation residual, no inverse.
    check([dot(r,w) for r in mat]==h)
    a,b,c=mat
    minors=[a[0],a[0]*b[1]-a[1]*b[0],
            a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0])]
    check(all(z>0 for z in minors) and mat==[list(r) for r in zip(*mat,strict=True)])
    vals=sorted((dot(w,r),"".join(map(str,r))) for r in product((0,1),repeat=3))
    check(vals[0][0]<vals[1][0])
    return {"C":mat,"h":h,"costs":w,"leading_minors":minors,"winner":vals[0][1],
            "gap":vals[1][0]-vals[0][0], "all_costs":vals}


def three_bits():
    mat=[[F(int(i==j)) for i in range(3)] for j in range(3)]
    h=[F(0)]*3
    for neg in [(1,1,1)]+[(1,0,0)]*3+[(0,1,0)]*3:
        m,u=block([(0,0,0),neg])
        mat=[add(x,y) for x,y in zip(mat,m,strict=True)]
        h=add(h,u)
    exact=candidate(mat,h,[F(11,19),F(11,19),F(-1,19)])
    cut=[r.copy() for r in mat]
    cut[0][2]=cut[2][0]=F(0)
    approx=candidate(cut,h,[F(19,33),F(18,33),F(5,33)])
    check((exact["winner"],approx["winner"])==("001","000"))
    return {"full":exact,"one_edge_removed":approx}


def thresholds():
    saved=(Path(__file__).parent/"OBSERVED_EDGE_RESULT.json.xz").read_bytes()
    check(sha256(saved).hexdigest()=="db64cfdbbe8228ac519512534e3a22aa12268a22b5895391e2ea48eff0daacaa")
    record=json.loads(lzma.decompress(saved))
    sample="router_select-python_unique-01"
    idx=record["ids"][8:].index(sample)
    out={"source_sha256":sha256(saved).hexdigest(),"select":sample}
    for method in ("exact","cut"):
        raw=list(map(F,record[method]["scores"][idx]))
        order=sorted(raw,reverse=True)
        gap=order[0]-order[1]
        relative=gap/(order[0]-order[-1])
        check(raw[-1]==order[0] and gap>0)
        check((gap>F(1,6))==(relative>F(3,10))==(method=="cut"))
        out[method]={"winner":"D","scores":raw,"gap":gap,"relative_to_range":relative,
                     "strict_gap_over_1_6":gap>F(1,6),"relative_above_3_10":relative>F(3,10)}
    return out


if __name__=="__main__":
    print(json.dumps({"schema":"hepta.binary-edge-bounds-v1",
                      "script_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
                      "two_bit_controls":two_bits(),"three_bit_algebraic_counterexample":three_bits(),
                      "saved_gaps":thresholds(),"solver_calls":0,"new_grades":0,
                      "new_empirical_tasks":0,"native_calls":0},default=str,sort_keys=True,indent=2))

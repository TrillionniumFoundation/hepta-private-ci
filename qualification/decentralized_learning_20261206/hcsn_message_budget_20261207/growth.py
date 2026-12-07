"""Independent affine matrix-power / norm-growth checks; exact rationals only.

No imports from any HCSN certificate/checker. Reconstruct coefficients from
pinned IEEE32 bytes, use a 9x9 augmented matrix power instead of the first
checker's 40-step z recurrence, and verify integer threshold statements.
"""
from fractions import Fraction as F
import hashlib,json,pathlib,struct,sys,time
BASE=pathlib.Path("/Users/qianqi/hepta-hcsn-trace-5ff3")
WORK=pathlib.Path(__file__).resolve().parents[1]
S=1<<256
PINS={"inputs/TABLES.json":"536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79",
"closedloop-capture01/CAPTURE_RESULT.json":"747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5",
"closedloop-attempt01/CERTIFICATE_RESULT.json":"cb1f0daf7297af38ac2d239f4a427a110fee9a1b1015f1cb1e2d68c22460c0d9"}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def decode(bits):
    bits=int(bits);assert 0<=bits<=0xffffffff
    sign=-1 if bits&0x80000000 else 1
    e=(bits//0x800000)%256;mant=bits%0x800000
    assert e<255
    if e==0:return sign*F(mant,2**149)
    return sign*F(0x800000+mant,2**23)*F(2)**(e-127)
def table(x):
    assert x["dtype"]=="ieee754-binary32-le"
    raw=bytes.fromhex(x["hex"]);assert len(raw)%4==0
    return [decode(int.from_bytes(raw[k:k+4],"little")) for k in range(0,len(raw),4)]
def frac(x):return F(int(x["numerator"]),int(x["denominator"]))
def q(x):return F(int(x["q256"]),S)
def enc(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator),"approx":float(x)}
def matmul(a,b):
    return [[sum(a[i][k]*b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]
def matpower(a,n):
    r=[[F(i==j) for j in range(len(a))] for i in range(len(a))]
    while n:
        if n&1:r=matmul(r,a)
        n//=2
        if n:a=matmul(a,a)
    return r
def ceilq(x):return (x.numerator+x.denominator-1)//x.denominator
def bits(n):return max(1,n.bit_length())
def main():
    assert __debug__ and len(sys.argv)==2
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False);start=time.perf_counter_ns()
    manifest=json.loads((WORK/"growth-source-v1/SOURCE_MANIFEST.json").read_text())
    assert sha(pathlib.Path(__file__))==manifest["source_sha256"]
    analytic_path=WORK/"analytic-attempt01/ANALYTIC_RESULT.json"
    assert sha(analytic_path)==manifest["analytic_result_sha256"]
    for p,h in PINS.items():assert sha(BASE/p)==h
    a=json.loads(analytic_path.read_text())
    tables=json.loads((BASE/"inputs/TABLES.json").read_text())
    physical={k:table(tables["physical"][k])[0] for k in ["dt","diffusion","dx","top"]}
    hbeta=physical["dt"]*physical["diffusion"]/(physical["top"]*physical["dx"])
    assert hbeta>0
    f=table(tables["features32"]);assert len(f)==84
    widths=[max(f[k*3+d] for k in range(28))-min(f[k*3+d] for k in range(28)) for d in range(3)]
    capture=json.loads((BASE/"closedloop-capture01/CAPTURE_RESULT.json").read_text())
    baseline=json.loads((BASE/"closedloop-attempt01/CERTIFICATE_RESULT.json").read_text())
    models={};matrix_checks=threshold_checks=0
    growth=[]
    for row in capture["records"]:
        seed=row["seed"];params=row["anchors"]["parameters"]
        w=[decode(v) for v in params["recurrent"]["bits"]]
        r=[decode(v) for v in params["readout"]["bits"]]
        assert len(w)==192 and len(r)==24
        L=[]
        for i in range(8):
            ls=[]
            for j in range(8):
                cs=[sum(w[24*i+3*j+d]*f[3*k+d] for d in range(3)) for k in range(28)]
                ls.append(max(cs)-min(cs))
            L.append(ls)
        outL=[]
        for j in range(8):
            vals=[sum(r[3*j+d]*f[3*k+d] for d in range(3)) for k in range(28)]
            outL.append(max(vals)-min(vals))
        c=[]
        for i in range(8):
            total=F(0)
            for j in range(8):
                if i!=j:
                    for d in range(3):total+=abs(w[24*i+3*j+d])*widths[d]/2
            c.append(total)
        aug=[[F(0) for _ in range(9)] for _ in range(9)]
        for i in range(8):
            for j in range(8):aug[i][j]=F(i==j)+hbeta*L[i][j]
            aug[i][8]=hbeta*c[i]
        aug[8][8]=F(1)
        power=matpower(aug,40)
        z=[power[i][8] for i in range(8)]
        c1=sum(outL[j]*z[j] for j in range(8))
        rec=a["parent_coefficients"][str(seed)]
        assert c==[frac(v) for v in rec["c"]]
        assert z==[frac(v) for v in rec["z40"]]
        assert c1==frac(rec["C1"])
        ell=max(map(sum,L));cmax=max(c);outnorm=sum(outL)
        assert ell==frac(rec["maximum_centered_coupling_row_sum"])
        factor=(1+hbeta*ell)**40
        scalar=hbeta*cmax*40 if ell==0 else cmax*(factor-1)/ell
        assert scalar>=max(z)>=0
        assert outnorm*scalar>=c1>=0
        matrix_checks+=1
        models[seed]={"z":z,"C1":c1,"scalar":scalar,"scalar_output":outnorm*scalar}
        growth.append({"seed":seed,"h_beta":enc(hbeta),"coupling_row_norm":enc(ell),
            "quantization_c_infinity":enc(cmax),"readout_oscillation_sum":enc(outnorm),
            "norm_factor_at_40":enc(factor),"uniform_z40_bound":enc(scalar),
            "actual_vector_z40_max":enc(max(z)),"uniform_readout_C1_bound":enc(outnorm*scalar),
            "actual_vector_readout_C1":enc(c1),
            "all_horizons_formula":"z_inf(T) <= h_beta*c_inf*sum_{k=0}^{T-1}(1+h_beta*ell)^k",
            "nonzero_external_edges":sum(any(w[24*i+3*j+d] for d in range(3)) for i in range(8) for j in range(8) if i!=j)})
    needed=uniform_needed=0;per_sequence=[]
    for cert in a["certificates"]:
        key=(cert["seed"],cert["episode"]);m=models[key[0]]
        base=next(r for r in baseline["outputs"] if (r["seed"],r["episode"])==key)
        C0=q(base["global_total_error"])
        assert C0==frac(cert["C0"])
        G=[frac(v) for v in cert["state_G40"]]
        assert C0<F(1,100) and max(G)<F(1,1000)
        state_n=max(ceilq(z/(F(1,1000)-g)) for z,g in zip(m["z"],G))
        output_n=ceilq(m["C1"]/(F(1,100)-C0))
        n=max(state_n,output_n)
        assert cert["required_levels_minus_one_for_state"]==state_n
        assert cert["required_levels_minus_one_for_output"]==output_n
        assert cert["required_levels_minus_one"]==n
        b=cert["least_sufficient_b_for_this_global_bound"]
        assert b==bits(n) and 2**b-1>=n
        assert b==1 or 2**(b-1)-1<n
        assert frac(cert["readout_bound_at_b"])==C0+m["C1"]/(2**b-1)
        assert frac(cert["state_bound_at_b"])==max(g+z/(2**b-1) for g,z in zip(G,m["z"]))
        assert C0+m["C1"]/(2**b-1)<=F(1,100)
        assert all(g+z/(2**b-1)<=F(1,1000) for g,z in zip(G,m["z"]))
        uniform_n=max(ceilq(m["scalar"]/(F(1,1000)-max(G))),
                      ceilq(m["scalar_output"]/(F(1,100)-C0)))
        uniform_needed=max(uniform_needed,uniform_n);needed=max(needed,n);threshold_checks+=1
        per_sequence.append({"seed":key[0],"episode":key[1],"required_N_vector":n,
            "required_N_row_norm_bound":uniform_n,"sufficient_b_row_norm":bits(uniform_n)})
    assert matrix_checks==3 and threshold_checks==12
    assert needed==a["required_levels_minus_one_all_sequences"]==252873
    assert bits(needed)==a["least_sufficient_b_for_this_bound_all_sequences"]==18
    result={"schema":"hepta.research.hcsn-affine-growth-independent.v1","status":"passed",
       "source_sha256":sha(pathlib.Path(__file__)),"analytic_result_sha256":sha(analytic_path),
       "input_hashes":PINS,"binary32_coefficient_origin":"direct stdlib integer bit decoding, no imports from prior checker",
       "method":"9x9 augmented matrix exponentiation by squaring, exact Fraction; compare first checker recurrence",
       "independent_matrix_checks":matrix_checks,"independent_integer_threshold_checks":threshold_checks,
       "vector_bound_required_N":needed,"vector_bound_sufficient_b":bits(needed),
       "row_norm_bound_required_N":uniform_needed,"row_norm_bound_sufficient_b":bits(uniform_needed),
       "growth":growth,"per_sequence":per_sequence,"new_forward_calls":0,
       "no_infinite_horizon_contraction_claim":True,"ell_or_degree_not_automatically_bounded_when_adding_cells":True,
       "elapsed_ns":time.perf_counter_ns()-start}
    (out/"GROWTH_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({"status":"passed","matrix_checks":matrix_checks,"threshold_checks":threshold_checks,
      "vector_b":bits(needed),"row_norm_b":bits(uniform_needed),
      "growth":[{"seed":r["seed"],"ell":r["coupling_row_norm"]["approx"],"factor40":r["norm_factor_at_40"]["approx"],
         "zmax":r["actual_vector_z40_max"]["approx"],"uniform_z":r["uniform_z40_bound"]["approx"],
         "external_edges":r["nonzero_external_edges"]} for r in growth],"elapsed_ns":result["elapsed_ns"]}),flush=True)
if __name__=="__main__":main()

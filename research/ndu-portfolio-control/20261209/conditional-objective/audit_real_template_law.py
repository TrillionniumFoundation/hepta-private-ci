"""Conditional versus pooled terminal risk on the entire frozen 64-template population.
No student or natural-data semantic assumptions. Aggregate exact coefficients before Gram bounds.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,sys

def rat(x):return F(int(x[0]),int(x[1]))
def sha(b):return hashlib.sha256(b).hexdigest()
def e(A,G):
    lo=hi=F(0)
    for i in range(64):
        for j in range(i,64):
            c=A[i][j]*(1 if i==j else 2)
            a,b=G[i,j]
            lo+=c*(a if c>=0 else b);hi+=c*(b if c>=0 else a)
    return lo,hi

def main(d,out):
    assert not out.exists();out.mkdir()
    inv=(d/"ALL_FILES.json").read_bytes();assert sha(inv)=="820248da8d5a8dfcbe0b3d5588979b160f6a160a9fcf4211904d7d3e562e151d";pins=json.loads(inv)["files"]
    def get(n):
        b=(d/n).read_bytes();assert pins[n]=={"bytes":len(b),"sha256":sha(b)};return json.loads(b)
    P=get("POSTERIOR.json");plan=get("PLAN.json");T=get("TARGET_GRAM.json");gs=P["groups"]
    assert len(gs)==560 and len(P["projections"])==960 and len(T)==2080 and P["unique_complete_output_count"]==64
    prior=[];obs=[]
    for i in range(64):
        rec=get("templates/config-%03d/TEMPLATE.json"%i);assert rec==plan["configurations"][i]
        prior.append(rat(rec["prior"]));obs.append(get("templates/config-%03d/BUNDLE.json"%i)["observation_sha256"])
    assert len(set(obs))==64 and sum(prior)==1
    group_by={g["group_id"]:g for g in gs};refs=set()
    for r in P["projections"]:
        f=r["path"];b=(d/f).read_bytes();assert pins[f]=={"bytes":len(b),"sha256":sha(b)}
        key=(r["mask"],r["config_id"]);assert key not in refs;refs.add(key)
        g=group_by[r["group_id"]];assert r["config_id"] in g["config_ids"] and r["public_sha256"]==g["public_sha256"] and r["mask"]==g["mask"]
    assert refs=={(m,j) for m in range(1,16) for j in range(64)}
    G={}
    for t in T:
        i,j=t["left"],t["right"];assert t["left_observation_sha256"]==obs[i] and t["right_observation_sha256"]==obs[j] and (i,j) not in G
        lo,hi=rat(t["lower"]),rat(t["upper"]);assert 0<=lo<=hi and (i!=j or lo==hi==1)
        G[i,j]=lo,hi
    assert set(G)=={(i,j) for i in range(64) for j in range(i,64)}
    A=[[F(0) for k in range(64)] for i in range(64)];marg=[F(0)]*64;mass=F(0);raw_diag=F(0);norm_diag=F(0);sp=F(0)
    minp=F(1);maxp=F(0);rows=[];sq=sum(x*x for x in prior);lo2=hi2=F(0)
    for g in gs:
        p=rat(g["input_mass"]);minp=min(minp,p);maxp=max(maxp,p)
        wr={r["config_id"]:rat(r["weight"]) for r in g["latent_weights"]};assert sum(wr.values())==1 and set(wr)==set(g["config_ids"])
        assert set(wr)=={a["representative_config_id"] for a in g["observable_law"]} and all(wr[r["representative_config_id"]]==rat(r["weight"]) and r["observation_sha256"]==obs[r["representative_config_id"]] for r in g["observable_law"])
        s=sum(prior[j] for j in wr);assert p==s/15 and all(w==prior[i]/s for i,w in wr.items())
        for i,w in wr.items():
            marg[i]+=p*w
            for j,z in wr.items():A[i][j]+=p*w*z
        dg=sq+sum(w*w-2*prior[i]*w for i,w in wr.items())
        assert dg>=0
        raw_diag+=p*p*dg; norm_diag+=p*dg;sp+=p*p;mass+=p
        li,ui=(rat(g["target_pair_kernel_expectation"][k]) for k in ("lower","upper"))
        lo2+=li*p;hi2+=ui*p
        rows.append(dict(group=g["group_id"],p=str(p),distinct_outputs=len(wr),joint_identity_kernel_conditional_error=str(dg)))
    assert mass==1 and marg==prior and minp>0
    B=[[u*v for v in prior] for u in prior]
    for i in range(64):
        for j in range(64):A[i][j]-=B[i][j]
    assert sum(A[i][i] for i in range(64))==norm_diag
    low,high=e(A,G);obl,obu=e(B,G);altlo=lo2-obu;althi=hi2-obl
    assert max(low,altlo)<=min(high,althi) and low>0 and raw_diag<norm_diag
    r=dict(schema="hepta.actual-analytic-template-input-conditioning.v1",all_groups=560,all_templates=64,all_public_projections_verified=960,all_joint_template_kernel_pairs=2080,
           construction="student samples exact template prior independently of input; full target distribution is actual frozen analytic task law",
           pooled_joint_bundle_risk="0",prior_conditional_identity_kernel=str(norm_diag),plain_equal_input_kernel=str(raw_diag),
           registered_joint_media_kernel_conditional_bounds=list(map(str,(low,high))),independent_total_variance_bounds=list(map(str,(altlo,althi))),
           conditional_bounds_approx=[float(low),float(high)],mask_uniform_and_prior_reconstructed=True,min_group_probability=str(minp),max_group_probability=str(maxp),normalized_input_kernel_max_diagonal=str(1/minp),
           independent_pair_same_input_probability=str(sp),expected_squared_norm_augmented_identity_feature="560",sampler="no new samples",neural_calls=0,optimizer_updates=0,
           rows=rows,source=sha(Path(__file__).read_bytes()))
    out.joinpath("RESULT.json").write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print(json.dumps({k:v for k,v in r.items() if k not in ("rows","registered_joint_media_kernel_conditional_bounds","independent_total_variance_bounds")},sort_keys=True))
if __name__=="__main__":main(*map(Path,sys.argv[1:]))

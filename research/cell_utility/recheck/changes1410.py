"""Check value relaxations, paired specialization and withdrawal costs from both Git snapshots."""
from fractions import Fraction as F
from itertools import product
import json
import sys
from .changes1115 import changes,need,HERE


def value(spec,observed):
    need(spec["mu"]==["1/2"]*2 and spec["payoffs"]==[["1","0"],["0","1"]])
    need(spec["classes"]==[0,0] and spec["calls_per_policy"]=="1")
    b,t,c = (F(spec[k]) for k in ("beta","tail_probability","call_cost"))
    need((b,t,c)==(F(1,4),F(1,20),F(1,100)))
    need(spec["complete_loss_support"]==["-1","0"])
    result = observed["toy"]
    # With common cap m in [1/2,1], the diagonal occupancy has mass at most m.
    # Split action probabilities evenly and choose m/2 on each diagonal to attain it.
    def line(eta):
        return [r-c-b*max(0,-r-eta)/t for r in range(2)]
    def upper(m,eta):
        u,v = line(eta)
        need(v>=u)
        return (1-m)*u+m*v-b*eta
    for row in result["fixed_eta_certificates"]:
        eta = F(row["eta"])
        u,v = line(eta)
        costs = [[v,u],[u,v]]
        need(costs==[list(map(F,z)) for z in row["costs"]])
        for name,m in (("tight",F(1,2)),("loose",F(1))):
            def vec(s):
                return list(map(F,row[name+"_"+s]))
            def mat(s):
                return [list(map(F,z)) for z in row[name+"_"+s]]
            x,y,V = mat("primal_x"),mat("dual_lambda"),vec("dual_V")
            z = list(map(F,row["z"]))
            h = F(row[name+"_dual_u"])
            need(vec("M")==[m,m] and sum(z)==1 and min(z)>=0)
            for i in range(2):
                need(sum(x[i])==F(1,2) and h>=m*sum(y[j][i] for j in range(2)))
                for j in range(2):
                    need(0<=x[i][j]<=m*z[j] and y[i][j]>=0 and V[i]+y[i][j]>=costs[i][j])
            high = sum(V)/2+h-b*eta
            low = sum(x[i][j]*costs[i][j] for i,j in product(range(2),repeat=2))-b*eta
            need(low==high==upper(m,eta)==F(row[name+"_dual"])==F(row[name+"_primal"]))
    for rec in result["policies"]:
        m = F(sum(i==j for i,j in enumerate(rec["actions"])),2)
        need(F(rec["J"])==max(upper(m,k) for k in (-1,0)))
    need(len(result["policies"])==4 and observed["counts"]["fits"]==0)
    at = 1-t
    need(upper(at,-1)==upper(at,0))
    return dict(crossover=str(at),at_crossover=str(upper(at,0)),tight=str(upper(F(1,2),0)),
                loose=str(upper(1,-1)),gap=str(upper(1,-1)-upper(F(1,2),0)))


def specialist(rows,report):
    need(rows["cells"]==report["order"]==["pool","LM","GM","LP","GP"])
    answers = {}
    for stage,r in rows["rows"].items():
        item = report["stages"][stage]
        n = item["n"]
        for method,s in item["methods"].items():
            trials = [r[f"{seed}_{method}"][0] for seed in range(731,739)]
            d = [F(sum(F(z[4][i])-F(z[0][i]) for z in trials),8*(n if i==0 else 1))
                 for i in range(5)]
            need(d==list(map(F,s["exact_delta"])))
            paired = [z[4][0]-z[0][0] for z in trials]
            need(paired==s["paired"])
            # Pool -> factorized -> specialize the empty action and positive members.
            avg = [F(sum(z[j][0] for z in trials),8*n) for j in range(5)]
            a,b,c,e,f = avg
            effects = [b-a,c-b,e-b,f-c-e+b]
            need(sum(effects)==d[0])
            answers[stage+"_"+method] = dict(rows=n,delta=str(d[0]),positive=sum(z>0 for z in paired),
                  accept=s["accept"],decomposition=list(map(str,effects)))
    return answers


def caches(offline,supplement,report):
    uncertain = []
    for domain in ("airline","retail"):
        first,second = (x[domain] for x in offline)
        new = supplement[0][domain]
        need(first["archive"]==second["archive"] and first["receipt"]==second["receipt"])
        need(new["cases"]==supplement[1][domain]["cases"])
        need(first["initial"]==[r["frame"]+r["side"] for r in new["base"]])
        traffic = 0
        extra = 0
        for i,event in first["archive"].items():
            cases = new["cases"][i]
            parts = list(event["individual"].values())
            need(len(parts)==cases["required"] and sum(parts)==cases["response"] and cases["matched"])
            need(event["requests"]==cases["request"])
            need(all(z["rejected"] and not z["zero_filled_exact"] for z in cases["controls"]))
            traffic += cases["request"]+cases["response"]
            extra += min(event["summary"],sum(parts))
            if parts:
                a,b = parts
                uncertain.append([(0,2),(a,1),(b,1),(a+b,0),(event["summary"],0)])
        r = report["cost"][domain]
        need(r["base"]==sum(first["initial"]) and r["traffic"]==traffic and r["extra"]==extra)
    rows = list(product(*uncertain))
    need(len(rows)==report["layouts"]==25)
    output = {}
    for tag in ("mean","minimum"):
        for independent in (True,False):
            def point(row):
                key = [F(1,2**m) if independent else max(F(0),F(1)-F(m,2)) for _,m in row]
                return sum(c for c,_ in row),((sum(key)+4)/6 if tag=="mean" else min(key))
            best = F(-1)
            frontier = []
            for b,v in sorted(map(point,rows),key=lambda x:(x[0],-x[1])):
                if v>best:
                    frontier.append([b,str(v)])
                    best = v
            axis = "half_independent" if independent else "half_unrestricted"
            need(frontier==[[x["bytes"],x[axis]] for x in report[tag]])
            output[tag+"_"+axis] = frontier
    return output


def main(hepta,chain):
    refs = json.loads((HERE/"changes1410_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"b34462b6")
    c,public = changes(chain,refs["chain"],"545fcd8d")
    def one(k,name):
        table = data if k in h else public
        value, = [v for (key,p),v in table.items() if key==k and p.endswith("/"+name+".json")]
        return value
    def two(name):
        return [one("20196c0d",name+i) for i in ("1","2")]
    obs = one("9791303b","observation")
    need(obs["qualification"]=="HOLD_NO_GO")
    need(not any(obs[k] for k in ("production_activation","independent_operator_verified",
                                  "model_quality_verified","original_log_verified")))
    return dict(hepta=h,chain=c,bounds=value(one("7a4777d0","FIXTURE"),one("7a4777d0","RESULT")),
                specialization=specialist(one("30511dcd","division_rows"),one("30511dcd","division_score")),
                retention=caches(two("offline"),two("supplement"),one("c4463d31","retention")),
                projected_tests=len(obs["projected_tests"]))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))

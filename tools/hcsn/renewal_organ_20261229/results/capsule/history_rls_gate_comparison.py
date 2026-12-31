"""Independent comparison of archival gate crossings. Reads aggregate JSON only."""
import collections,hashlib,json,math,pathlib,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def check(x):
    if not x:raise ValueError("verification")
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,digest):
    b=p.read_bytes()
    check(sha(b)==digest)
    return json.loads(b)
def same(a,b):
    if isinstance(a,dict):return isinstance(b,dict)and set(a)==set(b)and all(same(a[k],b[k])for k in a)
    if isinstance(a,list):return isinstance(b,list)and len(a)==len(b)and all(same(x,y)for x,y in zip(a,b))
    if isinstance(a,(float,int)):return math.isclose(a,b,rel_tol=0,abs_tol=2e-10)
    return a==b
def run(base):
    actual=read(ROOT/"history_rls_replay.json","db746a03b45d6a046e1ebe8454a7210fac0c8a837500a05e36d5cfdbc5d3b025")["actual"]
    clusters=read(ROOT/"history_rls_cluster.json","14c29c834527b665a94b64109e584c6f14951767ae289b1d26724a7db7761926")
    archives=read(ROOT/"history_rls_archives.json","b46db4673d242e0edb21a673a92d47a7f854675f4b2021cb5ffedc93e47cf1e6")
    old=read(base/"terminal.json","6d2a8b9a748970912222ae0c3d38873ba86802b16c18e62ba8fc2b85018b4aac")["cold_scores"]
    strong=read(base/"matched_mu32"/"terminal.json","02233855f6a08fb465335d9099f59895f55e587a6b943b0b04a79f83304e5fe8")["cold"]
    saved={(q["seed"],q["arm"],s,b):vals for q in archives if "data"in q for s,b,_,_,*vals in q["data"]}
    rows=collections.defaultdict(list)
    native_matches=matched_hits=0
    max_gap=0
    groups=["current","past","protected","future"]
    for case in actual:
        seed=case["seed"]
        for record in case["stages"]:
            s=record["s"]
            old0=old[f"{seed}/parent"][str(s)]["budgets"]["0"]["cold"]
            for i,name in enumerate(groups):
                if name not in old0:continue
                n,h,z=record["base"][i]
                q=old0[name]
                check(n==q["n"]and h==round(n*q["top1"]))
                max_gap=max(max_gap,abs(z-q["nll"]));native_matches+=1
            rows["direct"].append((s,record["delta"],record["pass"],[t[1]for t in record["edited"]],None))
            for report in [old,strong]:
                for key,stages in report.items():
                    owner,arm=key.split("/")
                    if int(owner)!=seed:continue
                    stage=stages[str(s)]
                    for k,row in stage.get("budgets",stage).items():
                        if not k.isdigit():continue
                        metrics=row.get("metrics",row.get("cold"))
                        passed=row.get("gate",row.get("held_gate"))
                        diff=[];hits=[]
                        for name in groups:
                            if name not in metrics:
                                check(name not in old0)
                                hits.append(0);diff.append([0,0]);continue
                            a=old0[name];v=metrics[name]
                            check(v["n"]==a["n"])
                            hits.append(round(v["n"]*v["top1"]))
                            diff.append([a["nll"]-v["nll"],v["top1"]-a["top1"]])
                        if k!="0":
                            check(hits==saved[seed,arm,s,int(k)])
                            matched_hits+=4
                        rows[arm if k=="0"else arm+"/"+k].append((s,diff,passed,hits,metrics["protected"]["kl_parent_edited"]))
    check(max_gap<1e-4 and native_matches==66 and matched_hits==1296)
    summary={}
    def agg(u):return[min(u),sum(u)/len(u),max(u)]
    for method,hist in rows.items():
        check(len(hist)==18)
        missed=[0,0,0,0]
        for s,d,passed,hits,kl in hist:
            wrong=[d[0][0]<.1,s>0 and d[1][0]<.05,d[2][0]<-.1,d[2][1]<-.02]
            check(passed==(not any(wrong)))
            for i,v in enumerate(wrong):missed[i]+=v
        def metric(g,h=0):return agg([d[g][h]for s,d,k,n,kl in hist if g!=1 or s])
        summary[method]={
            "failure_counts":missed,
            "pass":sum(q[2]for q in hist),
            "all_stages":[s for s in range(6)if all(t[2]for t in hist if t[0]==s)],
            "hits":[sum(q[3][i]for q in hist)for i in range(4)],
            "current_nll":metric(0),"past_nll":metric(1),"protected_nll":metric(2),"protected_top":metric(2,1),
            "protected_kl_by_stage":agg([v[2]["values"][2][0]for v in clusters["stages"]]if method=="direct"
                 else[sum(q[4]for q in hist if q[0]==s)/3 for s in range(6)])}
    frozen=json.loads((ROOT/"history_rls_gate_comparison.json").read_bytes())
    check(len(summary)==26 and same(summary,frozen["summary"])and same(max_gap,frozen["max_gap"]))
    print(json.dumps(dict(series=len(rows),comparisons=sum(map(len,rows.values())),archived_counts=matched_hits,parent_checks=native_matches)))
if __name__=="__main__":run(Path(sys.argv[1]))

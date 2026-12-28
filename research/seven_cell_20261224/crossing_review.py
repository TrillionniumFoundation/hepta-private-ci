"""Rebuild paired gates, prior-panel parity and empirical partition bounds from counts."""
from fractions import Fraction as F
import gzip
import json
import sys

from crossing_score import PIN,ARMS,P
from room_data import check,encode,digest
from site_data import HERE,read


def reduce_rows(rows):
    out=[0,0,0]+[[0]*len(ARMS) for _ in range(4)]
    for r in rows:
        m,n,u=r[:3]
        check(len(r)==7 and all(len(v)==9 for v in r[3:]) and 0<=u<=n<=m,"denominator")
        for j in range(9):
            losses,calls,gain,loss=[v[j] for v in r[3:]]
            check(all(type(a) is int for a in (losses,calls,gain,loss))
                  and 0<=losses<=n*P**2 and 2*m-n<=calls<=2*m
                  and 0<=gain<=gain+loss<=n and gain-loss==calls-r[4][0],
                  "paired actions")
            for h in range(3,7):
                out[h][j]+=r[h][j]
        for h in range(3):
            out[h]+=r[h]
        check(r[4][7]==2*m-u and r[3][7]==n*(P//2)**2,"constant control")
    return out


def collapse(t):
    check(len(t)==112 and all(len(r)==2 and min(r)>=0 for r in t),"children")
    return [[sum(r[y] for r in t[i:i+4]) for y in (0,1)] for i in range(0,112,4)]


def oracle(t):
    return sum(F(a*b,a+b) for a,b in t if a+b),sum(max(a,b) for a,b in t)


def decompose(tables,row):
    parent=collapse(tables[0])
    check(len(tables)==4 and sum(a+b for a,b in parent)==row[1]
          and sum(b for a,b in parent)==row[2],"panel counts")
    baseline,highest=oracle(parent)
    answer=[]
    for j,t in enumerate(tables):
        check(collapse(t)==parent,"same parent information")
        best,hits=oracle(t)
        gain=baseline-best
        error=F(row[3][j],P**2)-best
        base_error=F(row[3][4],P**2)-baseline
        parent_regret=highest-(2*row[0]-row[4][4])
        child_regret=hits-(2*row[0]-row[4][j])
        check(min(error,gain,base_error,hits-highest,parent_regret,child_regret)>=0 and
              (hits-highest)+parent_regret-child_regret==row[4][4]-row[4][j]
              and gain+base_error-error==F(row[3][4]-row[3][j],P**2),"empirical decompositions")
        answer.append((gain,error-base_error,hits-highest,parent_regret,child_regret))
    return answer


def wins(r,j):
    return r[3][0]<r[3][j] and r[4][0]<r[4][j]


def review():
    payload=gzip.decompress((HERE/"crossing_panel.json.gz").read_bytes())
    data=json.loads(payload)
    frozen=read(HERE/"crossing_freeze.json")
    previous=read(HERE/"lag_months.json")["records"]
    check(digest(encode(frozen))==data["freeze"]==PIN and data["arms"]==list(ARMS),"frozen run")
    all_rows=data["measurements"]
    check(set(all_rows)==set(frozen["records"]) and len(all_rows)==24,"panel")
    out=dict(panel_sha256=digest(payload),forecast_commit="f81508e92bd68ef1a10e0c04b4246abce02a46f4",
             preads=0,targets={})
    for label,scale in (("PM10",2),("PM2.5",1)):
        scores={}
        pieces={}
        for name in sorted(previous):
            observed=all_rows[name+"_"+str(scale)]
            months=observed["months"]
            check(set(months)==set(previous[name]) and len(months)==14,"same time blocks")
            if scale==1:
                for date,r in months.items():
                    old=previous[name][date]
                    check(old[:3]==r[:3] and old[3]==r[3][1:8] and
                          [2*old[0]-x for x in old[4]]==r[4][1:8],"earlier panel reproduced")
            r=reduce_rows(months.values())
            check(r[0]==10199,"every starting hour")
            scores[name]=r
            pieces[name]=decompose(observed["children"],r)
        total=reduce_rows(scores.values())
        out["preads"]+=sum(total[4])
        stats={}
        empirical={}
        for j,arm in enumerate(ARMS):
            joint=sum(wins(r,j) for r in scores.values())
            stats[arm]=dict(brier=total[3][j]/(P**2*total[1]),reads=total[4][j],
                corrected=total[5][j],regressed=total[6][j],joint=joint,
                brier_wins=sum(r[3][0]<r[3][j] for r in scores.values()),
                read_wins=sum(r[4][0]<r[4][j] for r in scores.values()),
                pooled_and_nine=(joint>=9 and wins(total,j)))
            if j<4:
                best,over,margin,base,child=[sum(p[j][i] for p in pieces.values()) for i in range(5)]
                empirical[arm]=dict(best_brier_gain=float(best/total[1]),
                    estimation_penalty_difference=float(over/total[1]),best_hit_gain=margin,
                    parent_misses_above_best=base,child_misses_above_best=child,
                    stations_with_oracle_hit_gain=sum(p[j][2]>0 for p in pieces.values()))
        out["targets"][label]=dict(starts=total[0],observed=total[1],high=total[2],
            comparison=stats,empirical=empirical,
            station_reads_saved_vs_latest={n:r[4][4]-r[4][0] for n,r in scores.items()},
            passes_all=all(stats[a]["pooled_and_nine"] for a in ("latest","direction","resolution")))
    return out


if __name__=="__main__":
    print(json.dumps(review(),indent=2,sort_keys=True))

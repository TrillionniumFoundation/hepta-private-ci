"""Verify all committed aggregates. An optional independently generated scenario CSV checks every group."""
from fit_old import np, json, Path, HERE, R20, jc, sys, check, ORDER, OLD
from run import KEYS, CLOCKS
import csv
from itertools import product


def detail_check(path,rows,report):
    check(jc.sha(path)==report["scenario_csv_sha256"], "full scenario digest")
    with path.open() as fp:
        items=list(csv.DictReader(fp))
    check(len(items)==report["scenario_rows"]==3480,"scenario count")
    for start,row in zip(range(0,len(items),24),rows,strict=True):
        block=items[start:start+24]
        check(all(all(item[k]==row[k] for k in ("model","sign","gate","clock")) for item in block))
        for j,mode in enumerate(("feedback","fixed")):
            group=block[j*12:(j+1)*12]
            check(all(i["scenario"]==mode for i in group))
            check([(int(i["lag_ms"]),float(i["fee"])) for i in group]==
                  list(product((1,250,1000),(0.,.1,.25,.5))),"conditions")
            a=np.asarray([[float(i[k]) for k in KEYS] for i in group])
            np.testing.assert_allclose(a[5],[float(row[k]) for k in KEYS],rtol=0,atol=1e-11)
            if not j:
                np.testing.assert_allclose(a.min(0)[[0,1,3]],
                    [float(row["worst_"+k]) for k in ("cash","day","hour")],rtol=0,atol=1e-11)
                check(a[:,4].max()==int(row["max_holes"]))
                check(a[:,5:].sum()==int(row["active_slots"]))
            for label,i in (("day",1),("hour",3)):
                passed=np.sum((a[:,4]==0)&(a[:,0]>0)&(a[:,i]>0))
                check(passed==int(row[("fixed_" if j else "pass_")+label]),"pass count")
    print("Checked all 3480 aggregate scenario rows")


def main(details=None):
    report=json.loads((HERE/"check.json").read_text())
    old=json.loads((R20/"chronology/dec14.json").read_text())
    timings=json.loads((HERE/"timing.json").read_text())
    certificate=json.loads((HERE/"stability.json").read_text())
    radii=json.loads((HERE/"radii.json").read_text())
    with (HERE/"day.csv").open() as fp:
        rows=list(csv.DictReader(fp))
    index={(r["clock"],r["model"],r["sign"],r["gate"]):r for r in rows}
    expected=set(product(CLOCKS,OLD,("full","flip"),("C","shared")))
    expected.update((n,"wait","none","none") for n in CLOCKS)
    check(len(rows)==len(expected)==145 and set(index)==expected,"arm coverage")
    check(report["fit_inputs"]==874 and report["checked_old_panel_summaries"]==70)
    for arm in ORDER:
        check(timings[arm]["n"]==12)
        check(report["fit_objective"][arm]["residual_gradient_max"]<1e-11)
    for (clock,name,side,gate),row in index.items():
        holes=int(row["holes"])
        check(float(row["day_lo"])<=float(row["day_hi"]) and
              float(row["hour_lo"])<=float(row["hour_hi"]), "utility bounds")
        check(0<=holes<=int(row["max_holes"]) and holes<=int(row["calls"])+int(row["puts"]))
        if not holes:
            check(row["day_lo"]==row["day_hi"] and row["hour_lo"]==row["hour_hi"])
        if name in ORDER[1:]:
            base=index[clock,"direct",side,gate]
            check(all(v==base[k] for k,v in row.items() if k!="model"), "optimizer behavior")
        if name=="wait" or (gate=="C" and side=="full") or name=="permuted":
            check(not int(row["active_slots"]), "abstain")
        if name=="direct":
            key={("full","C"):"primary",("flip","C"):"grid_flip",
                 ("full","shared"):"unflipped",("flip","shared"):"transfer"}[side,gate]
            r=old["clocks"][clock]["arms"][key]
            np.testing.assert_allclose([float(row[k]) for k in KEYS],r["nominal"],atol=1e-11,rtol=0)
    for metric in ("pass_hour","pass_day"):
        winners=[(m,s,g) for k,m,s,g in index if k=="Y" and
                 all(int(index[n,m,s,g][metric])==12 for n in CLOCKS)]
        check(not winners, "overall claim")
    check(certificate["branch_queries"]==certificate["separated"]==8082)
    eps=max(sum(v) for v in certificate["solver_even_odd_envelopes"].values())
    check(min(certificate["minimum_gate_distance"],certificate["minimum_positive_gate_odd"])
          >eps+certificate["extra_numerical_slack"], "margin")
    distances=[s for c in radii["clocks"].values() for s in c.values()]
    check(len(distances)==radii["checked_witness_pairs"]==15 and
          sum(r["decisions"] for r in distances)==4242, "distance coverage")
    radius=min(r["infimum"] for r in distances)
    max_shift=max(radii["linear_distance_to_f64_direct"].values())
    check(radius==radii["minimum"] and 5585 < radius/max_shift == radii["ratio"], "distance ratio")
    check(certificate["f32_actions_verified"]==17856 and
          certificate["prefix_actions_verified"]==14880, "counterfactual coverage")
    if details is not None:
        detail_check(details,rows,report)
    print("Verified 145 clock-arm rows and 8,082 separated branch queries")


if __name__=="__main__":
    main(Path(sys.argv[1]) if len(sys.argv)>1 else None)

"""Rebuild paired inference from grouped correct counts. No original signals required."""
from models import MODES, DOMAINS, SEEDS, np, json, HERE, threadpool_limits
from evaluate import unpack
from stress import DRAWS

PRIMARY = [("drop2_fit","drop2"),("jitter50_fit","jitter50"),("noise65_fit","noise65"),
           ("fit2","q2"),("joint_both","joint")]
SECONDARY = [("drop1_fit","drop1"),("jitter25_fit","jitter25"),("noise25_fit","noise25"),
             ("fit1","q1"),("fit2","clean"),("q2","clean"),("q1","clean"),("q3","clean"),
             ("q4","clean"),("q8","clean"),("drop2_fit","drop2_interp"),
             ("drop1_fit","drop1_interp"),("jitter25_wrong","jitter25_fit"),("noise25_wrong","noise25_fit"),
             ("joint_sensor","joint"),("joint_q","joint"),("joint_both","joint_sensor"),
             ("joint_both","joint_q"),("joint_both","joint_full"),("joint_both","clean")]
BETWEEN = ("clean","drop2","jitter50","noise65","q1","q2","fit2","joint","joint_both")


def read(mode):
    return json.loads((HERE/f"result_{mode}.json").read_text())


def groups(record):
    n = record["units"]
    arr = unpack(record["correct_u16_zlib"]).reshape(len(record["table"]),n)
    values = {}
    for i,(key,row) in enumerate(record["table"].items()):
        draws = row[-1]
        if draws not in (1,DRAWS) or record["unit_size"]*n!=record["n"]:
            raise ValueError("record size")
        hits = arr[i] / (record["unit_size"]*draws*len(SEEDS)) * 100.
        if hits.min()<0 or hits.max()>100. or not np.isfinite(row).all():
            raise ValueError("invalid aggregate")
        np.testing.assert_allclose(hits.mean(),row[0],atol=6e-6,rtol=0)
        np.testing.assert_allclose(hits.mean(),np.mean(row[2:5]),atol=6e-6,rtol=0)
        values[key] = hits
    return values


def contrasts(record):
    a,b,c = (groups(record[mode]) for mode in MODES)
    changes = {i+"-"+j:a[i]-a[j] for i,j in PRIMARY+SECONDARY if i in a and j in a}
    changes["interaction"] = a["joint_both"] + a["joint"] - a["joint_sensor"] - a["joint_q"]
    for mode,d in (("tangent",b),("leak",c)):
        for key in BETWEEN:
            changes["arc-"+mode+"/"+key] = a[key]-d[key]
    return changes


def estimate(changes):
    d = np.stack(list(changes.values())).T
    n = len(d)
    random = np.random.default_rng(7111+n)
    counts = random.multinomial(n, np.full(n,1/n), size=10000)
    boot = counts @ d / n
    obs = d.mean(0)
    ci = np.quantile(boot,[.025,.975],axis=0)
    wins = (d>1e-10).sum(0)
    losses = (d< -1e-10).sum(0)
    if n <= 12:
        signs = ((np.arange(1<<n)[:,None] >> np.arange(n)[None,:])%2)*2.-1.
        exact = True
    else:
        signs = random.integers(2,size=(10000,n),dtype=np.int8).astype(float)*2.-1.
        exact = False
    count = (np.abs(signs @ d / n)>=np.abs(obs)-1e-10).sum(0)
    p = (count+int(not exact))/(len(signs)+int(not exact))
    return {key:[*np.round([obs[j],*ci[:,j]],6).tolist(),int(wins[j]),int(losses[j]),
                 round(float(p[j]),7)] for j,key in enumerate(changes)}


def generate():
    reports = {key:read(key) for key in MODES}
    out = dict(fields="pp paired_95_lo paired_95_hi units_win units_loss two_sided_sign_p",
               primary=[a+"-"+b for a,b in PRIMARY],results={})
    pvals = {}
    for panel in ("dev","test"):
        for d in DOMAINS:
            label=panel+"_"+d
            record={mode:reports[mode][label] for mode in MODES}
            for mode in MODES:
                if not record[mode]["mse"]==record["arc"]["mse"]:
                    raise ValueError("unpaired input treatment")
            ci = estimate(contrasts(record))
            out["results"][label] = ci
            if panel=="test":
                pvals.update({d+"/"+k:ci[k][-1] for k in out["primary"]})
    # One Holm family over the ten primary paired comparisons.
    corrected = {}
    last=0.
    for i,(k,value) in enumerate(sorted(pvals.items(),key=lambda pair:pair[1])):
        last = max(last, (len(pvals)-i)*value)
        corrected[k] = round(min(1.,last),6)
    out["primary_holm"] = corrected
    return out


if __name__=="__main__":
    with threadpool_limits(limits=1):
        result = generate()
    (HERE/"paired.json").write_text(json.dumps(result,indent=1,allow_nan=False)+"\n")
    for d in DOMAINS:
        print(d)
        for k in result["primary"]:
            print(k,result["results"]["test_"+d][k],result["primary_holm"][d+"/"+k])

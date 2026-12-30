"""Speaker-block accounting on existing sealed readouts. No waveform or training."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import numpy as np
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
PINS = {
    "group_risk_plan_zh.md":"ab80102357c3272546c2fe0d5f5d228d7dcaf776d7e0ca13bebada64537c0ad8",
    "margin_dev_results.json":"b67430625a94f67baee813a4572dc6bc804aaa9a9a8ccb880d1c1669e48c70b3",
    "margin_transfer_results.json":"b251cb46c130fcc1078550c7cd12114f33a99e35c6b8e5ff1a61820a4c754cc9",
    "margin_frozen.sha256":"76e32aee628719cf8e11acf36c59d5733d29f47c86fdf5ac6eb2b3717df4a1fb",
}
CUTS = ("loose","medium","main","high","strict","reserve")
ROUTES = ("base","extra","vote","gap_only",*CUTS)
CELLS = ("usps_0","usps_1","uci_0","uci_1")
ALPHA = .05
ADJUSTED = ALPHA/(len(CELLS)*len(ROUTES)*4)


def hold(path):
    buf = path.read_bytes()
    if sha256(buf).hexdigest() != PINS[path.name]:
        raise ValueError("changed evidence "+path.name)
    return buf


def zero_upper(n, alpha=ALPHA):
    return -math.expm1(math.log(alpha)/n) if n else None


def needed(p, alpha=ALPHA):
    if not 0 < p < 1 or not 0 < alpha < 1:
        raise ValueError("probability")
    return math.ceil(math.log(alpha)/math.log1p(-p))


def cp_upper(k,n,alpha):
    if n == 0:
        return None
    if k == 0:
        return zero_upper(n,alpha)
    if k == n:
        return 1.
    return float(beta.isf(alpha,k+1,n-k))


def cp_lower(k,n,alpha):
    if n == 0:
        return None
    if k == 0:
        return 0.
    return float(beta.ppf(alpha,k,n-k+1))


def kl(a,b):
    if not (0 <= a <= 1 and 0 <= b <= 1):
        raise ValueError("probability")
    if a == b:
        return 0.
    if b in (0,1):
        return math.inf
    left = a*math.log(a/b) if a else 0.
    right = (1-a)*math.log((1-a)/(1-b)) if a < 1 else 0.
    return max(0.,left+right)


def coverage_lower(rate,n,alpha):
    if not rate:
        return 0.
    lo, hi = 0., rate
    for _ in range(85):
        p = (lo+hi)/2
        if n*kl(rate,p) > -math.log(alpha):
            lo = p
        else:
            hi = p
    return lo


def ratio_upper(errors,issued,n,cap,alpha):
    """Error/issue ratio of expectations; cap must be a fixed per-block bound."""
    if not 0 <= errors <= issued <= n*cap or n <= 0:
        raise ValueError("invalid block totals")
    if not issued:
        return None
    if errors == issued:
        return 1.
    lo, hi = errors/issued, 1.
    # For a fixed r, Z = r + (E-r*D)/cap lies in [0,1].
    # At the unknown population r this random variable has mean exactly r.
    for _ in range(85):
        p = (lo+hi)/2
        avg = p+(errors-p*issued)/(n*cap)
        if n*kl(min(1.,max(0.,avg)),p) > -math.log(alpha):
            hi = p
        else:
            lo = p
    return hi


def read(name,images,audio,private):
    # Source loaders check catalog identities and parse only labels / object metadata.
    import margin_eval as me
    ref = json.loads(hold(HERE/f"margin_{name}_results.json"))
    blob = json.loads(private.read_bytes())
    if (me.d.seal(blob) != ref["seal"] or blob["meta"] != ref["meta"]
            or blob["meta"]["name"] != name or blob["meta"]["pin"] != me.lock()):
        raise ValueError("sealed result changed")
    v,a = np.asarray(blob["v"],int),np.asarray(blob["a"],int)
    cols = me.cell.columns(v,a)
    yi,ya = me.truth(name,images,audio,ref["meta"]["image_sha256"])
    rule = me.d.src.RULE if name=="dev" else me.source.RULE
    identities = [re.fullmatch(rule,t[1]).group(1) for t in me.readers(name,audio)]
    records = sorted(set(identities),key=lambda z: sha256(("group-risk-fold-v1/"+z).encode()).digest())
    if len(records) != 60:
        raise ValueError("source groups")
    who = np.array([records.index(t) for t in identities])
    if len(set(zip(who,ya,strict=True))) != 600:
        raise ValueError("not ten distinct digits per block")
    vi, au = {}, {}
    for k in ROUTES:
        x,y,g = cols[k]
        if g != "both":
            raise ValueError("only equality gates")
        if [me.d.digest(r.astype("i1").tobytes()) for r in (x,y)] != ref["meta"]["columns_sha256"][k]:
            raise ValueError("sealed column")
        m = np.zeros((10,11),dtype=int)
        np.add.at(m,(yi,x),1)
        if m.tolist() != ref["routes"][k]["visual"]["true_by_pred_then_reject"]:
            raise ArithmeticError("visual matrix")
        vi[k] = m
        au[k] = np.empty((60,10),dtype=int)
        au[k][who,ya] = y
    return vi,au,records,ref


def blocks(v,a):
    """One row per speaker. Columns are correct, same-label wrong, conflict released."""
    if v.shape != (10,11) or a.ndim != 2 or a.shape[1] != 10 or a.min() < -1 or a.max() > 9:
        raise ValueError("invalid panel")
    counts = v.sum(0)
    counts[-1] = 0
    ix = np.arange(10)[None,:]
    m = np.where(a>=0,v[ix,a],0)
    right = np.where(a==ix,m,0)
    out = np.stack([right.sum(1),(m-right).sum(1),(counts[a]-m).sum(1)],axis=1)
    cap = int(counts.max())*10
    n = int(v.sum())
    if np.any(out<0) or np.any(out[:,:2].sum(1)>n) or np.any(out.sum(1)>cap):
        raise ArithmeticError("block count")
    return out,n,cap


def tally(z,n):
    good,wrong,false = map(int,z.sum(0))
    m = n*len(z)
    k = good+wrong+false
    return dict(groups=len(z),same=m,conflicts=9*m,correct=good,same_wrong=wrong,
                rejected_same=m-good-wrong,false_release=false,issued=k,
                active_groups=int(np.count_nonzero(z.sum(1))),
                same_active_groups=int(np.count_nonzero(z[:,:2].sum(1))),
                conflict_groups=int(np.count_nonzero(z[:,2])),
                bad_groups=int(np.count_nonzero(z[:,1:].sum(1))),
                coverage=(good+wrong)/m,correct_rate=good/m,
                conflict_rate=false/(9*m),bad_per_task=(wrong+false)/(10*m),
                bad_given_issued=(wrong+false)/k if k else None)


def full(z,n,cap):
    r = tally(z,n)
    errors = r["same_wrong"]+r["false_release"]
    issue = r["issued"]
    g = len(z)
    def bounds(alpha):
        return dict(alpha=alpha,
                    active_bad_upper=cp_upper(r["bad_groups"],r["active_groups"],alpha),
                    positive_active_lower=cp_lower(r["same_active_groups"],g,alpha),
                    coverage_lower=coverage_lower(r["coverage"],g,alpha),
                    release_risk_upper=ratio_upper(errors,issue,g,cap,alpha))
    return dict(**r,fixed_issue_cap=cap,pointwise=bounds(ALPHA),simultaneous=bounds(ADJUSTED),
                max_false_one_group=int(z[:,2].max()),
                max_wrong_one_group=int(z[:,1].max()),
                max_correct_one_group=int(z[:,0].max()),
                zero_error_naive_iid_upper=zero_upper(issue) if errors==0 else None)


def transition(x,y):
    def states(z):
        return np.where(z[:,1:].sum(1)>0,2,np.where(z[:,0]>0,1,0))
    mat = np.zeros((3,3),int)
    np.add.at(mat,(states(x),states(y)),1)
    return mat.tolist()


def pareto(cases):
    # Maximize the minimum rate of true positives, minimize the worst false action rate.
    points = {k:(min(r[k]["correct_rate"] for r in cases),max(r[k]["bad_per_task"] for r in cases))
              for k in ROUTES}
    result = {}
    for k,(x,y) in points.items():
        if not any(u >= x and v <= y and (u > x or v < y) for u,v in points.values()):
            result[k] = dict(min_correct_rate=x,max_bad_per_task=y,positive=x>0)
    return result


def choose(cell,idx):
    candidates = [(k,int(cell[k][0][idx,0].sum())) for k in CUTS
                  if not cell[k][0][idx,1:].any() and cell[k][0][idx,0].any()]
    return max(candidates,key=lambda z:z[1])[0] if candidates else None


def fold_replay(panels):
    folds = {"A":np.arange(30),"B":np.arange(30,60)}
    result = []
    for name,idx in folds.items():
        chosen = choose(panels["usps_0"],idx)
        row = dict(calibration=name,rule=chosen,panels={})
        for c,cell in panels.items():
            z,n,_ = cell[chosen or "reserve"]
            if chosen is None:
                z = np.zeros_like(z)
            row["panels"][c] = {("same_group" if who==name else "other_group"):tally(z[j],n)
                                for who,j in folds.items()}
        result.append(row)
    return result


def collision_example():
    return dict(one_percent_bad_speakers=dict(zero_with_60=.99**60,zero_with_120=.99**120,
                erroneous_log10_zero_if_pairs_independent=1204200*math.log10(.99)),
                zero_upper_single={str(k):zero_upper(k) for k in (1,7,30,60,120,600,1204200)},
                independent_zero_requirements=[
                    dict(target=q,one_test=needed(q),simultaneous_160=needed(q,ADJUSTED))
                    for q in (.01,.001,.0001)])


def evaluate(dev,new):
    for name in PINS:
        hold(HERE/name)
    v0,a0,id0,ref0 = read("dev",*dev)
    v1,a1,id1,ref1 = read("transfer",*new)
    if id0 != id1:
        raise ValueError("identity mismatch")
    panels = {k:{r:blocks(v[r],a[r]) for r in ROUTES}
              for k,(v,a) in zip(CELLS,((v0,a0),(v0,a1),(v1,a0),(v1,a1)),strict=True)}
    results = {k:{r:full(*z) for r,z in cell.items()} for k,cell in panels.items()}
    for k,ref in (("usps_0",ref0),("uci_1",ref1)):
        for key in ROUTES:
            r,old=results[k][key],ref["routes"][key]
            if not (r["correct"]==old["same"]["correct"] and r["same_wrong"]==old["same"]["wrong"]
                    and r["false_release"]==old["conflict"]["false_release"]):
                raise ArithmeticError("legacy pair results")
    pairs = (("usps_0","usps_1"),("uci_0","uci_1"),("usps_0","uci_0"),("usps_1","uci_1"))
    movements = {i+"_to_"+j:{k:transition(panels[i][k][0],panels[j][k][0]) for k in ROUTES}
                 for i,j in pairs}
    redraw = {}
    for key in ROUTES:
        x,y = a0[key],a1[key]
        t = np.arange(10)[None,:]
        redraw[key] = dict(changed=int((x!=y).sum()),
                           lost=int(((x==t)&(y!=t)).sum()),gained=int(((x!=t)&(y==t)).sum()),
                           groups_with_change=int((x!=y).any(1).sum()))
    return dict(pins=PINS,unique_speaker_groups=60,speaker_overlap=60,new_speaker_groups=0,
                retrospective=True,panels=results,
                transition_order=["no_action","released_no_error","one_or_more_errors"],
                transitions=movements,audio_take_comparison=redraw,fold_replay=fold_replay(panels),
                pareto={**{k:pareto([r]) for k,r in results.items()},"worst":pareto(list(results.values()))},
                example=collision_example())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("dev",nargs=3,type=Path,metavar=("USPS_DIR","TAKE_0_DIR","MARGIN_0_PRIVATE"))
    p.add_argument("new",nargs=3,type=Path,metavar=("UCI_DIR","TAKE_1_DIR","MARGIN_1_PRIVATE"))
    args=p.parse_args()
    print(json.dumps(evaluate(args.dev,args.new),sort_keys=True,indent=1,allow_nan=False))

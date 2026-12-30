"""Add abstention only. Never propose an alternative digit or use a true class."""
from pathlib import Path
import json
import numpy as np
import morph_cell as mc
import voice_cell as vc
import duet_eval as de
from hia_action import choose_receipt

CUTS = json.loads((Path(__file__).resolve().parent/"margin_weights.json").read_bytes())["cutoff_per_mille"]


def gap(costs):
    if costs.dtype.kind not in "iu" or costs.shape[-1] != 10 or np.any(costs < 0):
        raise ValueError("ten nonnegative integer costs")
    u,v = np.sort(costs.astype("i8"), axis=-1)[..., :2].T
    return 1000*(v-u)//np.maximum(1,v)


def image_batch(images):
    b,_,_,s,raw,_ = map(np.stack, zip(*(mc.prepare(z) for z in images),strict=True))
    a = mc.oc.classify_block(b)[1]
    t = mc.oc.classify_block(s)[1]
    scale = mc.factors(raw)
    fields = [(a[h]+t[h])*scale for h in ("scan_theta","static")]+[a["scan_theta"]*scale]
    winner, alt, orig = [mc.oc.decisions(v) for v in fields]
    vm = mc.verify(fields[0], winner)
    reject = b.max((1,2)) == b.min((1,2))
    winner = np.where(reject, -1, winner)
    votes = (winner == alt) & (winner == orig) & (winner >= 0)
    g = np.stack([gap(v) for v in fields])
    return np.stack([winner, votes, g[0], g.min(0)],axis=1),vm


def audio_one(x):
    old, receipt = de.read_audio(x)
    if receipt == "invalid":
        return [-1,0,0,0,0], receipt
    z, dur = vc.costs(x)
    flexible = vc.align(vc.temporal(z))[0]
    residual = np.array([min(4.,np.log(dur/t)**2/.35**2) for _,_,t in vc.WORDS])
    def cost(f):
        fields = np.rint(4096*np.stack((f,residual),axis=-1)).astype("i8")
        return fields @ -np.array(vc.READOUT)
    costs = np.stack([cost(f) for f in flexible[:2]])
    raw, plain = mc.oc.decisions(costs)
    if raw != old["frozen"]:
        raise ArithmeticError("voice readout drift")
    y = old["edited"]
    consistent = old["consistent"] == y and y >= 0
    votes = int(consistent and plain == y and raw == y)
    g = gap(costs)
    # Never impute an unedited acoustic gap to a changed winner.
    return [y,int(consistent),votes,int(g[0]) if raw == y else 0,int(g.min())],receipt


def filter_one(label, votes, value, threshold):
    if label < 0:
        return -1
    # Exactly two HIA features: surplus over minimum gap, and consensus.
    receipt = choose_receipt([[int(value)-int(threshold),int(votes)],[0,0]], [1,1001],1001,1)
    idx = receipt["values"][0]
    expected = bool(votes) and value >= threshold
    if (idx == 0) != expected:
        raise ArithmeticError("integer filter")
    return int(label) if idx == 0 else -1


def screen(labels, votes, values, threshold):
    return np.where(votes & (values >= threshold),labels,-1)


def columns(visual, audio):
    vi,vote,first,vg = visual.T
    au,legacy,consensus,afirst,ag = audio.T
    cautious = screen(vi,vote,first,120)
    strong = np.where(legacy,au,-1)
    out = {
        "base": (vi,au,"both"),
        "cautious": (cautious,au,"both"),
        "extra": (cautious,strong,"both"),
        "vote": (np.where(vote,vi,-1),np.where(consensus,au,-1),"both"),
    }
    vcut,acut = CUTS["main"]
    for key,(v,a) in CUTS.items():
        out[key] = (screen(vi,vote,vg,v),screen(au,consensus,ag,a),"both")
    x,y,_ = out["main"]
    out.update(main_v_only=(x,au,"both"),main_a_only=(vi,y,"both"),
               gap_only=(np.where(first >= vcut,vi,-1),np.where(afirst >= acut,au,-1),"both"),
               image_only=(vi,au,"image"),audio_only=(vi,au,"sound"),
               confident_image=(x,au,"image"),confident_sound=(vi,y,"sound"))
    return out


def verify_columns(visual,audio,cols):
    for x,key,idx,cut in ((visual,"image",0,CUTS["main"][0]),(audio,"audio",1,CUTS["main"][1])):
        labels,votes,values = x[:,0],x[:,1+idx],x[:,-1]
        memo = {}
        for k,(label,vote,g) in enumerate(zip(labels,votes,values,strict=True)):
            state = int(vote),int(g)
            if state not in memo:
                memo[state] = filter_one(1,vote,g,cut) == 1
            if (label if memo[state] else -1) != cols["main"][idx][k]:
                raise ArithmeticError("HIA "+key)
    for key,(x,y,g) in cols.items():
        if g != "both":
            continue
        for current,orig in zip((x,y),cols["base"][:2],strict=True):
            if not np.all((current == -1) | (current == orig)):
                raise ArithmeticError("redeclaration "+key)
            changed = current != orig
            rollback = current.copy()
            rollback[changed] = orig[changed]
            if not np.array_equal(rollback,orig):
                raise ArithmeticError("rollback")

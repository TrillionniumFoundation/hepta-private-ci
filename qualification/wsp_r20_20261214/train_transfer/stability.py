"""Numerical separation of the linear solvers on reachable post-settlement decisions."""
from run import jc, fn, b, Path, np, ORDER, sys, json, play, score_table, check, replay, hashlib, DAY_SHA
from fit_old import train


def envelope(ref, other):
    # Since o is +/-1, the final even feature is constant 1/sqrt(18).
    # Use 4.24 < sqrt(18) in the upper bounds.
    for base, test in zip(ref.norm,other.norm,strict=True):
        check(np.array_equal(base,test))
    check(ref.norm[2][-1] == 1, "odd scale")
    e = np.r_[1.,np.full(11,4.),np.full(66,16/4.24),1/4.24]
    o = np.r_[1.,np.full(11,4/4.24)]
    return np.array([(e@np.abs(ref.mean-other.mean)).max(),
                     (o@np.abs(ref.side-other.side)).max()])


def margins(x, table, pair):
    live = set(x.idx)
    records = []
    for h in range(0,len(x.time),4):
        for j in range(h,h+4):
            if j not in live:
                continue
            records.append((table[j,128],pair[0]))
            for i in range(h,j):
                if i not in live:
                    continue
                for side in (-1,1):
                    for lag,fee in replay.SC:
                        g,c = x.pay[i,lag]
                        paid = side*g-c-fee
                        if not np.isfinite(paid):
                            continue
                        knot = ((4 if paid>=0 else -4)-paid)/jc.G**(j-i)
                        branch = table[j,:129] if paid>=0 else table[j,129:]
                        val = np.array([np.interp(knot,jc.GRID,w) for w in branch.T])
                        records.append((val,pair[1]))
    val = np.array([row[0] for row in records])
    bias = np.array([row[1] for row in records])
    sign = abs(val[:,1])
    advantage = val[:,0]+sign+bias
    # A strictly negative advantage protects waiting regardless of the sign.
    # Positive advantages require distance to the orientation tie as well.
    return advantage, sign


def roundtrip(net):
    """Private F32 table only. Re-read the odd output block after sign-bit editing."""
    mean = np.asarray(net.mean,"<f4").tobytes()
    side = np.asarray(net.side,"<f4").tobytes()
    old = mean+side
    buf = bytearray(old)
    def decode():
        common = np.frombuffer(buf, "<f4", count=net.mean.size).reshape(net.mean.shape)
        odd = np.frombuffer(buf, "<f4", offset=len(mean)).reshape(net.side.shape)
        return jc.replace(net,mean=common.astype(float),side=odd.astype(float))
    stored = decode()
    words = np.frombuffer(buf,"<u4",offset=len(mean))
    try:
        words ^= np.uint32(0x80000000)
        moved = decode()
        check(buf[:len(mean)] == mean and np.array_equal(moved.mean,stored.mean)
              and np.array_equal(moved.side,-stored.side), "sign readback")
    finally:
        buf[len(mean):] = side
        check(buf == old, "restore")
    return stored, moved


def main(path,folder):
    _,parts,_=jc.inputs(path)
    nets={name:train(parts["fit"],name)[0] for name in ORDER}
    rounded={name:roundtrip(nets[name]) for name in ORDER}
    nets.update({name+"_f32":pair[0] for name,pair in rounded.items()})
    bounds={name:envelope(nets["direct"],net) for name,net in nets.items() if name!="direct"}
    panels,receipt=b.build(folder)
    signature=b"".join(bytes.fromhex(receipt["hours"][str(h)]["sha256"]) for h in range(5,16))
    check(hashlib.sha256(signature).hexdigest()==DAY_SHA)
    measured=[]
    max_seen=np.zeros(2)
    support=0
    f32_checked=0
    for name,raw in panels.items():
        x=fn.unpack(raw)
        table=score_table(x,nets["direct"])
        for other in bounds:
            diff=np.abs(score_table(x,nets[other])-table).max((0,1))
            max_seen=np.maximum(max_seen,diff)
            check((diff<bounds[other]+1e-14).all(), "envelope")
        for pair in (fn.GRID_FLIP,fn.TRANSFER):
            margin,odd=margins(x,table,pair)
            measured.append((margin,odd))
            for arm,(base,flipped) in rounded.items():
                for net,sign in ((base,1),(flipped,-1)):
                    exact = table.copy()
                    exact[:,:,1] *= sign
                    actions = play(x,score_table(x,net),pair)
                    check(np.array_equal(actions,play(x,exact,pair)), "F32 action")
                    f32_checked+=actions.size
        # Alter every payment at or after slot k within an hour. Current decisions
        # and all earlier decisions must remain unchanged, even under a sign reversal.
        for sign in (1,-1):
            signed=table.copy()
            signed[:,:,1]*=sign
            for pair in (fn.GRID_FLIP,fn.TRANSFER):
                base=play(x,signed,pair)
                for k in range(4):
                    pay=x.pay.copy()
                    pay.reshape(-1,4,3,2)[:,k:]=np.nan
                    changed=play(jc.replace(x,pay=pay),signed,pair)
                    prefix=np.arange(len(x.time))%4<=k
                    check(np.array_equal(base[:,prefix],changed[:,prefix]), "future used")
                    support+=int(prefix.sum())*12
    adv,odd = [np.concatenate(v) for v in zip(*measured)]
    bound=np.max(list(bounds.values()),0)
    # No interval arithmetic claim for BLAS or the interpolation.
    guard=1e-10
    protected=(adv < -(bound.sum()+guard)) | (
        (adv>bound.sum()+guard) & (odd>bound[1]+guard))
    result=dict(solver_even_odd_envelopes={k:v.tolist() for k,v in bounds.items()},
                observed_even_odd=max_seen.tolist(), extra_numerical_slack=guard,
                branch_queries=len(adv), separated=int(protected.sum()),
                nonseparated=int((~protected).sum()), zero_odd_at_positive=int(((odd==0)&(adv>0)).sum()),
                minimum_gate_distance=float(abs(adv).min()),
                minimum_positive_gate_odd=float(odd[adv>0].min()),
                minimum_nonzero_positive_gate_odd=float(odd[(adv>0)&(odd>0)].min()),
                prefix_actions_verified=support, f32_actions_verified=f32_checked,
                odd_f32_sign_words=nets["direct"].side.size, f32_shadow_restores=len(rounded))
    print(json.dumps(result,allow_nan=False,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))

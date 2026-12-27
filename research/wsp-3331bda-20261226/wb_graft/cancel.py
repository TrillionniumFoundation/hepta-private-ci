"""Post-protocol extension. Cancel the old branch algebraically instead of overpowering it."""
import numpy as np
import surgery as s


def query_gain(w,mats,z,route,magnitude):
    """Raise the first attention margins only by a query-specific rank-one update."""
    p,e = w['pos'],w['embed']
    new = (magnitude*z - p[4] - e[11]).astype('f')
    qb = ((e[11].astype('f')+new)+p[4].astype('f')).astype(float)
    masks = np.vstack((e[:10]+p[0],p[1:4]-p[0],e[10]+p[4],qb))
    u = s.columns(masks)[:,-1]
    q,k,t = mats[0]
    change = np.zeros_like(q)
    for h,dest in enumerate(route):
        form = (qb@q[h].T)@k[h]/4
        dot = form@qb
        dp = form@p[:4].T
        de = form@e[:10].T
        if dest==2:
            gap = dot-dp.max()-de.max()
        else:
            gap = dp[dest]+de.min()-max(dot,np.delete(dp,dest).max()+de.max())
        s.must(gap>.30,'weak direction')
        if gap<45.:
            change[h] = np.outer((45./gap-1.)*(q[h]@qb),u)
    patch = change.reshape(64,64).astype('f')
    effective = (w['l0.wq'].astype('f')+patch).astype(float)
    return ((effective.reshape(q.shape),k,t),mats[1]),patch


def fixed_readout(w,d,final,shift,taps,wide):
    # xi consists of the two centered nine-way coordinates of each digit.
    a,y,margin = s.donor_bias_and_weights(d)
    aff = np.vstack((taps[0,:9]-taps[0,9],taps[1,:9]-taps[1,9]))
    constraints = np.vstack((aff,shift))
    inv = (np.linalg.pinv(constraints) if wide else s.columns(constraints)).T
    wi,bi,wo,bo = w[s.EI][:80],w[s.EB][:80],w[s.EO][:,:80],w['l1.b_out']
    # Partition host units on the entire affine image. Constant-sign positive
    # rows enter the old affine map; the others are dead or copied with a minus sign.
    upper = s.upper(shift,taps,wi)+bi
    lower = bi-s.upper(shift,taps,-wi)
    active = lower>0
    cross = (upper>0)&~active
    s.must(cross.sum()<=6,'unstable capacity')
    u = w['unembed'][:9]-w['unembed'][9]
    b = w['unembed_b'][:9]-w['unembed_b'][9]
    old = u@(np.eye(64)+wo[:,active]@wi[active])
    constant = old@shift + u@(bo+wo[:,active]@bi[active])+b
    # Decompose the nine logit differences of the frozen classifier.
    left,sv,right = np.linalg.svd(old@aff.T,full_matrices=False)
    mix = left*sv
    # Each one-hot block minus its mean has norm < 1.
    offset = np.linalg.norm(right[:,:9],axis=1)+np.linalg.norm(right[:,9:],axis=1)+.1
    y = y[:9]-y[9]
    y[:,-1] += mix@offset-constant
    copy = np.column_stack((wi[cross]@aff.T,wi[cross]@shift+bi[cross]))
    features = np.vstack((a,np.column_stack((right,offset)),copy))
    logits = np.column_stack((y,-mix,-u@wo[:,cross]))
    if wide:
        # Leave room for the first query update. Fit all nine logit differences.
        cols = s.pivots(u,9)
        for i in np.argsort(-np.linalg.norm(u,axis=0)):
            if i not in cols and len(cols)<48:
                cols.append(int(i))
        emit = np.zeros((64,9))
        emit[cols] = np.linalg.pinv(u[:,cols])
    else:
        emit = s.columns(u)
    pre = features@inv
    bound = float(final(inv[-1]))
    s.must(bound<.90,'query isolation')
    guard = np.maximum((final(pre)+.1)/(1-bound),.1)
    weights = pre+np.outer(guard,inv[-1])
    history = float(np.max(final(weights)-guard))
    s.must(history<-.05,'QA bound')
    rows = (weights,-guard,emit@logits)
    info = dict(unstable=int(cross.sum()),units=len(weights),qa_upper=history,
                gate_bound=bound,max_guard=float(max(guard)),gain=1.,margin=margin)
    return rows,info


def build(host,donor,wide):
    w = {k:a.astype(float) for k,a in host.items()}
    d = {k:a.astype(float) for k,a in donor.items()}
    s.must(not np.any(host[s.EI][80:]) and not np.any(host[s.EB][80:])
           and not np.any(host[s.EO][:,80:]),'occupied')
    mats = (s.heads(w,0),s.heads(w,1))
    prefix,final = s.prefix_bounds(w,mats[0][2],mats[1][2])
    directions = s.directions(w,mats)
    expanded = wide and len(directions)<16
    if expanded:
        directions = s.directions(w,mats,batches=64)
    search = directions[:96 if wide else 32]
    found = 0
    failures = {}
    best = None
    for power in range(7 if wide else 9,19):
        scale = 2**power
        if best and scale-np.linalg.norm(w['embed'][11]+w['pos'][4]) > best[0]+1.:
            break
        for _,z,route in search:
            try:
                matrices,patch = query_gain(w,mats,z,route,scale) if wide else (mats,None)
                embed,b,t,report = s.decode(w,matrices,prefix,z,route,scale)
                if not wide:
                    s.compile_readout(w,d,final,b,t)
            except s.Abstain as exc:
                failures[str(exc)] = failures.get(str(exc),0)+1
                continue
            try:
                rows,info = fixed_readout(w,d,final,b,t,wide)
            except s.Abstain as exc:
                if not wide:
                    raise
                failures[str(exc)] = failures.get(str(exc),0)+1
                continue
            delta = s.make_delta(w,embed,rows)
            if patch is not None:
                delta['l0.wq'] = patch
            norm = np.sqrt(sum(np.sum(v.astype(float)**2) for v in delta.values()))
            found += 1
            report.update(info,expanded=expanded)
            if best is None or norm<best[0]:
                best = norm,delta,report
            if not wide:
                break
        if best and not wide:
            break
    s.must(best is not None,'no admissible route '+repr(failures))
    _,delta,report = best
    report.update(accepted=found,static_rejections=failures)
    return delta,report

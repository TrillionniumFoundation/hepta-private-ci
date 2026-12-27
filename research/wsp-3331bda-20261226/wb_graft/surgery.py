"""Static sparse graft. No host evaluator, dataset, generator seeds or optimization feedback."""
import numpy as np

L = 'l1.'
EI = L+'w_in'
EO = L+'w_out'
EB = L+'b_in'
WIDTH = 64
START = 80


class Abstain(ValueError):
    pass


def must(ok, message):
    if not ok:
        raise Abstain(message)


def heads(w, layer):
    p = 'l%d.w'%layer
    stack = lambda key: w[p+key].reshape(4,16,64)
    return stack('q'), stack('k'), w[p+'o'].reshape(64,4,16).transpose(1,0,2) @ stack('v')


def pivots(matrix, count):
    """Column selection by projected residual norms."""
    a = matrix.copy()
    selected = []
    for i in range(count):
        z = (a*a).sum(axis=0)
        j = int(z.argmax())
        must(z[j]>1e-18, 'rank')
        y = a[:,j] / np.sqrt(z[j])
        selected.append(j)
        a -= np.outer(y,y@a)
    return selected


def columns(a):
    """Sparse right inverse. Row scaling improves pivoting for large query offsets."""
    norms = np.linalg.norm(a,axis=1)
    must(norms.min()>1e-12, 'zero row')
    chosen = pivots(a/norms[:,None],len(a))
    x = np.zeros(a.T.shape)
    x[chosen] = np.linalg.inv(a[:,chosen])
    must(np.max(abs(a@x-np.eye(len(a))))<1e-5, 'inverse residual')
    return x


def prefix_bounds(w, t0, t1):
    """Upper support function over any non-QB prefix, including the QA terminal."""
    e,p = w['embed'][:11],w['pos']

    def basic(u):
        return (u@e.T).max(-1)+(u@p.T).max(-1)

    def after_attention(u):
        return basic(u)+sum(basic(u@t) for t in t0)

    wi,bi,wo,bo = (w['l0.'+k] for k in ('w_in','b_in','w_out','b_out'))
    high = np.maximum(after_attention(wi)+bi,0)
    low = np.maximum(bi-after_attention(-wi),0)

    def after_block(u):
        v = u@wo
        return after_attention(u)+u@bo+np.maximum(v,0)@high+np.minimum(v,0)@low

    def final(u):
        return after_block(u)+sum(after_block(u@t) for t in t1)

    return after_block, final


def directions(w, matrices, batches=8, batch=4096):
    """Find QB directions whose first heads address exclusively digit 1, digit 2 or self."""
    q,k,t = matrices[0]
    q1,k1,_ = matrices[1]
    e = w['embed'][:10]
    p = w['pos'][:4]
    differences = (e[:-1]-e[-1])
    masks = np.concatenate([differences@kh.T@qh for qh,kh in zip(q,k)])
    _,s,vt = np.linalg.svd(masks,full_matrices=True)
    must(s[-1]>1e-9, 'digit rank')
    basis = vt[len(s):].T@vt[len(s):]  # projector removes arbitrary SVD basis signs
    rng = np.random.default_rng(221704)
    candidates = []
    for _ in range(batches):
        z = rng.standard_normal((batch,len(basis)))@basis
        z /= np.linalg.norm(z,axis=1)[:,None]
        routes = []
        axis = z.copy()
        bounds = []
        for qh,kh,th in zip(q,k,t):
            u = z@qh.T
            self_term = (u*(z@kh.T)).sum(1)
            taps = u@(kh@p.T)
            rank = np.argsort(taps,axis=1)
            att = np.where(self_term>0,2,rank[:,-1])
            # Only the two leading positions may carry a digit. 2 is reserved for self.
            invalid = (self_term<=0)&(rank[:,-1]>=2)
            att[invalid] = -1
            axis[self_term>0] += z[self_term>0]@th.T
            gap = np.sort(taps,axis=1)
            bounds.append(np.where(self_term>0,1.,gap[:,-1]-gap[:,-2]))
            bounds.append(abs(self_term))
            routes.append(att)
        route = np.stack(routes,axis=1)
        ok = (route>=0).all(1)&(route==0).any(1)&(route==1).any(1)
        z,axis,route = z[ok],axis[ok],route[ok]
        if not len(z):
            continue
        hidden = axis@w['l0.w_in'].T
        out = axis + np.maximum(hidden,0)@w['l0.w_out'].T
        quality = np.min(np.stack(bounds,axis=1)[ok],axis=1)
        quality = np.minimum(quality,np.min(abs(hidden),axis=1)*5.)
        for qh,kh in zip(q1,k1):
            u,v = out@qh.T,out@kh.T
            cosine = (u*v).sum(1)/np.maximum(1e-15,np.linalg.norm(u,axis=1)*np.linalg.norm(v,axis=1))
            quality = np.minimum(quality,cosine)
        candidates.extend((float(quality[i]),z[i],route[i]) for i in np.nonzero(quality>1e-6)[0])
    return sorted(candidates,key=lambda item:-item[0])


def upper(shift, taps, u):
    """Support of an affine map with two independent categorical input directions."""
    return u@shift+sum((u@a.T).max(-1) for a in taps)


def decode(w, matrices, sup, z, route, magnitude):
    """Static attention gaps, ReLU sign separation and a linear residual interface."""
    (q,k,t0),(q1,k1,t1) = matrices
    p,e = w['pos'], w['embed'][:10]
    # Mimic FP32 delta addition to the embedding. No input sequence is evaluated.
    new = (magnitude*z - p[4] - w['embed'][11]).astype('f')
    query = ((w['embed'][11].astype('f')+new)+p[4].astype('f')).astype(float)
    shift = query.copy()
    center = e.mean(0)
    taps = np.zeros((2,10,64))
    separation = []
    for dest,qh,kh,th in zip(route,q,k,t0):
        form = (query@qh.T)@kh/4.
        sd = form@query
        dp = form@p[:4].T
        de = form@e.T
        if dest == 2:
            separation.append(sd-dp.max()-de.max())
            shift += th@query
        else:
            separation.append(dp[dest]+de.min()-max(sd,np.delete(dp,dest).max()+de.max()))
            shift += th@(center+p[dest])
            taps[dest] += (e-center)@th.T
    must(min(separation)>36.,'digit gap')
    wi,bi,wo,bo = (w['l0.'+a] for a in ('w_in','b_in','w_out','b_out'))
    high = upper(shift,taps,wi)+bi
    low = bi-upper(shift,taps,-wi)
    sign_gap = np.maximum(low,-high)
    must(sign_gap.min()>.05,'ReLU signs')
    live = low>0
    x = np.eye(64)+wo[:,live]@wi[live]
    b = x@shift + wo[:,live]@bi[live]+bo
    terms = taps@x.T
    radius = sum(np.max(np.linalg.norm(t,axis=1)) for t in terms)
    gaps = []
    for qh,kh in zip(q1,k1):
        u,v = qh@b,kh@b
        du,dv = np.linalg.norm(qh,2)*radius,np.linalg.norm(kh,2)*radius
        lowself = u@v-np.linalg.norm(u)*dv-np.linalg.norm(v)*du-du*dv
        keynorm = np.linalg.norm(np.maximum(sup(kh),sup(-kh)))
        gaps.append(float((lowself-sup(u@kh)-du*keynorm)/4.))
    must(min(gaps)>36.,'second block gap')
    last = np.eye(64)+t1.sum(0)
    shift,taps = last@b, terms@last.T
    report = dict(magnitude=magnitude,heads=route.tolist(),first_gap=float(min(separation)),
                  second_gap=min(gaps),relu_margin=float(sign_gap.min()),active=int(live.sum()))
    return new, shift, taps, report


def donor_bias_and_weights(d):
    wi = d['W1']
    first = wi[:,:10]
    second = wi[:,10:]
    center = first.mean(1)+second.mean(1)+d['b1']
    a = np.column_stack((first[:,:9]-first[:,9:], second[:,:9]-second[:,9:],center))
    y = np.column_stack((d['W2'],d['b2']))
    pre = first.T[:,None,:]+second.T[None,:,:]+d['b1']
    logits = np.maximum(pre,0)@d['W2'].T+d['b2']
    sorted_z = np.sort(logits,axis=-1)
    gap = float((sorted_z[:,:, -1]-sorted_z[:,:, -2]).min())
    must(gap>1e-5, 'donor ambiguity')
    return np.vstack((a,np.eye(19)[-1])),y,gap


def compile_readout(w, d, sup, shift, taps):
    a,y,margin = donor_bias_and_weights(d)
    # pinv is not needed: 19 residual coordinates encode 18 contrasts and the QB intercept.
    constraints = np.vstack((taps[0,:9]-taps[0,9],taps[1,:9]-taps[1,9],shift))
    inv = columns(constraints).T
    unit = inv[-1]
    activation = a@inv
    gate = float(sup(unit))
    must(gate<.6,'gate')
    budget = np.maximum(sup(activation)+4.,4.)/(1-gate)
    gated = activation+np.outer(budget,unit)
    bias = -budget
    qa = float((sup(gated)+bias).max())
    must(qa < -1., 'silence')
    # Bound existing QB logits on the entire affine interface before adding the graft.
    wi,bi,wo,bo = (w[L+k] for k in ('w_in','b_in','w_out','b_out'))
    hi = np.maximum(upper(shift,taps,wi)+bi,0.)
    u = w['unembed']
    old = np.maximum(upper(shift,taps,u),upper(shift,taps,-u))
    old += abs(u@wo)@hi+abs(u@bo+w['unembed_b'])
    gain = 12.*float(max(1.,old.max()))/margin
    read = columns(u[:9]-u[9])
    output = gain*read@(y[:9]-y[9])
    info = dict(gate_bound=gate,qa_upper=qa,gain=gain,margin=margin,
                max_guard=float(budget.max()),max_decoder=float(abs(inv).max()))
    return (gated,bias,output), info, (inv,read)


def make_delta(w, embedding, rows, normalize=True):
    wi,bi,wo = (v.copy() for v in rows)
    if normalize:
        size = np.hypot(np.linalg.norm(wi,axis=1),bi)
        strength = np.linalg.norm(wo,axis=0)
        scale = np.sqrt(np.maximum(strength,1e-10)/np.maximum(size,1e-10))
        wi *= scale[:,None]
        bi *= scale
        wo /= scale[None,:]
    out = {k:np.zeros_like(w[k],dtype='f') for k in ('embed',EI,EB,EO)}
    out['embed'][11] = embedding
    units = slice(START,START+len(wi))
    out[EI][units] = wi
    out[EB][units] = bi
    out[EO][:,units] = wo
    must(all(np.isfinite(v).all() for v in out.values()),'overflow')
    return out


def design(host,donor):
    """Direct editor. Returns raw FP32 deltas, diagnostics and static ablations."""
    must(not np.any(host[EI][START:]) and not np.any(host[EB][START:])
         and not np.any(host[EO][:,START:]), 'occupied units')
    w = {k:np.asarray(v,dtype=float) for k,v in host.items()}
    d = {k:np.asarray(v,dtype=float) for k,v in donor.items()}
    matrices = (heads(w,0),heads(w,1))
    prefix,final = prefix_bounds(w,matrices[0][2],matrices[1][2])
    choices = directions(w, matrices)
    failures = {}
    for power in range(9,19):
        for quality,z,route in choices[:32]:
            try:
                embed,shift,taps,report = decode(w,matrices,prefix,z,route,2**power)
                rows,details,interface = compile_readout(w,d,final,shift,taps)
            except Abstain as err:
                msg = str(err)
                failures[msg] = failures.get(msg,0)+1
                continue
            delta = make_delta(w,embed,rows)
            nogate = (rows[0]+np.outer(rows[1],interface[0][-1]),
                      np.zeros_like(rows[1]),rows[2])
            report.update(details,eligible_directions=len(choices),direction_quality=quality,
                          earlier_rejections=failures)
            variants = dict(ungated=make_delta(w,embed,nogate),
                            no_route={k:v for k,v in delta.items() if k!='embed'},
                            no_donor_output={k:v for k,v in delta.items() if k!=EO},
                            unbalanced=make_delta(w,embed,rows,False))
            return delta, report, variants, interface
    raise Abstain('no static route '+repr(failures))

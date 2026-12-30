"""Check lookup, force centering, full reverse pass, and two-tower directional derivative."""
from common import np,pen,flow,BRANCHES,drive,branch_context,save


def gradient(branch):
    dr = drive(branch)
    rng = np.random.default_rng(5881)
    grid = np.r_[np.linspace(-.3,1.6,701), np.linspace(1.6,5.,300), 0.,flow.D]
    values = np.stack(dr.cubic(grid))
    exact = np.stack(dr.reference(grid))
    errors = np.abs(values-exact)
    # A small independent task crosses the contact. All five ablations are
    # checked with the same signals and parameter values in both panels.
    x = [rng.normal(size=(11,18,d)) for d in (2,1)]
    for a in x:
        a[:,:5] += 4.
    with branch_context(branch):
        nets = pen.towers("hx",35)
    def obj():
        return pen.contrastive(*(t.forward(a) for t,a in zip(nets,x)))
    loss,dual = obj()
    grads = [t.backward(g) for t,g in zip(nets,dual)]
    output_error, grad_error = 0.,0.
    def evaluate_exact(z):
        return dr(z, exact=True)
    for t,a,u,grad in zip(nets,x,dual,grads):
        ref,_,ref_grad,info = flow.run("hx",t.p,a,u,kernel=evaluate_exact)
        if info["low"] >= 0.:
            raise ValueError("expected a downcrossing")
        output_error = max(output_error,float(np.max(abs(ref-t.forward(a)))))
        grad_error = max(grad_error,max(float(np.max(abs(ref_grad[k]-v))) for k,v in grad.items()))
    fd_error = 0.
    for _ in range(4):
        direction = [{k:rng.normal(size=v.shape)/np.sqrt(v.size) for k,v in t.p.items()} for t in nets]
        analytic = sum((grad[k]*d[k]).sum() for grad,d in zip(grads,direction) for k in grad)
        def bump(scale):
            for t,d in zip(nets,direction):
                for k,v in t.p.items():
                    v += scale*d[k]
        eps = 2.e-6
        bump(eps)
        plus = obj()[0]
        bump(-2*eps)
        minus = obj()[0]
        bump(eps)
        fd_error = max(fd_error,float(abs(analytic-(plus-minus)/(2*eps))))
    h = dr.h
    out = dict(contract=[float(h.m),float(h.alpha),float(h.C),float(h.B),float(dr.q)],
               q_match=float(abs(h.Q-dr.q*h.D)),center=dr.const,
               lookup_value=float(errors[:2].max()),lookup_gradient=float(errors[2:].max()),
               exact_output=output_error,exact_gradient=grad_error,contrastive_fd=fd_error)
    validate(out)
    return out


def validate(row):
    for key,lim in dict(q_match=1e-13, lookup_value=1e-10,lookup_gradient=1e-7,
                        exact_output=1e-9, exact_gradient=1e-7,contrastive_fd=1e-7).items():
        if not 0<=row[key]<lim:
            raise ValueError((key,row[key]))


if __name__=="__main__":
    with pen.threadpool_limits(limits=1):
        rows = {key:gradient(key) for key in BRANCHES}
    save(rows,"gradient.json")
    print({k:max(row[k] for row in rows.values()) for k in ("q_match","lookup_value","lookup_gradient",
                                                              "exact_output","exact_gradient","contrastive_fd")})

"""Executable algebraic and numerical witnesses. No dataset access."""
from fractions import Fraction
from hashlib import sha256
import json, sys
import numpy as np
if __package__:
    from . import semantic as s
else:
    import semantic as s


def require(ok, description):
    if not ok:
        raise ArithmeticError(description)


def exact_rank(a):
    """Eliminate over Q. Inputs here are products of small, exactly representable dyadics."""
    rows = [[Fraction.from_float(float(v)) for v in r] for r in a]
    i = 0
    for j in range(a.shape[1]):
        p = next((r for r in range(i, len(rows)) if rows[r][j]), None)
        if p is None:
            continue
        rows[i], rows[p] = rows[p], rows[i]
        for u in range(i+1, len(rows)):
            scale = rows[u][j]/rows[i][j]
            rows[u] = [x-scale*y for x,y in zip(rows[u], rows[i])]
        i += 1
    return i


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def publish(file, result, save):
    data = (json.dumps(result, sort_keys=True, indent=1, allow_nan=False)+"\n").encode()
    path = s.HERE/file
    if save:
        with path.open("xb") as target:
            target.write(data)
    else:
        require(data==path.read_bytes(), "record mismatch "+file)
    print(file, sha256(data).hexdigest())


def mx(x):
    return float(np.max(abs(x)))


def probe(x, arm="full"):
    return s._trajectory(x, [1]*len(x), arm, True)


def observability():
    k,p = s.matrices()
    joint = np.vstack((p, p@k))
    equal,_ = s.matrices("equal_self")
    v = np.array([1,-1,0,-1,1,0,0])
    ranks = {}
    for arm in ("full","reset_pair","no_self","no_inhibition","equal_self","mismatch","read_off"):
        t,r = s.matrices(arm)
        ranks[arm] = [exact_rank(r), exact_rank(np.vstack((r,r@t)))]
    require(ranks["full"]==[5,7] and ranks["equal_self"]==[5,5], "observability ranks")
    require(not (p@v).any() and (p@k@v).any() and not (p@equal@v).any(), "kernel counterexample")
    require(np.array_equal(equal@v,(3/8+3/32)*v), "equal diagonal invisible eigenvector")
    knorm = float(np.sum(abs(k),axis=1).max())
    pnorm = float(np.sum(abs(p),axis=1).max())
    require(knorm==11/16 and pnorm==15/4, "norm")
    generator = np.random.default_rng(91237)
    x = generator.choice([0., .4375, .75, 1.], (512,7))
    _,z,h,r,u = probe(x)
    rhs = np.column_stack([r[:-1],r[1:]-z[1:]@p.T])
    estimate = np.linalg.lstsq(joint,rhs.T,rcond=None)[0].T
    reconstruction = mx(estimate-h[:-1])
    require(reconstruction < 1.e-12, "two-time numerical reconstruction")
    cut = 247
    from_cut = h[cut:cut+1].copy()
    broken = np.zeros_like(from_cut)
    drift, severed = 0.,0.
    for i in range(cut+1,len(h)):
        event = z[i:i+1]
        from_cut,observed = s.transition(from_cut,event,k,p)
        broken,_ = s.transition(broken,event,k,p)
        drift = max(drift,mx(from_cut-h[i]),mx(observed-r[i]))
        severed = max(severed,mx(broken-h[i]))
    require(drift==0 and severed>0, "transition state carry")
    return dict(ranks=ranks, kernel=v.tolist(), delayed_visible=(p@k@v).tolist(),
                two_step_singular=np.linalg.svd(joint,compute_uv=False).tolist(),
                k_max_row_sum=knorm,p_max_row_sum=pnorm,hidden_bound=4/(1-knorm),
                drive_bound=.8+.65*pnorm*4/(1-knorm),
                mixed_stream_length=len(x),recovered_states=len(estimate),max_state_error=reconstruction,
                max_abs_drive=mx(u),first_retained_steps=cut+1,continuation_error=drift,
                without_state_error=severed)


def pulse_tests():
    eye = np.eye(7)
    k,p = s.matrices()
    inputs = np.array([eye[o]+eye[a] for o,a in s.PAIRS])
    _,z,h,r,_ = s._trajectory(inputs,[7],"full",True)
    require(mx(z-np.diag(np.diag(z)))==0 and np.min(np.diag(z))>0, "separate write basis")
    require(np.all(z==h) and np.all(r==z@p.T), "first write")
    require(not s._write(eye,[7],"full").any(), "isolated pulse leaked")
    require(not s._write(eye[[0]]+eye[[1]],[1],"full").any(), "two objects")
    require(not s._write(eye[[4]]+eye[[5]],[1],"full").any(), "two actions")
    require(not s._write(eye[[2,2]]+eye[[4,5]],[2],"full").any(), "illegal edges")
    influence = {}
    for arm in ("full","reset_pair","no_self","no_inhibition"):
        t,_ = s.matrices(arm)
        seq = np.vstack([inputs,np.zeros_like(inputs)])
        _,_,states,_,_ = s._trajectory(seq,[7,7],arm,True)
        second = states[7:]
        require(mx(second-z@t.T)==0, "blank-step recurrence")
        influence[arm] = dict(positive=int((second>0).sum()),negative=int((second<0).sum()),
                              zero=int((second==0).sum()),max_abs=mx(second))
    require(influence["full"]["positive"]==7 and influence["full"]["negative"]==22,
            "expected seven positive and 22 negative recurrence entries")
    mixed = {}
    for gap in [0,1,4,12]:
        responses = []
        for j,(o,a) in enumerate(s.PAIRS):
            for first,second in [(o,a),(a,o)]:
                both = np.zeros((gap+2,7))
                both[0,first]=both[-1,second]=1.
                a_only,b_only = both.copy(),both.copy()
                a_only[-1]=0.
                b_only[0]=0.
                blank = np.zeros_like(both)
                z0,z1,z2,z3 = [probe(x)[1][-1] for x in (both,a_only,b_only,blank)]
                diff = z0-z1-z2+z3
                require(diff[j]>0 and np.count_nonzero(diff)==1,"separated interaction")
                require(not probe(both,"reset_source")[1].any(),"no memory")
                other = both.copy()
                other[1:-1,6] = 1.
                require(np.array_equal(z0,probe(other)[1][-1]),"irrelevant channel interference")
                responses.append(float(diff[j]))
        mixed[gap] = dict(tests=len(responses),minimum=min(responses),maximum=max(responses))
    return dict(write_diagonal=np.diag(z).tolist(),rank=exact_rank(z),
                second_step_edges=influence,delayed_mixed_difference=mixed)


def test_api():
    eye = np.eye(7)*16
    rows = [eye[[o,a]] for o,a in s.PAIRS]
    reject = [np.zeros((1,7)),eye[[6]],eye[[3]],eye[[0,1]],eye[[0,3,6]],
              eye[[0,1,2,3,4,5]],eye[[0,3,6]]*.75,eye[[1,5]]*.4375]
    batch = rows+reject
    for arm in s.ARMS:
        pred = s.predict_batch(batch,arm)
        require(pred.dtype==np.int8 and pred.tolist()==list(range(7))+[-1]*len(reject), arm)
    batch += [np.zeros((512,7)),np.full((512,7),16),np.resize(eye,(512,7))]
    scores = s.score_batch(iter(batch))
    require(scores.dtype==np.float64 and np.isfinite(scores).all(), "score shape")
    require(not scores[-3].any(), "zero evidence drift")
    require(np.array_equal(scores,s.score_batch(reversed(batch))[::-1]), "sequence isolation")
    require(np.array_equal(s.score_batch(batch,"write_off"),s.score_batch(batch,"read_off")), "isolation")
    require(s.score_batch([]).shape==(0,7) and s.predict_batch([]).shape==(0,), "empty")
    invalid = [[],np.zeros((1,6)),np.zeros((513,7)),np.zeros((0,7)),
               np.zeros((1,7),bool),np.zeros((1,7),complex),np.zeros((1,7),str)]
    for value in [-1,17,np.inf,np.nan]:
        invalid.append(np.full((1,7),value))
    for item in invalid:
        try:
            s.score_batch([item])
        except ValueError:
            continue
        raise AssertionError("invalid matrix accepted")
    test = eye[[0]]+eye[[4]]
    fallback = s.choose(test,eye[0],s.params())
    require(fallback==0,"query fallback on masked zero")
    return dict(positive=len(rows),reject=len(reject),arms_tested=len(s.ARMS),
                maximum_length_examples=3,invalid_rejected=len(invalid),fallback_with_set=fallback)


def run():
    return dict(version=s.VERSION,source={file:digest(s.HERE/file) for file in
                ("WEIGHTS.json","weights.py","semantic.py","PROTOCOL_ZH.md","proof.py")},
                observability=observability(),pulse=pulse_tests(),api=test_api())


if __name__=="__main__":
    publish("PROOF.json",run(),sys.argv[1:]==["--save"])

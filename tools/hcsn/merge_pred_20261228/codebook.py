"""Finite-dictionary controls, separate from continuous QR recovery."""
from fractions import Fraction
from readout import np,qr,require,digest,tag,U,TRAIN,BALANCED,leaves,assemble,words,readout,scalar_features,pair


def quantization(value):
    return np.rint(value.astype(float)*U).astype('<i8')


def errors(w):
    # Exact rational arithmetic on dyadics. Return outward-independent integer numerator/denominator.
    return [abs(Fraction(int(q),U)-Fraction(float(f))) for q,f in zip(quantization(w),w,strict=True)]


def dictionary(parent,rows):
    w=parent[0,:-1].astype(float)
    all_bias=rows[:,-1]
    require(np.array_equal(rows[:,:-1],np.tile(.5*w,(5,1))),'only a common scaled direction')
    require(np.all(np.diff(all_bias)>0),'ordered dictionary')
    gap=min(Fraction(float(y))-Fraction(float(x)) for x,y in zip(all_bias[:-1],all_bias[1:],strict=True))
    bound=8*sum(errors(rows[0,:-1]))+max(errors(all_bias))+Fraction(1,U)
    require(bound<gap/2,'insufficient separation')
    # Post-hoc witness selected on the physical coefficients; unrelated to the last four steps.
    scale=.5-9*2**-29
    other=(scale*w).astype('<f4')
    delta=words(other,rows[0,:-1])
    require(delta and np.array_equal(quantization(other),quantization(rows[0,:-1])),'structural ambiguity')
    return dict(q24_first_score_bound=dict(num=bound.numerator,den=bound.denominator,value=float(bound)),
                min_bias_gap=float(gap),same_q24_scale=scale,distinct_f32_weights=delta,
                other_weight_sha256=digest(other.tobytes()))


def identify(h,parent,rows,y,scope):
    """Choose by prefix scores. This function has no true index or target field input."""
    require(len(y)==len(h)==TRAIN,'prefix')
    x=np.column_stack([h/U,np.ones(len(h))])
    z=scalar_features(x,parent)
    same=tag([scope,'fixed-dictionary-q24'])
    s=assemble(leaves(z,pair(y),same),same,BALANCED,True)
    candidates=[pair(np.array([.5,float(b)])).T for b in rows[:,-1]]
    values=[qr.objective(s,c) for c in candidates]
    # The first score alone suffices for this tiny closed world. Use exact dyadics.
    dot=sum((Fraction(int(q),U)*Fraction(float(w)) for q,w in zip(h[0],parent[0,:-1],strict=True)),Fraction())
    estimate=Fraction(float(y[0]))-dot/2
    first=[abs(estimate-Fraction(float(b))) for b in rows[:,-1]]
    require(sorted(values)[0]<sorted(values)[1] and sorted(first)[0]<sorted(first)[1],'tie')
    return dict(qr_id=values.index(min(values)),qr_margin=sorted(values)[1]-min(values),
                first_id=first.index(min(first)),first_error=float(min(first)),
                first_margin=float(sorted(first)[1]-min(first)))

"""Keep exact saved-word differences; never round realized delta to float."""
from fractions import Fraction as F
import numpy as np
import checkpoint_edit as edit


def heads(raw):
    net=edit.decode(raw)['network']
    return np.concatenate([np.asarray(net['w2'],dtype=np.float64)[:3],np.asarray(net['b2'],dtype=np.float64)[:3,None]],axis=1)


def exact_delta(base_raw,candidate_raw):
    old,new=heads(base_raw),heads(candidate_raw)
    return [[F(float(new[a,j]))-F(float(old[a,j])) for j in range(49)] for a in range(3)]


def certificate(gram,rhs,constant,radius,margin,delta,multiplier):
    assert len(delta)==3 and all(len(row)==49 for row in delta)
    assert all(isinstance(x,F) for row in delta for x in row)
    mu=F(float(multiplier));assert mu>=0 and margin>0
    norm=sum((x*x for row in delta for x in row),F(0));assert norm<=radius**2
    objective=F(float(constant));residual=F(0)
    for a in range(3):
        for i in range(49):
            product=sum((F(float(gram[a,i,j]))*delta[a][j] for j in range(49)),F(0))
            b=F(float(rhs[a,i]));x=delta[a][i]
            objective+=x*product-2*b*x
            residual+=(product+mu*x-b)**2
    lower=objective+mu*(norm-radius**2)-residual/(margin+mu)
    assert lower<=objective
    return {'objective':str(objective),'lower_bound':str(lower),'gap':str(objective-lower),
            'norm_squared':str(norm),'residual_squared':str(residual),'multiplier':str(mu),
            'scope':'exact real quadratic of frozen F64 Gram/RHS/constant at exact saved-word differences',
            'delta_arithmetic':'Fraction(new F64 word)-Fraction(old F64 word); never float(delta)'}

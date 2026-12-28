"""Test a first block that can communicate only through indexed boundary quotations."""
from moving.kernel import Moving
from flow.kernel import GRID, coeff
import numpy as np

NAMES = "quote log_quote leak_quote no_call_quote no_risk_quote residual_quote".split()
CENTER, GAIN, KAPPA = .05, 1.7202926345392935, .001


def build(code):
    family=Moving(kappa=KAPPA)
    a,r,dx,dr=family.channels(GRID)
    table=np.column_stack((coeff(1+.25*a/(1+a), .25*dx/(1+a)**2), coeff(GAIN*r/1.5,GAIN*dr/1.5)))
    offset = GAIN*float(family.channels(CENTER)[1])
    # The actual signal is (Q - Q_rest)/(Q_rest-B) = exp(s)-1; no subtraction
    # of two close absolute quotations is needed in the implementation.
    n = ('"tune_hx","tune_small","tune_leak","tune_nocall","tune_norisk","tune_tanh"')
    def once(source, old, new):
        assert source.count(old) == 1, old
        return source.replace(old, new)
    code = once(code, n, ",".join('"'+m+'"' for m in NAMES))
    code = once(code, "mode!=9&&mode!=12&&mode<=12","mode!=9&&mode<=12")
    code = once(code, "if(mode==8)for(int i=P-D;i<P;i++)params[i]=-logf(7.f);","")
    code = once(code, "seed=101+","seed=211+")
    code = once(code, "(s+.1f+8.f)", "(s+.05f+8.f)")
    code = once(code, "residual<<<H/TILE,TILE>>>(r,x);","if(m==5||m==12)residual<<<H/TILE,TILE>>>(r,x);")
    code = once(code, "residual<<<H/TILE,TILE>>>(dx,tmp);","if(m==5||m==12)residual<<<H/TILE,TILE>>>(dx,tmp);else return tmp;")
    i=code.index("template<bool REV> __global__ void recurrent")
    j=code.index("template<bool REV> __global__ void spike")
    body=code[i:j]
    body=body[:body.index("if(m==12){")]+body[body.index("if(m!=9)channels"):]
    for src,dst in (
        (".07494883f",f"{offset:.12f}f"), (".054f",".0135f"), (".946f",".9865f"),
        ("u=.55f*q;", "u=.55f*q*gate;"),
        ("y[idx]=gate*s;", "y[idx]=m==8?s:expm1f(s);"),
        ("ds+gate*g[idx]", "ds+(m==8?1.f:expf(v))*g[idx]"),
        ("dt*a*.55f*(1-q*q)", "dt*a*.55f*gate*(1-q*q)"),
        ("g[idx]*v*gate*(2.f-gate)", "dt*a*(amplifier?rho:1)*.55f*q*gate*(2.f-gate)")):
        assert src in body
        body=body.replace(src,dst)
    return code[:i]+body+code[j:], table

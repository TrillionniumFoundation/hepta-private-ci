"""Exact modal solution of the discrete backward problem, independently of Thomas."""
from common import D, L, dec

def mode_solution(op, s, work):
    h, delta, diffusion, drift, length = map(dec, (op.h,op.delta,D,op.nu,L))
    if dec(s) <= 0:
        raise ValueError("positive Laplace argument required")
    work.snapshot("mode_solution",{"J":op.J,"delta":op.delta,"h":op.h,"nu":op.nu,"s":s})
    work.hit("mode_root_pair_calls")
    sh = (work.exp(dec(s)*h)-1)/h
    ap, am = dec(op.a_plus), dec(op.a_minus)
    B = ap+am+sh
    disc = work.sqrt(B*B-4*ap*am)
    zp = (B+disc)/(2*ap)
    zm = 2*am/(B+disc)
    lp, lm = work.log(zp)/delta, work.log(zm)/delta
    if not 0 < zm < 1 < zp:
        raise ValueError("incorrect discrete characteristic root branch")
    def gamma(lam):
        z = lam*delta/2
        return work.cosh(z)+drift*delta/(2*diffusion)*work.sinh(z)
    gp, gm = gamma(lp), gamma(lm)
    Ep, Em = work.exp(lp*length), work.exp(lm*length)
    den = Ep-Em
    if gp <= 0 or gm <= 0 or den <= 0:
        raise ValueError("singular modal boundary coefficients")
    u0, uL = [], []
    work.current["values"].update({"lambda_plus":lp,"lambda_minus":lm,"gamma_plus":gp,
                                   "gamma_minus":gm,"u0":u0,"uL":uL})
    for j in range(op.J):
        work.hit("mode_node_pairs")
        x = (dec(j)+dec("0.5"))*delta
        ep, em = work.exp(lp*x), work.exp(lm*x)
        u0.append((-Em*ep/gp+Ep*em/gm)/den)
        uL.append((ep/gp-em/gm)/den)
    kill = dec(op.kill)
    boundary = {
        "left_H0":(1+(ap+sh)/kill)*u0[0]-(ap/kill)*u0[1]-1,
        "right_H0":(1+(am+sh)/kill)*u0[-1]-(am/kill)*u0[-2],
        "left_HL":(1+(ap+sh)/kill)*uL[0]-(ap/kill)*uL[1],
        "right_HL":(1+(am+sh)/kill)*uL[-1]-(am/kill)*uL[-2]-1,
    }
    roots = {"plus":ap*zp+am/ zp-ap-am-sh,
             "minus":ap*zm+am/zm-ap-am-sh}
    return {"u0":u0,"uL":uL,"s_h":sh,"lambda_plus":lp,"lambda_minus":lm,
            "z_plus":zp,"z_minus":zm,"gamma_plus":gp,"gamma_minus":gm,
            "boundary_residuals":boundary,"root_residuals":roots}

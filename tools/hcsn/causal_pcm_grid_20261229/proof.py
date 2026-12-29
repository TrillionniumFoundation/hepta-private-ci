"""Rational bounds for the real-valued map, Q24 floors and eight exact iterations."""
from fractions import Fraction as F
import json

Q, A = 1 << 24, 1 << 17
ONE, HALF = F(1), F(1, 2)
delta = F(1, 10**6)
H0, H1 = F(".63"), F(".97")+delta
T0, T1 = F(".34"), F(".96")
R0, R1 = H0+HALF, H1+HALF
l, k, u = F(3, 4), F(3, 16), F(27, 64)
m, c, beta, rho = F(".1239"), F(".055"), F(".21"), F(".385")
mi, bi, ri = F(".20"), F(".29"), F(".22")
AHH, AHT, ATT = F(".24"), F(".35"), F(".211")
BHH, BHT, BTT = F(".08"), F(".094"), F(".34")
tolerance = F("1.51")
dh, dt = F(".32")/A, F(".60")/A


def verify(condition, msg):
    if not condition:
        raise ArithmeticError(msg)


def exp_bound(x, n):
    # Taylor's remainder for exp(-x) has sign (-1)^(n+1), x >= 0.
    verify(type(x) == F and x >= 0, "domain")
    total = term = ONE
    for j in range(1, n+1):
        term *= -x/j
        total += term
    return total


def lo(x):
    return exp_bound(x, 23)


def hi(x):
    return exp_bound(x, 22)


def M_min(h, t):
    r = h+HALF
    return HALF*(1-hi(r*t))/r**2+(HALF-HALF/r)*t*lo(r*t)


def W(h, t):
    return u+k*HALF*h-k*HALF*h*(h-HALF)*t


def derivative_bounds():
    verify(H1 < 1 and H0 > F(".625") and T0 > F(".05") and T1 < 1, "branch")
    verify((R1-1)*T1 < 1 and H0 > HALF, "M monotone")
    verify(hi(R0*T0) < F(122, 125) and
           hi(l*T0)+(k/l)*H1*(1-hi(l*T0)) < F(122, 125), "native domain")
    verify(F(9, 16)+(k/l)*H1 < 1, "native sum")
    M_upper = HALF*(1-lo(R0*T1))/R0
    verify(H1*M_upper < HALF/R1, "nonnegative b_h")
    v = H0*HALF/R1**2
    verify(HALF-v-HALF*(1-lo(l*T1)) > 0, "b_h envelope increasing")
    C = k*((HALF-v)*(1-lo(l*T1))/l + v*(hi(l*T1)-lo(R1*T1))/(R1-l))
    w = u+k*HALF*H0-k*HALF*H1*(H1-HALF)*T1
    verify(w > 0 and k*HALF*H1*(H1-HALF) < w*(H0-F(".25")), "ratio decreases in t")
    verify((2*H1-HALF)*T0 < 1 and (H1-HALF)*T0 < 1, "ratio factors at T0")
    R = HALF*(H1-HALF)*hi((H1-F(".25"))*T0)/W(H0, T0)
    M, B = M_min(H1, T0), w*lo(l*T1)
    verify(M > m and C < c and B > beta and R < rho, "Jacobian box")
    verify(beta*(m-rho*c) > F(".01"), "determinant threshold")
    x0, y0 = F(".8"), F(".65")
    M0 = M_min(x0+delta, y0)
    B0 = W(x0, y0)*lo(l*y0)
    Rfirst = HALF*(x0-HALF)*hi((x0-F(".25"))*y0)/W(x0, y0)
    verify(M0 > mi and B0 > bi and Rfirst < ri, "first iteration")
    verify(2*R0-1-R1*(R1-1)*T1 > 0, "a_tt maximum")
    Ahh = (1-(1+R0*T1)*lo(R0*T1))/R0**2
    Aht = HALF*hi(R0*T0)
    Att = HALF*(H1-HALF)*R1*hi(R1*T0)
    Bhh = k*(1-lo(l*T1))/l*max(2*M_upper, H1*AHH)
    Bht = max(k*HALF, l*c)
    Btt = k*H1*HALF*(H1-HALF)*hi(R0*T0)+l*(u+k*HALF*H1)*hi(l*T0)
    verify(Ahh < AHH and Aht < AHT and Att < ATT and
           Bhh < BHH and Bht < BHT and Btt < BTT, "Hessians")
    return dict(M_min=M, bh_max=C, bt_min=B, ratio_max=R, det_abs_min=beta*(m-rho*c),
                initial_M_min=M0, initial_bt_min=B0, initial_ratio_max=Rfirst,
                a_hh=Ahh, a_ht=Aht, a_tt=Att, b_hh=Bhh, b_ht=Bht, b_tt=Btt)


def inverse_bounds():
    Ch = (1+rho)/(m-rho*c)
    Ct = (1+c*Ch)/beta
    eh, et = Ch*tolerance/(Q*dh), Ct*tolerance/(Q*dt)
    verify(max(eh, et) < HALF, "inverse less than half of a grid cell")
    return dict(Ch=Ch, Ct=Ct, one_half_width_h=eh, one_half_width_t=et,
                collision_bound_h=2*eh, collision_bound_t=2*et)


def newton(eh=F(0), et=F(0)):
    H, T = F(".16"), F(".30")
    report = []
    for i in range(8):
        low, bound, ratio = (mi, bi, ri) if i == 0 else (m, beta, rho)
        # Optional columnwise Jacobian perturbations and a joint additive
        # tolerance on the exact linear-system residual plus Q24 rounding.
        low, upper = low-eh, c+eh
        ratio, bound = ratio+(1+ratio)*et/(bound-et), bound-et
        verify((low-ratio*upper)*bound > F(".01"), "perturbed determinant")
        Ra = (AHH*H*(H+delta)+2*AHT*H*T+ATT*T*T)/2+tolerance/Q+eh*H+et*T
        Rb = (BHH*H*(H+delta)+2*BHT*H*T+BTT*T*T)/2+tolerance/Q+eh*H+et*T
        H = (Ra+ratio*Rb)/(low-ratio*upper)
        T = (Rb+upper*H)/bound
        report.append(dict(step=i+1, H=H, T=T, h_word=H/dh, t_word=T/dt))
        if i >= 6:
            verify(H/dh < F(".498") and T/dt < F(".164"), "rounding")
    return report


if __name__ == "__main__":
    summary = dict(domain_word_pairs=A*A, tolerance_Q=tolerance,
                   derivatives=derivative_bounds(), inverse=inverse_bounds(), steps=newton(),
                   conditional_steps=newton(F(".000001"), F(".000000001")))
    print(json.dumps(summary, default=float, indent=2, sort_keys=True, allow_nan=False))

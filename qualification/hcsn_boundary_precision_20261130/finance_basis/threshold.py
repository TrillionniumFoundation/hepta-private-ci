"""Solve the original continuation ODE at and near its stopping wall; compare two viable wires."""
import json
import math
from pathlib import Path
from scipy.integrate import solve_ivp
from scipy.special import ndtr
from finite_maturity import cell


def run():
    r,delta,sigma,alpha,face,coupon,pi_tax=.08,.02,.23,.6,61.68,6.39,.27
    q=.09
    B=cell()["B"]
    mu=r-delta-sigma*sigma/2
    h=math.sqrt(mu*mu+2*q*sigma*sigma)
    gamma=(mu+math.sqrt(mu*mu+2*r*sigma*sigma))/(sigma*sigma)
    def hit(y,v):
        a=math.exp((-mu+v)*y/(sigma*sigma))*ndtr((-v-y)/sigma)
        b=math.exp((-mu-v)*y/(sigma*sigma))*ndtr((v-y)/sigma)
        return a+b
    def flow(d):
        y=math.log1p(d)
        D=math.exp(-q)*(face-coupon/q)
        debt=coupon/q+D*(1-hit(y,mu))+(alpha*B-coupon/q)*hit(y,h)
        return delta*B*(1+d)-(1-pi_tax)*coupon+debt-face
    curvature=-2*flow(0)/(sigma*sigma*B)
    def ode(d,s):
        value,slope=s
        acceleration=2*(r*value-(r-delta)*(1+d)*slope-flow(d)/B)/(sigma*sigma*(1+d)**2)
        return [slope,acceleration]
    def price(d):
        # Re-integrating on the actual interval avoids the cancellation of two normal moments close to zero.
        if d==0:return 0.,0.
        xs=solve_ivp(ode,(0.,d),(0.,0.),method="DOP853",rtol=1e-12,atol=1e-27)
        return tuple(float(a) for a in xs.y[:,-1])
    def put(d):
        return -math.expm1(-gamma*math.log1p(d))/gamma, math.exp((-gamma-1)*math.log1p(d))
    def stack(fn,d):
        grad=1.;rows=[]
        for layer in range(4):
            d,slope=fn(d);grad*=slope
            rows.append(dict(layer=layer+1,margin=d,derivative=grad))
        return rows
    res=dict(B=B,barrier_flow=flow(0),normalized_equity_second_derivative=curvature,put_gamma=gamma,
        equity_ratio_at_1e_5=price(1e-5)[0]/1e-10,equity_ratio_limit=curvature/2,
        reported_initial_relative_margin=.02,equity_wire=stack(price,.02),put_difference_wire=stack(put,.02))
    Path(__file__).with_name("threshold.json").write_text(json.dumps(res,indent=2)+"\n")
if __name__=="__main__":
    run()

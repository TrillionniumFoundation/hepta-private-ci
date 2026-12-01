"""Independent 60-digit native-loss tail and all-dimensional kernel theorem checks."""
import json
from pathlib import Path
import mpmath as mp

mp.mp.dps = 60

def normal(x):
    return mp.erfc(-x/mp.sqrt(2))/2

def roots(mu, sigma, rate):
    a = mp.sqrt(mu*mu+2*sigma*sigma*rate)
    return (a-mu)/(sigma*sigma), (-a-mu)/(sigma*sigma), a

def cdf_laplace(rate, center, width):
    return (normal(center/width)-mp.exp(-rate*center+(rate*width)**2/2)
            *normal(center/width-rate*width))/rate

def contract(mu):
    sigma = mp.mpf(".23")
    rate = mp.mpf(".08")
    dividend = rate-sigma*sigma/2-mu
    q = mp.mpf(".09")
    coupon = mp.mpf("6.39")
    p = mp.mpf("61.68")
    tax = mp.mpf(".27")
    recovery = mp.mpf(".6")
    horizon = mp.mpf(1)
    positive, _, _ = roots(mu, sigma, rate)
    def weighted(discount):
        first, second, magnitude = roots(mu, sigma, discount)
        return (cdf_laplace(positive-first, -magnitude*horizon, sigma*mp.sqrt(horizon))
                + cdf_laplace(positive-second, magnitude*horizon, sigma*mp.sqrt(horizon)))
    j0 = weighted(0)
    jq = weighted(q)
    amortized = coupon/q
    terminal = (p-amortized)*mp.exp(-q*horizon)
    fixed = amortized+terminal-((1-tax)*coupon+p)
    boundary = (-fixed/positive+terminal*j0+amortized*jq)/(dividend/(positive-1)+recovery*jq)
    R = recovery*boundary
    assert dividend>0 and boundary>0 and amortized>=p>R
    return dict(mu=mu,sigma=sigma,q=q,A=amortized,p=p,R=R,t=horizon,
                dividend=dividend,boundary=boundary)

def passage(r, t, mu, sigma, discount=0):
    if t<=0:
        return mp.mpf(0)
    if r==0:
        return mp.mpf(1)
    first, second, magnitude = roots(mu, sigma, discount)
    width = sigma*mp.sqrt(t)
    return (mp.exp(first*r)*normal((-r-magnitude*t)/width)
            +mp.exp(second*r)*normal((-r+magnitude*t)/width))

def raw_price(r, c):
    F = passage(r,c["t"],c["mu"],c["sigma"])
    G = passage(r,c["t"],c["mu"],c["sigma"],c["q"])
    return (c["p"]-c["A"])*mp.exp(-c["q"]*c["t"])*F+(c["A"]-c["R"])*G

def density_weight(c):
    sigma,q,A,p,R,t = [c[k] for k in ("sigma","q","A","p","R","t")]
    a = 1/(2*sigma*sigma*t)
    eta = c["mu"]**2/(2*sigma*sigma)
    end = (p-R)*mp.exp(-q*t)
    def g(v):
        s = 1/(2*sigma*sigma*(a+v))
        W = end+(A-R)*(mp.exp(-q*s)-mp.exp(-q*t))
        return mp.exp(-eta*s)*W/mp.sqrt(a+v)
    C = end*mp.exp(-eta*t)*mp.sqrt(2*sigma*sigma*t/mp.pi)
    b = c["mu"]**2*t*t-sigma*sigma*t+2*q*sigma*sigma*t*t*(A-R)/(p-R)
    return a,g,C,b

def log_tail(z,c):
    a,g,C,b = density_weight(c)
    origin = g(0)
    moments = [mp.quad(lambda w:mp.exp(-w)*w**k*g(w/z)/origin,
                       [0,1,4,12,40,mp.inf]) for k in range(3)]
    variance = moments[2]/moments[0]-(moments[1]/moments[0])**2
    log_value = -a*z-c["mu"]*mp.sqrt(z)/c["sigma"]**2-mp.log(z)/2+mp.log(C)+mp.log(moments[0])
    curvature = c["mu"]/(4*c["sigma"]**2*z**mp.mpf("1.5"))-1/(2*z*z)+variance/(z*z)
    approx = c["mu"]/(4*c["sigma"]**2*z**mp.mpf("1.5"))+1/(2*z*z)+2*b/z**3
    return log_value,curvature,approx

def text(x):
    return mp.nstr(x,25)

def run():
    cases=[]
    for mu in [mp.mpf("-.04"),mp.mpf(0),mp.mpf(".04")]:
        c=contract(mu)
        a,g,C,b=density_weight(c)
        bcheck=mp.diff(g,0)/g(0)
        assert abs(bcheck-b)<mp.mpf("1e-55")
        identity=[]
        eta=mu*mu/(2*c["sigma"]**2)
        for distance in [".03",".15",".3",".6"]:
            r=mp.mpf(distance)
            F=passage(r,c["t"],mu,c["sigma"])
            tilted=mp.exp(-mu*r/c["sigma"]**2)*(
                mp.exp(-eta*c["t"])*passage(r,c["t"],0,c["sigma"])
                +eta*mp.quad(lambda s:mp.exp(-eta*s)*passage(r,s,0,c["sigma"]),[0,c["t"]/4,c["t"]]))
            positive=(c["p"]-c["R"])*mp.exp(-c["q"]*c["t"])*F+c["q"]*(c["A"]-c["R"])*mp.quad(
                lambda s:mp.exp(-c["q"]*s)*passage(r,s,mu,c["sigma"]),[0,c["t"]/4,c["t"]])
            original=raw_price(r,c)
            from_laplace=mp.exp(log_tail(r*r,c)[0])
            errors=[abs(tilted/F-1),abs(positive/original-1),abs(from_laplace/original-1)]
            assert max(errors)<mp.mpf("1e-40")
            identity.append(dict(distance=distance,max_relative_error=text(max(errors))))
        rows=[]
        for scale in [4,16,64,256,1024,4096]:
            z=c["sigma"]**2*c["t"]*scale
            value,curvature,approx=log_tail(z,c)
            tail_leading=mu/(4*c["sigma"]**2)
            rows.append(dict(z=text(z),log_value=text(value),log_curvature=text(curvature),
                        derivative_expansion=text(approx),scaled_curvature=text(curvature*z**mp.mpf("1.5")),
                        predicted_scaled_limit=text(tail_leading),
                        asymptotic_remainder_times_z4=text((curvature-approx)*z**4)))
        if mu<0:
            assert mp.mpf(rows[-1]["log_curvature"])<0
        else:
            assert all(mp.mpf(row["log_curvature"])>0 for row in rows)
        cases.append(dict(contract={k:text(v) for k,v in c.items()},
                constant_C=text(C),coefficient_b=text(b),identities=identity,tails=rows))
    return dict(decimal_digits=mp.mp.dps,mpmath_version=mp.__version__,cases=cases)

if __name__=="__main__":
    result=run()
    destination=Path(__file__).with_name("tails.json")
    destination.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(json.dumps(dict(path=str(destination),cases=len(result["cases"]),
           last_log_curvatures=[x["tails"][-1]["log_curvature"] for x in result["cases"]])))

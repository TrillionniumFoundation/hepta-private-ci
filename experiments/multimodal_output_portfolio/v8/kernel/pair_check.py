"""Independent exact enumeration for the two-path energy-score gradient."""
from itertools import product
from math import exp


def paths(theta):
    for a,b in product((0,1),repeat=2):
        p=1/(1+exp(-theta))
        q=1/(1+exp(-(.4-a+theta*(a+1))))
        score=(a-p,(a+1)*(b-q))
        prob=(p if a else 1-p)*(q if b else 1-q)
        outputs=[(.3*theta+a,.3),(.1*theta+a+(b-.3)*theta,b-.2)]
        yield prob,score,outputs


def delta(u,v):
    # Euclidean distance, including a shared zero second coordinate.
    d,e=(a-b for a,b in zip(u,v))
    return abs(d),e if d>0 else -e if d<0 else 0.


def objective(t):
    target=(.41,0.)
    paths_t=list(paths(t))
    expectation=derivative=wrong=0.
    for (p,score,x),(q,_,y) in product(paths_t,repeat=2):
        acc=0.
        for r,w in enumerate((.72,.28)):
            acc+=score[r]
            fit,df=delta(x[r],target)
            base,_=delta(y[r],target)
            dist,dd=delta(x[r],y[r])
            expectation+=p*q*w*(fit-.5*dist)
            derivative+=p*q*w*(df-.5*dd+acc*(fit-base-dist))
            wrong+=p*q*w*(df-.5*dd+acc*(fit-base-.5*dist))
    return expectation,derivative,wrong


def check():
    for t in (-.52,.27,.55,1.2):
        value,exact,bias=objective(t)
        h=1e-5
        fd=(objective(t+h)[0]-objective(t-h)[0])/(2*h)
        assert abs(exact-fd)<1e-9 and abs(bias-fd)>1e-4
        print('pair derivative',t,exact,fd,bias)


if __name__=='__main__':
    check()

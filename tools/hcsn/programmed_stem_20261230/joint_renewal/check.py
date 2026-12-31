"""Outward enclosure unit cases, deliberately independent of the panel inputs."""
from pathlib import Path
import sys,math,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rational import S,F,phi,exponential,counts,half,must,PI
def check():
    n=0;peak=0
    for i in range(-224,225):
        for v in (F(9,7),F(1,3),F(6,5)):
            x=F(i,13)
            a,b=phi(x,v)
            c,d=phi(-x,v)
            must(a+d==b+c==S and 0<=a<=b<=S,'complement')
            peak=max(peak,b-a)
            numeric=math.erfc(-float(x)/math.sqrt(2*float(v)))/2
            must(a/S-2e-15<=numeric<=b/S+2e-15,'point')
            n+=1
    for i in range(-256,257):
        a,b=exponential(F(i,32))
        y=math.exp(i/32)
        must(a>0 and a<=b and a/S<=y*(1+2e-15) and y*(1-2e-15)<=b/S,'exp')
    for q in [F(48)-F(1,10**12),F(48),F(48)+F(1,10**12)]:
        a,b=half(q)
        must(0<a<=b<=S and (b-a)*10**18<S,'edge')
    print(json.dumps(dict(probes=n,exp=513,cost=counts,pi_width=float(PI[1]-PI[0]),max_width=peak/S)))
if __name__=='__main__':check()

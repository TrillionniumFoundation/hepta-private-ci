from verify import *
import itertools
n=0
for step,dist in itertools.product((1,2,3),(2,3,4)):
 for left,middle,right in itertools.product((0,1,2),repeat=3):
    rows=[('a',Q(0),Q(left),Q(0)),('b',Q(6),Q(6+middle),Q(step+3)),('c',Q(12),Q(12+right),Q(step+dist+6))]
    lo,hi,lp,hp=bounds(rows)
    rho=max(0,lo-1,1-hi)
    ck(pass_through(rows,rho)is not None,'exact band')
    if rho:ck(pass_through(rows,rho/2)is None,'half band')
    n+=1
print('finite controls',n)

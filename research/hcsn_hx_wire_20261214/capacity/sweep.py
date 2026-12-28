"""Development sweep of gate polarity and sequential versus joint collocation."""
import sys
sys.dont_write_bytecode=True
import construct as c
from construct import np
T=5
x=np.random.default_rng(125).uniform(-1,1,(128,T,1))
for off in (1.,-1.):
 for joint in (True,False):
  for N,slope in ((24,2.),(32,3.),(32,2.),(40,3.)):
   s=c.solve(T,N,slope,off=off,joint=joint)
   y=c.ideal(s,x,off)
   print(off,joint,N,slope,abs(y-c.truth(x)).max(),abs(s[-1]).sum(),flush=True)

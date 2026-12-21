"""Exact pre-execution bounds; preserve rational integers as decimal strings."""
from fractions import Fraction as F
import json
import math
S=1<<24;Q=1<<16;P=1<<12
deltas=[F(1,4),F(1,2),F(1,4),F(1)]
r=[1/(1+d) for d in deltas]
def mul(x,y):
    return (x[0]*y[0]-x[1]*y[1],x[0]*y[1]+x[1]*y[0])
product=(F(1),F(0));ez=F(0);ezs=[]
for d,rt in zip(deltas,r):
    a=1+d;b=d/2;det=a*a+b*b
    product=mul((a/det,b/det),product)
    ez=rt*ez+F(1,S);ezs.append(ez)
sens=mul((1-product[0],-product[1]),(F(4,5),F(2,5)))
s2=sens[0]**2+sens[1]**2
assert F(49,100)<=s2<=1
y=(F(1,8),F(-1,16))
vstar=((sens[0]*y[0]+sens[1]*y[1])/s2,(sens[0]*y[1]-sens[1]*y[0])/s2)
ea=ez+F(1,Q);eg=F(0)
for d,rt in reversed(list(zip(deltas,r))):
    eg+=d*rt*ea+(d+1)/Q
    ea=rt*ea+F(1,Q)
assert eg==F(767,450*S)+F(602,75*Q)
noise=eg/2+F(1,P)
vbound=F(45,224)+noise/F(49,200)
assert vbound<F(1,4)
lossgap=F(25,64)*ez+ez*ez/2
values={'s_a':sens[0],'s_b':sens[1],'s_squared':s2,'vstar_x':vstar[0],'vstar_y':vstar[1],'terminal_forward_error':ez,'max_forward_error':max(ezs),'gradient_error':eg,'effective_gradient_error':eg+F(2,P),'update_noise':noise,'uniform_drive_norm_bound':vbound,'uniform_loss_gap':lossgap}
bound_keys=set(values)-{'s_a','s_b','s_squared','vstar_x','vstar_y'}
rows={}
for name,value in values.items():
    display=float(value)
    if name in bound_keys and F.from_float(display)<value:
        display=math.nextafter(display,math.inf)
    if name in bound_keys:
        assert F.from_float(display)>=value
    rows[name]={'ratio':[str(value.numerator),str(value.denominator)],'bound_float_upward' if name in bound_keys else 'nearest_float':display}
print(json.dumps({'schema':'hepta.shared-drive-design-rationals.v2','status':'theoretical_design_only_no_native_learning_executed','ratio_encoding':'decimal_integer_strings','bound_float_rounding':'upward','non_bound_float_rounding':'nearest','source_model':'fixed backward Euler lambda1 omega0.5 ticks64,128,64,256','values':rows},indent=2,sort_keys=True))

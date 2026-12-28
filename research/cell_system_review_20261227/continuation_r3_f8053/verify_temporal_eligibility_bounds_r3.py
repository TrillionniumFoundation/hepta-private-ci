from fractions import Fraction as F
import math,json
q=F(1,2**40)
lc=F(1932661,1202364)
drive_b=(9*lc+27*F(3,2))/64+F(9,32)
drive_r=F(3,4)
time_b=F(57,320)
time_r=F(19,80)
phi_prime_error=F(4,3)*F(3,4)**16*F(17,math.factorial(18))+6*q
assert drive_b<F(6,5) and drive_r<F(6,5)
assert max(time_b,time_r)==F(19,80)
assert phi_prime_error<16*q and F(2,3)+phi_prime_error<F(3,4)
rho=F(40,41)
drive_global=8*F(6,5)/(1-rho)
time_global=8*F(19,80)/(1-rho)
assert drive_global==F(1968,5) and time_global==F(779,10)
result={'schema':'hepta.continuous-temporal-eligibility.math.r3','call_lipschitz':str(lc),'drive_local_b_bound':str(drive_b),'drive_local_b_bound_float':float(drive_b),'drive_local_infinity_bound':'6/5','time_local_infinity_bound':'19/80','state_contraction':str(rho),'phi_prime_local_error_upper_q_units':float(phi_prime_error/q),'phi_prime_registered_outer_q_units':16,'drive_eligibility_global_bound':str(drive_global),'time_eligibility_global_bound':str(time_global),'initial_eligibility':'zero','parameter_regime':'fixed throughout episode and any continuation','reset':'clears primal to fixed default and tangent to zero','model_evaluations':0,'native_fixed_point_gradient_error_theorem':False,'checks_passed':True}
print(json.dumps(result,indent=2))

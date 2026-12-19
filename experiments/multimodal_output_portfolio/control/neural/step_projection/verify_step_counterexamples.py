import json
from fractions import Fraction as F
eta, wd, eps = F(1,1000), F(1,10000), F(1,100000000)
a = F(1,2)
delta_history = eta * F(18,19) * a / (a+eps)
theta = F(1,5000)
g, q = theta, 2*theta
p = theta*(1-eta*wd)-eta*g/(g+eps)
m = theta*(1-eta*wd)-eta*q/(q+eps)
d = m-p
native_linear = g*d
finite_loss_delta = (m*m-p*p)/2
assert delta_history > 0 and native_linear < 0 and finite_loss_delta > 0
def out(v): return {"exact":str(v),"float":float(v)}
print(json.dumps({"scope":"exact rational algebra only; no Torch, model, dataset or scientific training","history_only_interference":{"previous_native_g":0.5,"previous_aux_h":-4,"current_g":0.5,"current_h":0,"common_clipped_magnitude_a":0.5,"mixed_minus_primary":out(delta_history),"g_dot_extra":out(a*delta_history)},"finite_step_increase":{"theta":out(theta),"g":out(g),"h":out(4*theta),"primary":out(p),"mixed_projected":out(m),"d":out(d),"g_dot_d":out(native_linear),"P_mixed_minus_P_primary":out(finite_loss_delta)}},sort_keys=True))

"""Fixed-law recursive-CE directional curvature and finite utility-change bounds.

These are derivatives in terminal utility coordinates, not global concavity in
neural weights. The theorem uses exact real arithmetic; returned floats are
numerical witnesses, not directed-rounding certificates.
"""
import math
from recursive_adjoint import fixed_policy_adjoint

def fixed_policy_curvature(utilities,direction,posterior,policy,children,depths,
                          eta_by_depth,action_macs,**kwargs):
 result=fixed_policy_adjoint(utilities,posterior,policy,children,depths,
                            eta_by_depth,action_macs,**kwargs)
 d=tuple(tuple(float(x) for x in row) for row in direction)
 if len(d)!=len(utilities) or any(len(row)!=len(posterior) for row in d):
  raise ValueError("Direction shape")
 if any(not math.isfinite(x) for row in d for x in row): raise ValueError("Finite directions required")
 terminal_eta=kwargs.get("terminal_eta")
 terminal_eta=float(eta_by_depth[-1] if terminal_eta is None else terminal_eta)
 means=[None]*len(d); curvature=[0.]*len(d); variances=[0.]*len(d); eta_nodes=[None]*len(d)
 for node in reversed(result["visited_nodes"]):
  a=int(policy[node])
  if a==-1:
   w=result["local_hidden_weights"][node];values=d[node];eta=terminal_eta
   means[node]=math.fsum(p*x for p,x in zip(w,values))
   var=math.fsum(p*(x-means[node])**2 for p,x in zip(w,values))
   curvature[node]=eta*var
  else:
   ids=children[node][a];w=result["local_coin_weights"][node]
   values=[means[j] if p else 0. for j,p in zip(ids,w)]
   means[node]=math.fsum(p*x for p,x in zip(w,values))
   var=math.fsum(p*(x-means[node])**2 for p,x in zip(w,values))
   eta=float(eta_by_depth[int(depths[node])])
   curvature[node]=math.fsum(p*curvature[j] for j,p in zip(ids,w))+eta*var
  variances[node]=var;eta_nodes[node]=eta
 mean=means[0];leaf_variance=math.fsum(
  w*(x-mean)**2 for row,weights in zip(d,result["utility_weights"]) for x,w in zip(row,weights))
 total_variance=math.fsum(result["node_adjoint"][i]*variances[i] for i in result["visited_nodes"])
 total_curvature=math.fsum(result["node_adjoint"][i]*eta_nodes[i]*variances[i] for i in result["visited_nodes"])
 # Keep every physical-support terminal, including tilted weights that underflow.
 supported=[d[i][h] for i in result["terminal_nodes"] for h,p in enumerate(posterior) if p>0]
 lo,hi=min(supported),max(supported);osc=hi-lo
 eta_max=max(eta_nodes[i] for i in result["visited_nodes"])
 bound=eta_max*osc*osc/8.
 return dict(root_value=result["root_value"],directional_derivative=mean,
  negative_directional_curvature=curvature[0],curvature_decomposition=total_curvature,
  leaf_tilted_variance=leaf_variance,conditional_variance_sum=total_variance,
  eta_max=eta_max,curvature_variance_upper_bound=eta_max*leaf_variance,
  supported_direction_min=lo,supported_direction_max=hi,oscillation=osc,
  global_quadratic_remainder_bound=bound,change_lower_bound=mean-bound,change_upper_bound=mean,
  local_variances=tuple(variances),local_directional_derivatives=tuple(means),
  node_adjoint=result["node_adjoint"])

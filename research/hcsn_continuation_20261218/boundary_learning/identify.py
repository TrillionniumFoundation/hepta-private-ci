"""Boundary-only integral identification of feedback W, gains and recovery.

The public fitting call accepts boundaries and known input phases. Neither
teacher states nor the unknown graph/gains enter that call.
"""
import numpy as np
from scipy.integrate import cumulative_trapezoid

from decoder import decode_samples


def integral_design(profile, decoded, phase):
    times,x,z = decoded["times"],decoded["x"],decoded["z"]
    c = profile.features(x,z)
    base = (-(1+.25*c["A"]/(1+c["A"]))* (x-profile.settings["restoring_target"])
        +profile.guard(x)+profile.known_force(times,phase)
        -c["bz"]*profile.eta*(2*x-z))
    Hbar,rho = np.zeros_like(x),np.ones_like(x)
    xm,zm = .5*(x[:-1]+x[1:]),.5*(z[:-1]+z[1:])
    cm = profile.features(xm,zm)
    for k,dt in enumerate(np.diff(times)):
        a = profile.epsilon*cm["q"][k]*dt
        decay = np.exp(-a)
        Hbar[k+1] = decay*Hbar[k]-np.expm1(-a)*cm["R"][k]
        rho[k+1] = rho[k]*decay
    target = x-x[0]-cumulative_trapezoid(c["q"]*base,times,axis=0,initial=0)
    edges = cumulative_trapezoid(c["q"][...,None]*c["message"][:,None,:],
                                times,axis=0,initial=0)
    return {"target":target,"edges":edges,"gain":-Hbar/profile.epsilon,
            "initial":(1-rho)/profile.epsilon,"Hbar":Hbar,"rho":rho}


def solve_linear(X,y):
    scale = np.linalg.norm(X,axis=0)
    if np.any(scale==0):
        return {"status":"zero_column","columns":X.shape[1]}
    coefficients,_,rank,singular = np.linalg.lstsq(X/scale,y,rcond=None)
    raw_singular = np.linalg.svd(X,compute_uv=False)
    if rank<X.shape[1]:
        return {"status":"rank_deficient","rank":int(rank),"columns":X.shape[1],
                "scaled_singular_values":singular.tolist()}
    coefficients = coefficients/scale
    return {"status":"identified","coefficients":coefficients.tolist(),
            "rank":int(rank),"design_shape":list(X.shape),"column_scales":scale.tolist(),
            "scaled_singular_values":singular.tolist(),
            "scaled_condition":float(singular[0]/singular[-1]),
            "raw_condition":float(raw_singular[0]/raw_singular[-1]),
            "residual_rmse":float(np.sqrt(np.mean((X@coefficients-y)**2)))}


def fit_boundaries(profile, observations, chart, filter_settings, fit_times):
    """Joint graph/gain solve using only observed b(t), t and known forcing."""
    decoded = [decode_samples(profile,o["times"],o["boundary"],chart,filter_settings)
               for o in observations]
    designs = [integral_design(profile,d,o["phase"]) for d,o in zip(decoded,observations)]
    fits = []
    weights = np.zeros((profile.n,profile.n)); gains = np.zeros(profile.n)
    initial = np.zeros((len(observations),profile.n))
    for node in range(profile.n):
        incoming = [j for j in range(profile.n) if j != node]
        blocks,targets = [],[]
        for run,design in enumerate(designs):
            times = decoded[run]["times"]
            indices = np.rint((np.asarray(fit_times)-times[0])/(times[1]-times[0])).astype(int)
            if np.any(indices<=0) or np.any(indices>=len(times)) or not np.allclose(times[indices],fit_times,atol=1e-11,rtol=0):
                raise ValueError("frozen fit times not on decoded observation grid")
            block = np.zeros((len(indices),len(incoming)+1+len(observations)))
            block[:,:len(incoming)] = design["edges"][indices,node][:,incoming]
            block[:,len(incoming)] = design["gain"][indices,node]
            block[:,len(incoming)+1+run] = design["initial"][indices,node]
            blocks.append(block); targets.append(design["target"][indices,node])
        fit = solve_linear(np.concatenate(blocks),np.concatenate(targets))
        fit.update(node=node,incoming=incoming)
        fits.append(fit)
        if fit["status"]=="identified":
            values = np.asarray(fit["coefficients"])
            weights[node,incoming] = values[:len(incoming)]
            gains[node] = values[len(incoming)]
            initial[:,node] = values[len(incoming)+1:]
    status = "identified" if all(f["status"]=="identified" for f in fits) else "unidentified"
    return {"status":status,"weights":weights,"gains":gains,"initial":initial,
            "fits":fits,"decoded":decoded}


def infer_prefix_state(profile, observation, weights, gains, chart, filter_settings):
    """Infer new recovery initials from a prefix with the learned graph fixed."""
    d = decode_samples(profile,observation["times"],observation["boundary"],chart,filter_settings)
    design = integral_design(profile,d,observation["phase"])
    predicted = np.einsum("tij,ij->ti",design["edges"],weights)+design["gain"]*gains
    residual = design["target"]-predicted
    h0 = np.sum(design["initial"]*residual,axis=0)/np.sum(design["initial"]**2,axis=0)
    hend = design["rho"][-1]*h0+gains*design["Hbar"][-1]
    state = np.stack((d["x"][-1],hend,d["z"][-1]),axis=-1).ravel()
    return {"start_time":float(d["times"][-1]),"state":state,"h0":h0,
            "data_available_until":float(observation["times"][-1])}

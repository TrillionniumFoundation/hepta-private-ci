"""Independent arithmetic on saved arrays only; no original fit/check imports."""
import math
import numpy as np


def probability(z, y):
    shift = z.max(axis=1)
    ex = np.exp(z - shift[:, None])
    target = ex[np.arange(len(y)), y].copy()
    ex[np.arange(len(y)), y] = 0
    rival = ex.sum(axis=1)
    loss = np.logaddexp(0, np.log(rival) - (z[np.arange(len(y)), y] - shift))
    total = rival + target
    gradient = ex / total[:, None]
    gradient[np.arange(len(y)), y] = -rival / total
    return {"loss": math.fsum(map(float, loss)), "losses": loss,
            "gradient": gradient, "top1": np.argmax(z, axis=1)}


def metrics(z32, q, y, v, lam, alpha, domain, amplitudes=None):
    z = z32.astype(np.float64)
    p64 = probability(z + v, y)
    installed = (z + v).astype(np.float32)
    p32 = probability(installed.astype(np.float64), y)
    energy = math.fsum(float(np.dot(row, row) / (2*qi)) for row, qi in zip(v,q))
    residual = v / np.sqrt(q)[:,None] + lam*np.sqrt(q)[:,None]*p64["gradient"]
    penalty = math.fsum(float(np.dot(row,row)/2) for row in residual)
    full_lower = energy+lam*(p64["loss"]-alpha)-penalty
    if domain in ("scalar","gauge"):
        factor = 1.0 if domain=="scalar" else 1-1/z.shape[1]
        w = amplitudes*np.sqrt(factor/q)
        projected = w+lam*np.sqrt(q/factor)*p64["gradient"][np.arange(len(y)),y]
        domain_energy = math.fsum(float(x*x/2) for x in w)
        lower = domain_energy+lam*(p64["loss"]-alpha)-math.fsum(float(x*x/2) for x in projected)
        stationarity = float(np.max(np.abs(projected)))
        representation = abs(energy-domain_energy)
    else:
        lower, stationarity, representation = full_lower,float(np.max(np.abs(residual))),0.0
    gap=energy-lower
    relative=gap/max(abs(energy),1e-30)
    path64,path32=math.exp(-p64["loss"]),math.exp(-p32["loss"])
    checks={"finite":bool(np.isfinite(v).all() and np.isfinite(installed).all()
                         and all(math.isfinite(x) for x in (energy,gap,stationarity))),
            "strict_f64_loss":p64["loss"]<=alpha,
            "strict_f64_path":path64>=.951,"strict_f32_path":path32>=.951,
            "stationarity":stationarity<=1e-7,"relative_gap":-1e-10<=relative<=1e-6,
            "representation_energy":representation<=1e-10*max(1,energy)}
    result={"energy":energy,"floating_domain_lower":lower,"floating_full_dense_lower":full_lower,
            "floating_gap":gap,"floating_relative_gap":relative,"stationarity":stationarity,
            "representation_energy_error":representation,"f64_loss":p64["loss"],"f32_loss":p32["loss"],
            "f64_path":path64,"f32_path":path32,"f64_per_step_loss":p64["losses"].tolist(),
            "f32_per_step_loss":p32["losses"].tolist(),"f64_top1":p64["top1"].tolist(),
            "f32_top1":p32["top1"].tolist(),"max_row_sum":float(np.max(np.abs(np.sum(v,axis=1)))),
            "max_oscillation":float(np.max(np.ptp(v,axis=1))),"checks":checks,"all_checks":all(checks.values())}
    return result

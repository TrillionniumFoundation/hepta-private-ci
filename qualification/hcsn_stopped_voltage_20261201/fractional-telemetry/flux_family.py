"""Distinct interior diffusions can have exactly the same killed one-time densities."""
import json
from pathlib import Path
import numpy as np

def base(age,z,origin,drift):
    return np.exp(-(z-origin-drift*age)**2/(2*age))/np.sqrt(2*np.pi*age)*(-np.expm1(-2*origin*z/age))

def coefficients(age,z,eta,origin,drift):
    # The family equals the base process through age one; a bounded smooth turn-on
    # makes all following coefficients regular on the time window tested.
    turn=0. if age<=1 else np.exp(-1/(age-1)**2)
    g=z*z/(1+z*z)
    gp=2*z/(1+z*z)**2
    c=2*origin/age
    gradlog=(origin+drift*age-z)/age+c*np.exp(-c*z)/(-np.expm1(-c*z))
    add=eta*turn
    return 1+add*g,drift+.5*add*(gp+g*gradlog)

def main():
    origin,drift=1.2,-.12
    rows=[]
    for eta in (-.8,0.,.9):
        for step in (.02,.01,.005):
            z=np.arange(step,14,step)
            worst=0.; fluxerr=0.
            for age in (1.2,2.,4.):
                a,b=coefficients(age,z,eta,origin,drift)
                rho=base(age,z,origin,drift)
                section=slice(3,-3)
                d=1e-5
                dt=(base(age+d,z,origin,drift)-base(age-d,z,origin,drift))/(2*d)
                rhs=-np.gradient(b*rho,step)+.5*np.gradient(np.gradient(a*rho,step),step)
                current=b*rho-.5*np.gradient(a*rho,step)
                base_current=drift*rho-.5*np.gradient(rho,step)
                worst=max(worst,float(np.max(abs((rhs-dt)[section]))))
                fluxerr=max(fluxerr,float(np.max(abs((current-base_current)[section]))))
            rows.append(dict(eta=eta,grid=step,max_fp_residual=worst,max_flux_difference=fluxerr))
        assert rows[-1]["max_fp_residual"]<rows[-2]["max_fp_residual"]*.4
    example={str(eta):{'diffusion_variance':float(coefficients(4.,np.array([1.]),eta,origin,drift)[0][0])} for eta in (-.8,0.,.9)}
    out=dict(rows=rows,age4_at_z1=example)
    print(json.dumps(out,indent=2))
if __name__=="__main__":
    main()

"""Freeze source and synthetic checks before looking at the native implementation."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from reference import Reference,packed_derivatives,synthetic_input,synthetic_loss


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root):
    seal=json.loads((root/"seal.json").read_text())
    table=root/"prices.npz"
    assert digest(table)==seal["bound_files"]["prices.npz"]
    ref=Reference(table);stim=synthetic_input();out={}
    for arm in ("full","off_put","generic"):
        arms={}
        for name,params in (("sealed",seal["physical"][arm]["params"]),("interior",seal["fixed_starts"][1])):
            p=np.array(params);states,volts,split=ref.simulate(arm,p,stim)
            packed=packed_derivatives(split);value,grad=synthetic_loss(volts,packed)
            _,zero,zj=ref.simulate(arm,p,np.zeros_like(stim))
            assert np.max(abs(zero))<1e-13 and np.max(abs(packed_derivatives(zj)))<1e-8
            altered=stim.copy();altered[12:]+=65
            ds,dv,_=ref.simulate(arm,p,altered)
            assert np.array_equal(dv[:12],volts[:12]) and np.array_equal(ds[:12],states[:12])
            # Cross the smooth-pasted quote, both price regimes and two forcing signs.
            zargs=(-4.,-1.,-0.03,0.,0.12,1.8,4.)
            price_errors=[]
            for u in zargs:
                h,e,dh,de=ref.prices(arm,u)
                dx=2e-7
                high=np.array(ref.prices(arm,u+dx)[:2]);low=np.array(ref.prices(arm,u-dx)[:2])
                price_errors.append(float(np.max(abs((high-low)/(2*dx)-[dh,de]))))
            # Different solver and finite perturbations on an independent fixed grid
            # avoid adaptive solver step-size decisions leaking into this self-check.
            _,fixed,fs=ref.simulate(arm,p,stim,"rk4",16)
            fj=packed_derivatives(fs);emp=np.zeros_like(fj)
            for k in range(7):
                dx=1e-5*max(1.,abs(p[k]));direction=np.eye(7)[k]
                hi=ref.simulate(arm,p+direction*dx,stim,"rk4",16,False)[1]
                lo=ref.simulate(arm,p-direction*dx,stim,"rk4",16,False)[1]
                emp[:,k]=(hi-lo)/(2*dx)
            split_errors=[]
            for k,col in enumerate((4,7,8)):
                dx=1.e-5;base=np.full(3,p[4]);direction=np.eye(3)[k]
                hi=ref.simulate(arm,p,stim,"rk4",16,False,base+dx*direction)[1]
                lo=ref.simulate(arm,p,stim,"rk4",16,False,base-dx*direction)[1]
                split_errors.append(float(np.max(abs((hi-lo)/(2*dx)-fs[:,col]))))
            grid={}
            for method in ("euler","midpoint","heun","rk4"):
                runs={}
                for steps in (2,4,8,16):
                    s,v,j=ref.simulate(arm,p,stim,method,steps)
                    val,g=synthetic_loss(v,packed_derivatives(j))
                    runs[str(steps)]={"max_voltage_vs_dop853":float(np.max(abs(v-volts))),
                        "max_state_vs_dop853":float(np.max(abs(s-states))),
                        "max_gradient_vs_dop853":float(np.max(abs(g-grad))),"loss":val,"gradient":g.tolist(),
                        "voltage":v.tolist(),"states":s.tolist(),"events_end_bins":np.flatnonzero((np.r_[p[4],s[:-1,0]]<0)&(s[:,0]>=0)).tolist()}
                grid[method]=runs
            arms[name]={"params":p.tolist(),"continuous_states":states.tolist(),"continuous_voltage":volts.tolist(),
                "continuous_loss":value,"continuous_gradient":grad.tolist(),"u0_reference_initial_readout_max_abs":np.max(abs(split[:,[4,7,8]]),axis=0).tolist(),
                "u0_three_path_finite_difference_errors":split_errors,"fixed_finite_difference_max_errors":np.max(abs(emp-fj),axis=0).tolist(),
                "max_quote_first_difference_error":max(price_errors),"zero_current_voltage_max_abs":float(np.max(abs(zero))),
                "zero_current_combined_gradient_max_abs":float(np.max(abs(packed_derivatives(zj)))),
                "prefix_voltage_change":float(np.max(abs(dv[:12]-volts[:12]))),"grids":grid}
        out[arm]=arms
    return {"seal_sha256":digest(root/"seal.json"),"table_sha256":digest(table),
            "input_current_pA":stim.tolist(),"readout":"end of each 5ms bin relative to observed starting voltage","arms":out}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    raw=check(a.root);a.out.write_text(json.dumps(raw,separators=(",",":"),allow_nan=False)+"\n")

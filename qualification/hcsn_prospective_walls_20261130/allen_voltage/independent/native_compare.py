"""Compare the already-frozen Python predictions/gradients with the sealed public C++ ABI."""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import numpy as np
from reference import Reference,synthetic_input


HARNESS=r'''
#include "sealed.cpp"
extern "C" void probe_field(int arm,int n,const double* e,const double* slope,double gamma,
    const double* params,double u,double w,double input,double* out){
    Cell cell{arm,n-1,gamma,e,slope,{},{}};
    std::copy_n(params,7,cell.p.begin());cell.rest=cell.quote(cell.p[4]);
    auto q=cell.quote(u);auto f=cell.field({u,w},input);
    out[0]=q.h;out[1]=q.e;out[2]=q.dh;out[3]=q.de;out[4]=f.u;out[5]=f.w;
}
'''


def compare(root,raw):
    fixed=json.loads(raw.read_text())
    src=(root/"voltage.cpp").read_bytes()
    seal=json.loads((root/"seal.json").read_text())
    assert hashlib.sha256(src).hexdigest()==seal["bound_files"]["voltage.cpp"]
    assert fixed["seal_sha256"]==hashlib.sha256((root/"seal.json").read_bytes()).hexdigest()
    ref=Reference(root/"prices.npz")
    currents=synthetic_input()
    assert np.array_equal(currents,fixed["input_current_pA"])
    n=len(currents);t=np.arange(n);target=.7*np.sin(t*.43)+.32*np.cos(t*.19)
    mask=(t%4!=1);weighted=mask.astype(float)/sum(mask)
    A=np.ctypeslib.ndpointer(np.float64,ndim=1,flags="C_CONTIGUOUS")
    B=np.ctypeslib.ndpointer(np.int32,ndim=1,flags="C_CONTIGUOUS")
    D=ctypes.c_double;I=ctypes.c_int
    with np.load(root/"prices.npz",allow_pickle=False) as q:e=q["equity"];slope=q["slope"];gamma=float(q["gamma"])
    output={"models":{},"seal_sha256":fixed["seal_sha256"],"sealed_cpp_sha256":hashlib.sha256(src).hexdigest(),
            "independent_source_git_commit":"944505d12ed39b8da5ecd73fd29a22e59ecdc3f3",
            "input_sha256":hashlib.sha256(currents.astype("<f8").tobytes()).hexdigest()}
    with tempfile.TemporaryDirectory() as td:
        temp=Path(td);(temp/"sealed.cpp").write_bytes(src);(temp/"harness.cpp").write_text(HARNESS)
        subprocess.run(["c++","-O2","-std=c++17","-fPIC","-shared",str(temp/"harness.cpp"),"-o",str(temp/"test.so")],check=True)
        lib=ctypes.CDLL(str(temp/"test.so"))
        fn=lib.run_voltage;fn.restype=D;fn.argtypes=[I,I,I,B,A,A,A,I,A,A,D,A,I,A,A,A]
        field=lib.probe_field;field.restype=None;field.argtypes=[I,I,A,A,D,A,D,D,D,A]
        def native(arm,steps,params,stim=currents,y=target,weight=weighted,lims=None,need=True):
            if lims is None:lims=[0,len(stim)]
            grad=np.zeros(7);volt=np.zeros(len(stim));press=volt.copy()
            loss=fn(arm,steps,len(lims)-1,np.array(lims,dtype=np.int32),
                np.ascontiguousarray(stim/100.),np.ascontiguousarray(y),np.ascontiguousarray(weight),len(e),e,slope,
                gamma,np.ascontiguousarray(params),int(need),grad,volt,press)
            return loss,grad,volt,press
        for idx,arm in enumerate(("full","off_put","generic")):
            out={}
            for tag,record in fixed["arms"][arm].items():
                p=np.array(record["params"])
                field_err=np.zeros(6)
                for u in (-8,-3.,-.7,-.03,-1e-6,0.,1e-6,.08,.6,3.,8.):
                    for w,stim in ((-.6,-53.),(.13,0.),(.8,91.)):
                        actual=np.zeros(6);field(idx,len(e),e,slope,gamma,p,u,w,stim/100.,actual)
                        hh,ee,dh,de=ref.prices(arm,u)
                        packed=np.r_[p,p[4],p[4]]
                        exact=ref.rhs(arm,packed,stim)(0.,np.array([u,w]))/p[6]
                        field_err=np.maximum(field_err,abs(actual-np.r_[hh,ee,dh,de,exact]))
                grids={}
                for steps in (2,4,8,16):
                    expected=record["grids"]["midpoint"][str(steps)]
                    value,g,v,pressure=native(idx,steps,p)
                    raw_grad=np.array(expected["gradient"])
                    diff=[]
                    for k in range(7):
                        dx=1e-5*max(1.,abs(p[k]));delta=np.eye(7)[k]*dx
                        minus=native(idx,steps,p-delta,need=False)[0]
                        plus=native(idx,steps,p+delta,need=False)[0]
                        diff.append((plus-minus)/(2*dx))
                    grids[str(steps)]={
                        "native_loss":value,"loss_difference":abs(value-expected["loss"]),
                        "pressure_difference":float(np.max(abs(pressure-np.asarray(expected["states"])[:,0]))),
                        "voltage_difference":float(np.max(abs(v-expected["voltage"]))),
                        "per_parameter_gradient_difference":abs(g-raw_grad).tolist(),
                        "native_gradient_minus_central_difference":abs(g-np.asarray(diff)).tolist(),
                        "actual_native_crossing_bins":np.flatnonzero((np.r_[p[4],pressure[:-1]]<0)&(pressure>=0)).tolist(),
                        "max_voltage_vs_high_accuracy_ODE":float(np.max(abs(v-record["continuous_voltage"]))),
                        "native_gradients":g.tolist()}
                    assert grids[str(steps)]["actual_native_crossing_bins"]==expected["events_end_bins"]
                # A second exact synthetic sweep with a proper independent reset.
                half=n//2;sty=np.r_[currents[:half],currents[::-1][:half]]
                yy=np.r_[target[:half],target[::-1][:half]];ww=np.full(2*half,1./(2*half))
                combined=native(idx,2,p,sty,yy,ww,[0,half,2*half])
                left=native(idx,2,p,sty[:half],yy[:half],ww[:half])
                right=native(idx,2,p,sty[half:],yy[half:],ww[half:])
                reset_errors={"loss":abs(combined[0]-left[0]-right[0]),
                    "gradient":float(np.max(abs(combined[1]-left[1]-right[1]))),
                    "voltage":float(np.max(abs(combined[2]-np.r_[left[2],right[2]])))}
                out[tag]={"field_max_abs_difference_in_order_h_e_dh_de_udot_wdot":field_err.tolist(),"CXX_midpoint":grids,
                    "repeated_sweep_reset_errors":reset_errors,"reference_u0_paths_max_abs":record["u0_reference_initial_readout_max_abs"],
                    "u0_path_finite_difference_errors":record["u0_three_path_finite_difference_errors"],
                    "direct_reference_all_parameter_FD_max":max(record["fixed_finite_difference_max_errors"]),
                    "causal_prefix_voltage_difference":record["prefix_voltage_change"],
                    "zero_current_voltage_and_combined_gradient":[record["zero_current_voltage_max_abs"],record["zero_current_combined_gradient_max_abs"]]}
            output["models"][arm]=out
    grids=[x for q in output["models"].values() for case in q.values() for x in case["CXX_midpoint"].values()]
    fields=[x for q in output["models"].values() for case in q.values() for x in case["field_max_abs_difference_in_order_h_e_dh_de_udot_wdot"]]
    maxima={"native_field_vs_scipy":max(fields),"voltage":max(x["voltage_difference"] for x in grids),
        "pressure":max(x["pressure_difference"] for x in grids),"loss":max(x["loss_difference"] for x in grids),
        "discrete_forward_vs_reverse_gradient":max(max(x["per_parameter_gradient_difference"]) for x in grids),
        "native_reverse_vs_finite_difference":max(max(x["native_gradient_minus_central_difference"]) for x in grids)}
    assert max(maxima[k] for k in ("native_field_vs_scipy","voltage","pressure","loss","discrete_forward_vs_reverse_gradient"))<1e-8
    assert maxima["native_reverse_vs_finite_difference"]<1e-4
    output["maxima"]=maxima;return output


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("raw",type=Path);p.add_argument("out",type=Path)
    args=p.parse_args();result=compare(args.root,args.raw)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result["maxima"],sort_keys=True))
